"""CI-only authoring acceptance using a build receipt from the pinned VCS install.

No change to the production CLI's trust path, no new launcher or installed
dependency receipt. The offline environment is not an admitted Manager prefix.
"""
import base64
import hashlib
from importlib.metadata import distributions
from importlib.util import find_spec
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from rgd_profile.core_adapter import CoreAdapter, CoreError
from rgd_profile.workspace import MANIFEST, SOCIAL, ORCHESTRA, Workspace, read_archive


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def require(condition):
    if not condition:
        raise SystemExit("PROFILE_01F2_EDITOR_CLOSURE_FAILED")


def main():
    report = Path(sys.argv[1])
    evidence = json.loads((report / "closure-evidence.json").read_text())
    expected = {canonical(row["name"]): row["version"] for row in evidence["wheels"]}
    actual = {canonical(d.metadata["Name"]): d.version for d in distributions()
              if canonical(d.metadata["Name"]) not in ("pip", "setuptools")}
    require(actual == expected)
    require(find_spec("flask") is None)
    # A normal offline wheel install has no trusted VCS provenance metadata.
    # The actual CLI must still fail closed, not accept a same-version package.
    normal = subprocess.run([str(Path(sys.executable).parent / "rgd-profile"), "--no-browser"],
                            capture_output=True, text=True, timeout=15)
    require(normal.returncode == 1 and "Core provenance mismatch" in normal.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "wrong.json"
        data = json.loads((report / "core-source-inventory.json").read_text())
        data["source_files"]["main.py"] = "0"*64
        bad.write_text(json.dumps(data))
        try:
            CoreAdapter(build_receipt=bad)
        except CoreError:
            pass
        else:
            raise SystemExit("Changed Core inventory accepted.")
    core = CoreAdapter(build_receipt=report / "core-source-inventory.json")
    workspace = Workspace(core)
    original = workspace.create("profile-offline-reference")
    before = dict(workspace.files)
    require(original["diagnostic"]["verified"] is True)
    changes = {"public_name": "Offline research reference", "divergent_thinking_weight_float": 0.65}
    proposal = workspace.propose(workspace.token, changes)
    saved = workspace.confirm(workspace.token, proposal["proposal"])
    require(saved["saved"]["verified"] is True and workspace.files == before)
    raw = workspace.export(workspace.token)
    after = read_archive(raw)
    require(set(before) == set(after))
    require({p for p in after if after[p] != before[p]} == {SOCIAL, ORCHESTRA, MANIFEST})
    reloaded = Workspace(core).open(after)
    root = saved["saved"]["integrity"]["payload"]["computed"]
    require(reloaded["diagnostic"]["verified"] is True and
            reloaded["diagnostic"]["integrity"]["payload"]["computed"] == root)
    require({f["key"]: f["value"] for f in reloaded["fields"] if f["key"] in changes} == changes)
    (report / "offline-reference.rgd").write_bytes(raw)
    (report / "offline-authoring-result.json").write_text(json.dumps({
        "status": "PASS_TEST_ONLY_OFFLINE_AUTHORING",
        "installed_wheels": len(expected),
        "normal_cli_offline_admission": "REFUSED_WITHOUT_TRUSTED_PROVENANCE",
        "source_inventory_replayed": True,
        "changed_inventory_refused": True,
        "source_root": root,
        "archive_sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
        "original_preserved": True,
        "publisher_verified": False,
        "registry_admitted": False,
        "manager_installed": False,
        "grants_authority": False,
    }, indent=2, sort_keys=True) + "\n")
    print("PROFILE_01F2_OFFLINE_EDITOR_ROUNDTRIP_PASS", root)


if __name__ == "__main__":
    main()
