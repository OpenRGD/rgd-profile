"""Vercel-only entry point. The local wheel and CLI remain independent."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from rgd_profile.preview import make_app

app = make_app()
