"""Stateless protected Preview transport for the existing authoring workspace.

The platform authenticates users. The browser carries its own source archive.
Archive and proposal digests bind this workflow only, not identity or authority.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
from importlib import resources
import json
import os
import re
import secrets
from urllib.parse import urlsplit

from flask import Flask, Response, request
from werkzeug.exceptions import RequestEntityTooLarge

from .core_adapter import CORE_COMMIT, CoreAdapter, CoreError
from .workspace import Workspace, archive_project, read_archive
from .assistant import AssistantError, ai_status, interview
from .templates import TemplateError, template_catalog, template_proposal

MAX_ZIP = 3_000_000
MAX_REQUEST = 4_200_000
MAX_RESPONSE = 4_400_000
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8")}
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def encode_archive(raw):
    if not 0 < len(raw) <= MAX_ZIP:
        raise ValueError("Preview archive exceeds 3 MB; use the local editor.")
    return base64.b64encode(raw).decode("ascii")


def decode_archive(value):
    if not isinstance(value, str) or not 0 < len(value) <= 4_000_000:
        raise ValueError("Expected an RGD archive up to 3 MB.")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid archive encoding.") from None
    if not 0 < len(raw) <= MAX_ZIP:
        raise ValueError("Preview archive exceeds 3 MB.")
    return raw


def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate request key.")
        result[key] = value
    return result


def nonfinite(_value):
    raise ValueError("Nonfinite request number.")


def canonical_request(value):
    # Local workflow commitment only; this is not OPENRGD source-root hashing.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def proposal_digest(base, changes, diff):
    return digest(canonical_request({"profile": "rgd-profile-preview-v1", "core": CORE_COMMIT,
                                     "base": base, "changes": changes, "diff": diff}))


def projected_state(workspace, base, proposal=None, *, oidc_token=None):
    state = workspace.state()
    state["base"] = base
    state["proposal"] = proposal
    state.update(ai_status(hosted=True,oidc_token=oidc_token))
    state["template_presets"] = template_catalog()
    # Do not expose subprocess diagnostics containing ephemeral server paths.
    for diagnostic in (state["diagnostic"], state["saved"]):
        if diagnostic:
            for key in ("integrity", "structure"):
                item = diagnostic[key]
                if item["diagnostic"]:
                    item["diagnostic"] = "Core returned a diagnostic; inspect the document locally."
    return state


def operate(data, *, build_receipt=None, oidc_token=None):
    """No global document state: every operation uses a new private Workspace."""
    if not isinstance(data, dict):
        raise ValueError("Expected a request object.")
    op = data.get("op")
    shapes = {
        "new": {"op", "name"}, "import": {"op", "archive"},
        "document": {"op", "archive", "base", "name"},
        "propose": {"op", "archive", "base", "changes"},
        "discard": {"op", "archive", "base"},
        "confirm": {"op", "archive", "base", "changes", "proposal"},
        "assist": {"op", "archive", "base", "interview"},
        "template": {"op", "archive", "base", "template"},
    }
    if not isinstance(op, str) or op not in shapes or set(data) != shapes[op]:
        raise ValueError("Unknown or malformed preview operation.")
    workspace = Workspace(CoreAdapter(build_receipt=build_receipt))
    if op == "new":
        workspace.create(data["name"])
        if not workspace.diagnostic["verified"]:
            raise CoreError("Core reference could not be verified.")
        archive = archive_project(workspace.files)
        return {"state": projected_state(workspace, digest(archive), oidc_token=oidc_token),
                "archive": encode_archive(archive)}

    raw = decode_archive(data["archive"])
    base = digest(raw)
    if op != "import" and (not isinstance(data["base"], str) or data["base"] != base):
        raise ValueError("The source document changed. Reopen and review.")
    workspace.open(read_archive(raw))
    if op in ("import", "discard"):
        return {"state": projected_state(workspace, base, oidc_token=oidc_token)}
    if op == "document":
        if not isinstance(data["name"], str):
            raise ValueError("Invalid document name.")
        return {"text": workspace.document(workspace.token, data["name"])}
    if op == "assist":
        return {"assistant": interview(workspace, data["interview"],hosted=True,oidc_token=oidc_token)}
    if op == "template":
        return {"template": template_proposal(workspace, data["template"], max_donor=MAX_ZIP-len(raw))}
    changes = data["changes"]
    if not isinstance(changes, dict):
        raise ValueError("Invalid changes.")
    # Deterministic field order across stateless requests.
    changes = dict(sorted(changes.items()))
    proposed = workspace.propose(workspace.token, changes)
    expected = proposal_digest(base, changes, proposed["pending"])
    if op == "propose":
        return {"state": projected_state(workspace, base, expected, oidc_token=oidc_token)}
    supplied = data["proposal"]
    if not isinstance(supplied, str) or not DIGEST.fullmatch(supplied) or not secrets.compare_digest(expected, supplied):
        raise ValueError("The reviewed proposal changed. Review it again.")
    workspace.confirm(workspace.token, proposed["proposal"])
    archive = workspace.export(workspace.token)
    return {"state": projected_state(workspace, base, oidc_token=oidc_token), "archive": encode_archive(archive)}


def make_app(*, test_origin=None, build_receipt=None):
    """test_origin is exclusively for the loopback WSGI acceptance harness."""
    if test_origin is not None:
        parsed = urlsplit(test_origin)
        if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
                or parsed.port is None or parsed.path or parsed.query or parsed.fragment
                or parsed.username or parsed.password):
            raise ValueError("Test origin must be explicit loopback.")
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST

    def reply(obj, status=200):
        raw = json.dumps(obj, ensure_ascii=True, allow_nan=False,
                         separators=(",", ":")).encode("ascii")
        if len(raw) > MAX_RESPONSE:
            return Response('{"error":"Preview response exceeds limit; use the local editor."}',
                            status=413, content_type="application/json")
        return Response(raw, status=status, content_type="application/json")

    def expected_origin():
        if test_origin:
            return test_origin if request.host == urlsplit(test_origin).netloc else None
        if os.environ.get("VERCEL_ENV") != "preview":
            return None
        hosts = {os.environ.get("VERCEL_URL"), os.environ.get("VERCEL_BRANCH_URL")}
        if request.host not in hosts or not request.host.endswith(".vercel.app"):
            return None
        return "https://" + request.host

    @app.before_request
    def gate():
        origin = expected_origin()
        if not origin:
            return reply({"error": "Protected preview only."}, 403)
        if request.method == "POST":
            if (request.headers.get("Origin") != origin
                    or request.headers.get("X-Profile-Preview") != "1"
                    or request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
                return reply({"error": "Cross-origin preview request refused."}, 403)
            if request.mimetype != "application/json":
                return reply({"error": "Expected JSON preview request."}, 415)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return reply({"error": "Preview request exceeds limit."}, 413)

    def asset():
        name, media = ASSETS[request.path]
        raw = resources.files("rgd_profile").joinpath("static", name).read_bytes()
        if name == "index.html":
            raw = raw.replace(b'<body data-mode="local">', b'<body data-mode="preview">', 1)
        return Response(raw, content_type=media)

    for path in ASSETS:
        app.add_url_rule(path, endpoint="asset:" + path, view_func=asset, methods=["GET"])

    def current_oidc():
        # This is the platform-injected request token, never supplied in JSON.
        # The local acceptance harness cannot enable the hosted credential.
        return request.headers.get("x-vercel-oidc-token") if test_origin is None else None

    @app.get("/api/state")
    def state():
        try:
            workspace = Workspace(CoreAdapter(build_receipt=build_receipt))
            state = workspace.state()
            state.update(ai_status(hosted=True,oidc_token=current_oidc()))
            state["template_presets"] = template_catalog()
            return reply(state)
        except CoreError as exc:
            return reply({"error": str(exc)}, 503)

    @app.get("/api/health")
    def health():
        # Fixed reference-only remote smoke; no supplied data, no persisted
        # files, no activation. It exercises the same authoring functions.
        try:
            workspace = Workspace(CoreAdapter(build_receipt=build_receipt))
            initial = workspace.create("profile-preview-health")
            base = initial["base"]
            if not initial["diagnostic"]["verified"]:
                raise CoreError("Reference verification failed.")
            draft = workspace.propose(base, {"public_name": "Preview Health Reference"})
            saved = workspace.confirm(base, draft["proposal"])
            reopened = Workspace(workspace.core).open(read_archive(workspace.export(base)))
            if not saved["saved"]["verified"] or not reopened["diagnostic"]["verified"]:
                raise CoreError("Reference roundtrip failed.")
            return reply({"status":"PASS","core_commit":CORE_COMMIT,
                          "reference_roundtrip":"VERIFIED","physical_readiness":"NOT_ASSESSED"})
        except (CoreError, ValueError, OSError) as exc:
            return reply({"error":"Pinned Core reference roundtrip failed."}, 503)

    @app.post("/api/preview")
    def preview():
        try:
            data = json.loads(request.get_data(cache=False), object_pairs_hook=unique_pairs,
                              parse_constant=nonfinite)
            return reply(operate(data, build_receipt=build_receipt,oidc_token=current_oidc()))
        except TemplateError as exc:
            return reply({"error": str(exc)}, 400)
        except AssistantError as exc:
            return reply({"error": str(exc)}, exc.status)
        except CoreError:
            return reply({"error": "Core operation failed; source document was not modified."}, 422)
        except ValueError as exc:
            # Expose only fixed, reviewed authoring messages; never raw parser,
            # archive paths or subprocess output.
            allowed = {
                "No changes to review.",
                "The source document changed. Reopen and review.",
                "The reviewed proposal changed. Review it again.",
                "Public name must contain 1–80 printable characters.",
                "Preference must be between 0 and 1.",
                "Only the displayed editable fields may be changed.",
                "Core has not verified the base; inspection only.",
                "Choose a regular RGD project directory.",
                "Use a new simple project name.",
                "Preview archive exceeds 3 MB; use the local editor.",
                "Preview archive exceeds 3 MB.",
            }
            message = str(exc)
            # Field validation messages originate only from this bounded editor policy.
            safe_field_error = re.fullmatch(r"(?:Public name|Declared role|Preferred pronoun|Language|Speech pace \(WPM\)|Aspiration [0-9]+): enter (?:1–[0-9]+ printable characters|a whole number between [0-9]+ and [0-9]+)\.", message)
            return reply({"error": message if message in allowed or safe_field_error or message == "Language: enter a language tag such as EN_US or it-IT." else
                          "Preview request or document refused. Check the source, limits and reviewed changes."}, 400)
        except (KeyError, TypeError, RecursionError, OverflowError):
            return reply({"error": "Malformed preview request."}, 400)
        except OSError:
            return reply({"error": "Temporary workspace unavailable."}, 503)

    return app
