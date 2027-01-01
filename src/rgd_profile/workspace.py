"""Private copies of RGD projects. No runtime, identity or installation authority."""
from __future__ import annotations

import io
from pathlib import Path
import re
import secrets
import stat
import tempfile
import unicodedata
import zipfile

from .core_adapter import CoreError
from .jsonc_spans import replace_values
from .domain_fields import (Field, editable_fields, field_value, valid_value, readonly_fields,
                            SOCIAL, ORCHESTRA, ASPIRATIONS)

MAX_ARCHIVE = 8 * 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024
MAX_JSONC = 2 * 1024 * 1024
MAX_ENTRIES = 256
DESCRIPTION = "spec/01_foundation/description.jsonc"
MANIFEST = "spec/manifest.jsonc"
KERNEL = "spec/00_core/kernel.jsonc"


def safe_path(name):
    if (not name or len(name) > 512 or "\\" in name or ":" in name or
            any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError("Unsafe document path.")
    parts = name.split("/")
    if any(p in {"", ".", ".."} or p.casefold() == ".git" for p in parts):
        raise ValueError("Unsafe document path.")
    return name


def collision_key(name):
    return unicodedata.normalize("NFC", name).casefold()


def normalize_project(files):
    # Match the Console importer's root discovery, including ambiguous
    # suffix matches. Reject a second or deeply nested profile before export.
    roots = [p[:-len(DESCRIPTION)] for p in files if p.endswith(DESCRIPTION)]
    if len(roots) != 1:
        raise ValueError("Expected one RGD project with a Foundation description.")
    prefix = roots[0]
    if prefix and (not prefix.endswith("/") or "/" in prefix[:-1]):
        raise ValueError("Ambiguous project root.")
    if any(not p.startswith(prefix) for p in files):
        raise ValueError("Archive contains files outside the selected project.")
    return {p[len(prefix):]: data for p, data in files.items()}


def read_archive(raw):
    if not 0 < len(raw) <= MAX_ARCHIVE:
        raise ValueError("Archive must be at most 8 MiB.")
    files, entries, total = {}, set(), 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if len(archive.infolist()) > MAX_ENTRIES:
                raise ValueError("Too many archive entries.")
            for entry in archive.infolist():
                # ZipInfo can silently truncate a filename at NUL. The exact
                # source name must agree before it is accepted or repackaged.
                if entry.orig_filename != entry.filename:
                    raise ValueError("Ambiguous archive filename.")
                name = safe_path(entry.filename[:-1] if entry.is_dir() else entry.filename)
                key = collision_key(name)
                mode = entry.external_attr >> 16
                kind = stat.S_IFMT(mode)
                if key in entries or entry.flag_bits & 1 or kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise ValueError("Duplicate, encrypted or non-regular archive entry.")
                if (kind == stat.S_IFDIR and not entry.is_dir()) or (kind == stat.S_IFREG and entry.is_dir()):
                    raise ValueError("Ambiguous archive entry type.")
                entries.add(key)
                if entry.is_dir():
                    continue
                total += entry.file_size
                if total > MAX_TOTAL or (name.endswith(".jsonc") and entry.file_size > MAX_JSONC):
                    raise ValueError("Uncompressed document exceeds workspace limits.")
                with archive.open(entry) as stream:
                    data = stream.read(entry.file_size + 1)
                if len(data) != entry.file_size:
                    raise ValueError("Archive size mismatch.")
                files[name] = data
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
        raise ValueError("Unreadable ZIP document.") from exc
    check_tree(files)
    return normalize_project(files)


def check_tree(files):
    keys = {collision_key(p) for p in files}
    if len(keys) != len(files):
        raise ValueError("Ambiguous document paths.")
    for p in files:
        safe_path(p)
        parts = collision_key(p).split("/")
        if any("/".join(parts[:i]) in keys for i in range(1, len(parts))):
            raise ValueError("A document path is both a file and directory.")


def read_directory(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Choose a regular RGD project directory.")
    files, total, count = {}, 0, 0
    for p in root.rglob("*"):
        count += 1
        name = safe_path(p.relative_to(root).as_posix())
        if count > MAX_ENTRIES or p.is_symlink():
            raise ValueError("Too many entries or a linked document.")
        if p.is_dir():
            continue
        if not p.is_file():
            raise ValueError("Only regular project files are supported.")
        size = p.stat().st_size
        total += size
        if total > MAX_TOTAL or (name.endswith(".jsonc") and size > MAX_JSONC):
            raise ValueError("Project exceeds workspace limits.")
        with p.open("rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size:
            raise ValueError("Project changed while being copied.")
        files[name] = data
    check_tree(files)
    return normalize_project(files)


def materialize(files, root):
    root.mkdir()
    for name, raw in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


def archive_project(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(entry, raw)
    result = output.getvalue()
    if len(result) > MAX_ARCHIVE or len(files) > MAX_ENTRIES:
        raise ValueError("Export exceeds current Console archive limits.")
    return result




class Workspace:
    def __init__(self, core):
        self.core = core
        self.files = {}
        self.diagnostic = None
        self.token = None
        self.pending = None
        self.saved = None

    def open(self, files):
        with tempfile.TemporaryDirectory(prefix="rgd-profile-doc-") as tmp:
            root = Path(tmp) / "project"
            materialize(files, root)
            diagnostic = self.core.inspect(root)
        self.files, self.diagnostic = dict(files), diagnostic
        self.token, self.pending, self.saved = secrets.token_urlsafe(24), None, None
        return self.state()

    def create(self, name):
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", name):
            raise ValueError("Use a new simple project name.")
        with tempfile.TemporaryDirectory(prefix="rgd-profile-seed-") as tmp:
            root = self.core.init(Path(tmp), name)
            return self.open(read_directory(root))

    def state(self):
        fields = editable_fields(self.files) if self.diagnostic and self.diagnostic["verified"] else {}
        structure = ((self.diagnostic or {}).get("structure", {}).get("payload") or {})
        selected = {m["path"] for m in structure.get("modules", [])}
        return {"base": self.token, "diagnostic": self.diagnostic, "documents": sorted(self.files),
                "readonly": readonly_fields(self.files),
                "fields": [{"key": key, "label": f.label, "kind": f.kind, "file": f.file,
                            "group": f.group, "max_length": f.max_length, "minimum": f.minimum,
                            "maximum": f.maximum, "context": f.context,
                            "path": list(f.path), "value": field_value(self.files, f), "reason": f.reason,
                            "kernel_selected": f.file.removeprefix("spec/") in selected}
                           for key, f in fields.items()],
                "pending": self.pending["diff"] if self.pending else None,
                "proposal": self.pending["token"] if self.pending else None,
                "saved": self.saved["diagnostic"] if self.saved else None}

    def require_base(self, base):
        if not self.token or base != self.token:
            raise ValueError("The selected document changed; reopen the workspace.")

    def propose(self, base, changes):
        self.require_base(base)
        if not self.diagnostic["verified"]:
            raise ValueError("Core has not verified the base; inspection only.")
        fields = editable_fields(self.files)
        if not isinstance(changes, dict) or not changes or not set(changes) <= set(fields):
            raise ValueError("Only the displayed editable fields may be changed.")
        replacements, diff = {}, []
        for key, value in changes.items():
            f = fields[key]
            value = valid_value(f, value)
            old = field_value(self.files, f)
            if value != old:
                replacements.setdefault(f.file, {})[f.path] = value
                diff.append({"file": f.file, "path": list(f.path), "before": old, "after": value,
                             "label": f.label, "reason": f.reason})
        if not diff:
            raise ValueError("No changes to review.")
        candidate = dict(self.files)
        for file, edits in replacements.items():
            candidate[file] = replace_values(self.files[file], edits)
        self.pending = {"token": secrets.token_urlsafe(24), "files": candidate, "diff": diff}
        self.saved = None
        return self.state()

    def discard(self, base):
        self.require_base(base)
        self.pending = None
        return self.state()

    def confirm(self, base, proposal):
        self.require_base(base)
        if not self.pending or proposal != self.pending["token"]:
            raise ValueError("The proposal changed; review it again.")
        with tempfile.TemporaryDirectory(prefix="rgd-profile-revision-") as tmp:
            root = Path(tmp) / "project"
            materialize(self.pending["files"], root)
            diagnostic = self.core.reseal(root)
            if not diagnostic["verified"]:
                raise CoreError("Candidate failed Core verification; draft retained.")
            result = read_directory(root)
            if set(result) != set(self.pending["files"]) or any(
                data != self.pending["files"][p] for p, data in result.items() if p != MANIFEST
            ):
                raise CoreError("Unexpected change by Core; draft retained.")
            raw = archive_project(result)
        self.saved = {"archive": raw, "diagnostic": diagnostic}
        self.pending = None
        return self.state()

    def export(self, base):
        self.require_base(base)
        if not self.saved:
            raise ValueError("No verified candidate to export.")
        return self.saved["archive"]

    def document(self, base, name):
        self.require_base(base)
        if name not in self.files or not name.endswith((".jsonc", ".json", ".md", ".txt")):
            raise ValueError("Document is not available as a text preview.")
        return self.files[name][:MAX_JSONC].decode("utf-8", errors="replace")
