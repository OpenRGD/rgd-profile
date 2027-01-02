"""CI-only bridge: exact browser download -> local source tree, no reseal.

The browser receipt is an acceptance artifact, not a normative RGD format,
an identity receipt or an attestation from an instance/selection owner.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.workspace import materialize, read_archive


def require(condition):
    if not condition:
        raise SystemExit("PROFILE_01E_EXPORT_STAGE_FAILED")


def main():
    archive, output = map(Path, sys.argv[1:])
    receipt = json.loads(Path(str(archive)+".receipt.json").read_text())
    require(set(receipt) == {"source_root", "archive_sha256"})
    require(all(isinstance(v, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", v)
                for v in receipt.values()))
    raw = archive.read_bytes()
    require("sha256:" + hashlib.sha256(raw).hexdigest() == receipt["archive_sha256"])
    files = read_archive(raw)
    output.mkdir()
    target = output / "source"
    materialize(files, target)
    result = CoreAdapter().inspect(target)
    require(result["verified"] is True)
    require(result["integrity"]["payload"]["computed"] == receipt["source_root"])
    # The source tree is the exact unpacked archive, not a second authoring run.
    (output / "receipt.json").write_text(json.dumps({
        **receipt,
        "files": {p: hashlib.sha256(data).hexdigest() for p, data in files.items()}
    }, sort_keys=True) + "\n")
    print("PROFILE_01E_BROWSER_EXPORT_STAGED", receipt["source_root"], receipt["archive_sha256"])


if __name__ == "__main__":
    main()
