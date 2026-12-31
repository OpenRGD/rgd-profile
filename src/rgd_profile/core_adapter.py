"""One adapter to the exact reviewed Core CLI; no local source-root algorithm."""
from __future__ import annotations

import importlib.metadata as metadata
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


class CoreAdapter:
    def __init__(self):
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
