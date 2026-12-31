"""Materialize the one shared source package for this deployment only."""
from pathlib import Path
import shutil

here = Path(__file__).resolve().parent
source = here.parent / "src" / "rgd_profile"
destination = here / "_generated" / "rgd_profile"
if not (source / "workspace.py").is_file() or not (source / "static/index.html").is_file():
    raise SystemExit("Shared Profile source is not available in the Vercel build.")
if any(item.is_symlink() for item in source.rglob("*")):
    raise SystemExit("Unexpected source link.")
if destination.exists():
    shutil.rmtree(destination)
shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
assert (destination / "static/app.js").read_bytes() == (source / "static/app.js").read_bytes()
print("Staged shared RGD Profile source and UI for Preview.")

# Assert provenance before the platform's packaging step can remove dist-info.
import sys
sys.path.insert(0, str(destination.parent))
from rgd_profile.core_adapter import CoreAdapter, CORE_COMMIT
adapter = CoreAdapter()
adapter.write_build_receipt(destination.parent / "core-build.json")
print("Verified exact installed Core at " + CORE_COMMIT + "; wrote source inventory receipt.")
