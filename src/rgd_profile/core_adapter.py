"""One adapter to the exact reviewed Core CLI; no local source-root algorithm."""
from __future__ import annotations

import hashlib
import importlib.metadata as metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CORE_COMMIT = "2647c38320b3085a932a0c1eab3d9b1b3aa46e24"
CORE_VERSION = "0.1.1"
CORE_URLS = {"https://github.com/OpenRGD/openrgd.git", "https://github.com/OpenRGD/openrgd"}


class CoreError(ValueError):
    pass


def core_source_inventory(package):
    """Build/runtime byte comparison, not the canonical RGD document hash."""
    package = Path(package)
    if not package.is_dir() or package.is_symlink():
        raise CoreError("Core package source unavailable.")
    result = {}
    total = 0
    for path in sorted(package.rglob("*")):
        relative = path.relative_to(package)
        if "__pycache__" in relative.parts or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_symlink():
            raise CoreError("Linked Core package source refused.")
        if path.is_dir():
            continue
        if not path.is_file() or len(result) >= 1024:
            raise CoreError("Invalid Core package source inventory.")
        raw = path.read_bytes()
        total += len(raw)
        if total > 16 * 1024 * 1024:
            raise CoreError("Core package inventory exceeds limit.")
        result[relative.as_posix()] = hashlib.sha256(raw).hexdigest()
    if "main.py" not in result or "core/canonical.py" not in result or "core/profile.py" not in result or "seeds/default/spec/manifest.jsonc" not in result:
        raise CoreError("Incomplete Core package source.")
    return result


class CoreAdapter:
    def __init__(self, *, build_receipt=None):
        if build_receipt is not None:
            # The deployment build records the VCS installation metadata
            # before Vercel bundles/prunes dist-info. Match all actual source
            # bytes at runtime. The receipt is trusted deployment material,
            # never part of a user document or a Registry attestation.
            try:
                raw = Path(build_receipt).read_bytes()
                if len(raw) > 1024 * 1024:
                    raise CoreError("Core build receipt exceeds limit.")
                receipt = json.loads(raw)
                if (receipt.get("commit") != CORE_COMMIT or receipt.get("version") != CORE_VERSION
                        or receipt.get("url") not in CORE_URLS):
                    raise CoreError("Core build receipt pin mismatch.")
                spec = importlib.util.find_spec("openrgd")
                locations = list(spec.submodule_search_locations or []) if spec else []
                if len(locations) != 1:
                    raise CoreError("Core runtime package unavailable or ambiguous.")
                package = Path(locations[0]).resolve()
                if core_source_inventory(package) != receipt.get("source_files"):
                    raise CoreError("Core runtime source differs from the verified build.")
                self.package_root = package.parent
                return
            except CoreError:
                raise
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                raise CoreError("Core build receipt unavailable.") from exc
        try:
            dist = metadata.distribution("rgd")
            provenance = json.loads(dist.read_text("direct_url.json") or "{}")
            vcs = provenance.get("vcs_info", {})
            # Hosted runtimes may vendor site-packages outside the interpreter's
            # isolated search path. Only the installed distribution's trusted
            # root is forwarded, never a document-derived path or PYTHONPATH.
            self.package_root = Path(dist.locate_file("")).resolve()
        except (metadata.PackageNotFoundError, ValueError, TypeError) as exc:
            raise CoreError("Install the pinned Core in this environment.") from exc
        if (dist.version != CORE_VERSION or provenance.get("url") not in CORE_URLS
                or vcs.get("vcs") != "git" or vcs.get("commit_id") != CORE_COMMIT):
            raise CoreError("Core provenance mismatch; the reviewed VCS installation is required.")
        self.source_url = provenance["url"]

    def write_build_receipt(self, destination: Path):
        """Only for the verified VCS build environment, not runtime/user input."""
        receipt = {"version": CORE_VERSION, "commit": CORE_COMMIT, "url": self.source_url,
                   "source_files": core_source_inventory(self.package_root / "openrgd")}
        destination.write_text(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n",
                               encoding="utf-8")

    def _run(self, *args, cwd=None, expect_json=True):
        # The executable and invocation are fixed. The document is data, never code.
        with tempfile.TemporaryDirectory(prefix="rgd-profile-core-") as private:
            env = {"PATH": os.defpath, "HOME": private, "LANG": "C.UTF-8",
                   "NO_COLOR": "1", "TERM": "dumb"}
            try:
                result = subprocess.run(
                    [sys.executable, "-I", "-c",
                     "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); "
                     "runpy.run_module('openrgd.main',run_name='__main__',alter_sys=True)",
                     str(self.package_root), "--quiet", *map(str, args)],
                    cwd=cwd or private, env=env, stdin=subprocess.DEVNULL,
                    capture_output=True, timeout=30, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise CoreError("Core command unavailable or timed out.") from exc
            if len(result.stdout) + len(result.stderr) > 1024 * 1024:
                raise CoreError("Core diagnostic exceeds the workspace limit.")
            output = result.stdout.decode("utf-8", errors="replace")
            error = result.stderr.decode("utf-8", errors="replace")
            payload = None
            if expect_json:
                try:
                    payload = json.loads(output)
                except ValueError:
                    pass
            return {"ok": result.returncode == 0, "exit_code": result.returncode,
                    "payload": payload, "diagnostic": (error or (output if payload is None else ""))[-1600:].replace(str(private), "[private]")}

    def inspect(self, project: Path):
        integrity = self._run("hash", project, "--output", "json")
        structural = self._run("check", project / "spec/00_core/kernel.jsonc", "--output", "json")
        h, c = integrity["payload"], structural["payload"]
        verified = bool(integrity["ok"] and isinstance(h, dict) and h.get("matches") is True
                        and h.get("profile") == "OPENRGD_SOURCE_TREE_SHA256_V1"
                        and structural["ok"] and isinstance(c, dict)
                        and c.get("artifact_type") == "OPENRGD_PROFILE_VALIDATION"
                        and c.get("status") == "VALID"
                        and c.get("integrity", {}).get("computed") == h.get("computed"))
        return {"verified": verified, "integrity": integrity, "structure": structural,
                "physical_readiness": "NOT_ASSESSED", "semantic_conformance": "NOT_ASSESSED",
                "identity_verification": "NOT_ASSESSED", "activation": "NOT_REQUESTED"}

    def reseal(self, project: Path):
        result = self._run("hash", project, "--write", "--output", "json")
        if not result["ok"] or not isinstance(result["payload"], dict) or result["payload"].get("matches") is not True:
            raise CoreError("Core could not seal the candidate revision.")
        return self.inspect(project)

    def init(self, parent: Path, name: str):
        result = self._run("init", name, cwd=parent, expect_json=False)
        if not result["ok"] or not (parent / name / "spec/manifest.jsonc").is_file():
            raise CoreError("Core could not initialize the reference project.")
        return parent / name
