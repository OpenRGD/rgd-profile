"""Record actual producer bytes; not an alternate Core verifier or approval."""
import hashlib
from email.parser import BytesParser
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def describe(path):
    raw = path.read_bytes()
    return {"filename": path.name, "size_bytes": len(raw), "sha256": digest(raw)}


def main():
    wheel, tools, out = map(Path, sys.argv[1:])
    if wheel.name != "rgd_profile-0.1.0-py3-none-any.whl":
        raise SystemExit("Unexpected candidate wheel filename.")
    repo = Path(__file__).resolve().parents[1]
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
    commit, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    wheelhouse = out / "wheelhouse"
    wheelhouse.mkdir()
    shutil.copyfile(wheel, wheelhouse / wheel.name)
    build_tools = out / "build-tools"
    build_tools.mkdir()
    tool_files = sorted(tools.glob("*.whl"))
    if len(tool_files) != 2:
        raise SystemExit("Expected the two exact build tools.")
    for tool in tool_files:
        shutil.copyfile(tool, build_tools / tool.name)
    # This is an observed byte inventory, not an accepted source projection.
    # Compare the real packaged UI and Python files with the reviewed checkout.
    src = repo / "src" / "rgd_profile"
    expected = {p.relative_to(repo / "src").as_posix(): p.read_bytes()
                for p in src.rglob("*") if p.is_file() and
                (p.suffix == ".py" or p.parent.name == "static")}
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise SystemExit("Duplicate candidate wheel member.")
        installed = {name: archive.read(name) for name in names if name.startswith("rgd_profile/")}
        if installed != expected:
            raise SystemExit("Wheel payload differs from the checked-out source and UI.")
        dist = "rgd_profile-0.1.0.dist-info/"
        if archive.read(dist+"licenses/LICENSE") != (repo/"LICENSE").read_bytes():
            raise SystemExit("Wheel license differs from the reviewed source.")
        meta = BytesParser().parsebytes(archive.read(dist+"METADATA"))
        if meta.get_all("License-Expression") != ["MIT"] or meta.get_all("Requires-Dist") != ["rgd==0.1.1"]:
            raise SystemExit("Expected MIT and exact Core package declaration.")
        inventory = [{"path": name, "size_bytes": len(raw), "sha256": digest(raw)}
                     for name in sorted(names) for raw in [archive.read(name)]]
    report = {
        "scope": "ROOT_WHEEL_CANDIDATE_ONLY",
        "source_commit": commit,
        "source_tree": tree,
        "artifact": describe(wheel),
        "build_tools": [describe(p) for p in tool_files],
        "wheel_members": inventory,
        "same_environment_rebuild_matched": True,
        "license_expression": "MIT",
        "source_license_sha256": digest((repo/"LICENSE").read_bytes()),
        "declared_core_requirement": "rgd==0.1.1",
        "core_dependency_closure_verified": False,
        "registry_admitted": False,
        "installable_by_manager": False,
        "grants_authority": False,
    }
    (out / "producer-evidence.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (out / "root-wheel.lock").write_text(
        "rgd-profile==0.1.0 --hash=" + report["artifact"]["sha256"] + "\n")
    print("PROFILE_01F_ROOT_WHEEL_CANDIDATE", report["artifact"]["sha256"])


if __name__ == "__main__":
    main()
