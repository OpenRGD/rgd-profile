"""Prepare candidate exact wheel lock using the shared application review emitter.

Two explicitly selected roots (Profile and its separately verified Core).
Not a D.4A single-root admission, provenance review or release approval.
Run only in trusted CI with fixed upstream tool imports.
"""
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import platform
import sys
import zipfile

from application_closure import candidate_application_lock
from target_evidence import pins, target


def main():
    report = Path(sys.argv[1])
    paths = sorted((report / "wheelhouse").glob("*.whl"))
    wheels = {p.name: p.read_bytes() for p in paths}
    lock, oversized = candidate_application_lock(wheels)
    selected = pins(lock)
    if selected.get("rgd-profile") != ("0.1.0", "sha256:0220ca290e2b0a5001c93fddfef479bd2a1b4d507e83c8583e35b38bd7c28e0e"):
        raise SystemExit("Profile root wheel changed.")
    if selected.get("rgd", ("", ""))[0] != "0.1.1":
        raise SystemExit("Core wheel version changed.")
    inventory = []
    for path in paths:
        raw = wheels[path.name]
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
            if len(names) != 1:
                raise SystemExit("Ambiguous wheel metadata.")
            meta = BytesParser().parsebytes(archive.read(names[0]))
        inventory.append({"filename": path.name, "name": meta["Name"], "version": meta["Version"],
                          "sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
                          "size_bytes": len(raw), "requires_dist": meta.get_all("Requires-Dist", [])})
    (report / "requirements.lock").write_bytes(lock)
    (report / "closure-evidence.json").write_text(json.dumps({
        "scope": "TWO_ROOT_OFFLINE_EDITOR_CANDIDATE",
        "target": target(platform.python_version()),
        "roots": ["rgd-profile", "rgd"],
        "profile_source_commit": "a0d7e16ef6dacde783cbe9d0f749f7b8d15c66a6",
        "core_source_commit": "2647c38320b3085a932a0c1eab3d9b1b3aa46e24",
        "constraint_source_commit": "ff4e8790fa8c5fe076366cd5491b87a78fef1bc5",
        "lock_sha256": "sha256:" + hashlib.sha256(lock).hexdigest(),
        "shared_review_commit": "567eef5ef020f9d1d57f606d3207a85fde8a3539",
        "outside_current_target_limits": oversized,
        "wheels": inventory,
        "package_provenance_verified": False,
        "registry_admitted": False,
        "installable_by_manager": False,
        "grants_authority": False,
    }, indent=2, sort_keys=True) + "\n")
    print("PROFILE_01F2_CANDIDATE_LOCK", len(inventory), "wheels; two explicit roots")
    print("PROFILE_01F2_CURRENT_TARGET_LIMITS", json.dumps(oversized))


if __name__ == "__main__":
    main()
