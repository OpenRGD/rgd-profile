"""Vercel-only entry point; no second authoring implementation."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
staged = here / "_generated"
# Framework discovery may import before the build hook. In that case the
# checked-out shared source is available. The runtime bundle uses staged bytes.
source = staged if (staged / "rgd_profile").is_dir() else here.parent / "src"
sys.path.insert(0, str(source))
from rgd_profile.preview import make_app

app = make_app(build_receipt=staged / "core-build.json")
