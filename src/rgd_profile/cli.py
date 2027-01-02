"""Explicit loopback session; a single foreground process, no robot service."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib import resources
import json
from importlib.metadata import version
from pathlib import Path
import secrets
import sys
from urllib.parse import urlsplit
import webbrowser

from .core_adapter import CoreAdapter, CoreError
from .workspace import Workspace, MAX_ARCHIVE, read_archive, read_directory
from .assistant import AssistantError, ai_status, interview
from .templates import TemplateError, MAX_TEMPLATE_REQUEST, template_catalog, template_proposal

ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8")}


def create_server(workspace):
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def log_message(self, *_):
            pass

        def send_bytes(self, status, raw, media="application/json", download=False):
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if download:
                self.send_header("Content-Disposition", 'attachment; filename="profile-revision.rgd"')
            self.end_headers()
            self.wfile.write(raw)

        def reply(self, value, status=200):
            if isinstance(value, dict) and "fields" in value and "base" in value:
                value.update(ai_status())
                value["template_presets"] = template_catalog()
            self.send_bytes(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"))

        def authorize(self, mutation=False):
            origin = "http://" + self.server.expected_host
            if self.headers.get("Host") != self.server.expected_host:
                return False
            if mutation and self.headers.get("Origin") != origin:
                return False
            supplied = self.headers.get("X-Profile-Session", "")
            return secrets.compare_digest(supplied.encode(), token.encode())

        def do_GET(self):
            if self.headers.get("Host") != self.server.expected_host:
                self.reply({"error": "Invalid host."}, 403)
                return
            path = urlsplit(self.path).path
            if path in ASSETS and self.path == path:
                name, media = ASSETS[path]
                self.send_bytes(200, resources.files("rgd_profile").joinpath("static", name).read_bytes(), media)
            elif self.path == "/api/state" and self.authorize():
                self.reply(workspace.state())
            else:
                self.reply({"error": "Unavailable."}, 403 if path.startswith("/api/") else 404)

        def do_POST(self):
            if not self.authorize(mutation=True):
                self.reply({"error": "Session unavailable."}, 403)
                return
            try:
                if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
                    raise ValueError("Invalid request framing.")
                size = int(self.headers.get("Content-Length", "-1"))
                limit = {"/api/import": MAX_ARCHIVE, "/api/template": MAX_TEMPLATE_REQUEST,
                         "/api/assist": 131072}.get(self.path, 65536)
                if not 0 <= size <= limit:
                    raise ValueError("Request exceeds limit.")
                body = self.rfile.read(size)
                if len(body) != size:
                    raise ValueError("Incomplete request.")
                if self.path == "/api/import":
                    self.reply(workspace.open(read_archive(body)))
                    return
                def unique(pairs):
                    obj = {}
                    for key, value in pairs:
                        if key in obj:
                            raise ValueError("Duplicate request key.")
                        obj[key] = value
                    return obj
                data = json.loads(body, object_pairs_hook=unique)
                if not isinstance(data, dict):
                    raise ValueError("Expected request object.")
                base = data.get("base")
                if self.path == "/api/new":
                    self.reply(workspace.create(data.get("name")))
                elif self.path == "/api/propose":
                    self.reply(workspace.propose(base, data.get("changes")))
                elif self.path == "/api/discard":
                    self.reply(workspace.discard(base))
                elif self.path == "/api/confirm":
                    self.reply(workspace.confirm(base, data.get("proposal")))
                elif self.path == "/api/assist":
                    workspace.require_base(base)
                    self.reply({"assistant": interview(workspace, data.get("interview"))})
                elif self.path == "/api/template":
                    if set(data) != {"base", "template"}:
                        raise TemplateError("Malformed template request.")
                    workspace.require_base(base)
                    self.reply({"template": template_proposal(workspace, data["template"])})
                elif self.path == "/api/document":
                    self.reply({"text": workspace.document(base, data.get("name"))})
                elif self.path == "/api/export":
                    self.send_bytes(200, workspace.export(base), "application/zip", download=True)
                else:
                    self.reply({"error": "Unknown operation."}, 404)
            except AssistantError as exc:
                self.reply({"error": str(exc)}, exc.status)
            except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
                self.reply({"error": str(exc)[:240]}, 400)
            except OSError:
                self.reply({"error": "Workspace operation failed."}, 400)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.expected_host = "127.0.0.1:" + str(server.server_port)
    return server, token


def package_status():
    """Deterministic installed-package observation; no Core, server or device."""
    assets = resources.files("rgd_profile").joinpath("static")
    present = all(assets.joinpath(filename).is_file()
                  for filename, _media in ASSETS.values())
    result = {
        "package": "rgd-profile",
        "package_version": version("rgd-profile"),
        "entry_point": "rgd_profile.cli:main",
        "editor_assets_present": present,
        "core_state": "NOT_ASSESSED",
        "editor_started": False,
        "operational_state": "NOT_ASSESSED",
        "grants_authority": False,
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    return 0 if present else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["status"]:
        return package_status()
    parser = argparse.ArgumentParser(description="RGD Profile local authoring (status: read-only package observation)")
    parser.add_argument("--project", type=Path, help="Copy a local project directory or ZIP/RGD archive")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    try:
        workspace = Workspace(CoreAdapter())
        if args.project:
            if args.project.is_dir():
                workspace.open(read_directory(args.project))
            else:
                with args.project.open("rb") as stream:
                    workspace.open(read_archive(stream.read(MAX_ARCHIVE + 1)))
        server, token = create_server(workspace)
    except (CoreError, ValueError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")
    url = "http://" + server.expected_host + "/#" + token
    print("RGD Profile local session. Ctrl+C to stop.\n" + url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
