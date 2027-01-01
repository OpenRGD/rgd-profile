import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import zipfile

from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.workspace import (Workspace, archive_project, read_archive, read_directory,
                                   SOCIAL, ORCHESTRA, MANIFEST, KERNEL, DESCRIPTION)
from rgd_profile.jsonc_spans import read_spans, replace_values
from rgd_profile.cli import create_server


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = CoreAdapter()
        with tempfile.TemporaryDirectory() as tmp:
            cls.seed = read_directory(cls.core.init(Path(tmp), "profile-test-reference"))

    def test_lossless_spans(self):
        raw = b'{ /* keep */ "a": {"name": "old"}, "unknown": "// unchanged" }\r\n'
        result = replace_values(raw, {("a","name"): "new"})
        self.assertEqual(result, raw.replace(b'"old"', b'"new"'))
        with self.assertRaises(ValueError):
            read_spans('{"a":1,"a":2}')

    def test_real_core_roundtrip(self):
        w = Workspace(self.core)
        initial = w.open(read_archive(archive_project(self.seed)))
        self.assertTrue(initial["diagnostic"]["verified"])
        self.assertIn("public_name", {f["key"] for f in initial["fields"]})
        base = initial["base"]
        draft = w.propose(base, {"public_name": "A first draft"})
        self.assertTrue(draft["pending"])
        w.discard(base)
        with self.assertRaises(ValueError):
            w.confirm(base, draft["proposal"])
        with self.assertRaises(ValueError):
            w.propose(base, {"did_public_id_str": "not permitted"})
        draft = w.propose(base, {"public_name": "Research Assistant", "divergent_thinking_weight_float": 0.65})
        self.assertEqual(len(draft["pending"]), 2)
        saved = w.confirm(base, draft["proposal"])
        self.assertTrue(saved["saved"]["verified"])
        self.assertEqual(w.files, self.seed)
        revision = read_archive(w.export(base))
        self.assertEqual(set(revision), set(self.seed))
        self.assertEqual(revision[KERNEL], self.seed[KERNEL])
        self.assertEqual(revision[SOCIAL], self.seed[SOCIAL].replace(b'"BHL-A"', b'"Research Assistant"', 1))
        self.assertEqual({p for p in revision if revision[p] != self.seed[p]}, {SOCIAL, ORCHESTRA, MANIFEST})
        reopened = Workspace(self.core).open(revision)
        self.assertTrue(reopened["diagnostic"]["verified"])
        self.assertNotEqual(initial["diagnostic"]["integrity"]["payload"]["computed"],
                            reopened["diagnostic"]["integrity"]["payload"]["computed"])
        self.assertEqual(saved["saved"]["integrity"]["payload"]["computed"],
                         reopened["diagnostic"]["integrity"]["payload"]["computed"])

    def test_domain_authoring_exact_source_and_protected_boundaries(self):
        from rgd_profile.domain_fields import ASPIRATIONS, ALIGNMENT, CAL, BODY, editable_fields
        w = Workspace(self.core)
        initial = w.open(self.seed)
        fields = {f["key"]: f for f in initial["fields"]}
        changes = {"primary_role": "RESEARCH_ASSISTANT", "preferred_pronoun": "THEY",
                   "language_default": "IT_IT", "max_wpm_speed": 150,
                   "aspiration_description_0": "Contribute verified robotics research to the community.",
                   "learning_target_0": 0.96, "aesthetic_fidelity_weight_float": 0.6}
        self.assertTrue(set(changes) <= set(fields))
        self.assertEqual(fields["aspiration_description_0"]["group"], "mission")
        self.assertFalse(fields["primary_role"]["kernel_selected"])
        self.assertFalse(fields["aspiration_description_0"]["kernel_selected"])
        self.assertTrue(any(f["owner"] == "calibration" for f in initial["readonly"]))
        self.assertTrue(any(f["group"] == "constraints" for f in initial["readonly"]))
        base = initial["base"]
        for key, value in (("did_public_id_str", "forged"), ("current_progress_pct_float", 0.99),
                           ("risk_margin_weight_float", 0), ("reflex_layer_weight_float", 0),
                           ("confirmation_frequency_pct_float", 0), ("vocal_tone_enum", "invented"),
                           ("max_wpm_speed", True), ("max_wpm_speed", 301), ("language_default", "invalid value"),
                           ("aspiration_description_0", "x"*601)):
            with self.assertRaises(ValueError):
                w.propose(base, {key:value})
        proposal = w.propose(base, changes)
        self.assertEqual(len(proposal["pending"]), len(changes))
        saved = w.confirm(base, proposal["proposal"])
        self.assertTrue(saved["saved"]["verified"])
        revised = read_archive(w.export(base))
        self.assertEqual(w.files, self.seed)
        self.assertEqual({p for p in revised if revised[p] != self.seed[p]},
                         {SOCIAL, ASPIRATIONS, ORCHESTRA, MANIFEST})
        policy = editable_fields(self.seed)
        for file in (SOCIAL, ASPIRATIONS, ORCHESTRA):
            expected = replace_values(self.seed[file], {policy[k].path:v for k,v in changes.items() if policy[k].file==file})
            self.assertEqual(revised[file], expected)
        for file in (KERNEL, BODY, CAL, ALIGNMENT):
            self.assertEqual(revised[file], self.seed[file])
        reopened = Workspace(self.core).open(revised)
        self.assertTrue(reopened["diagnostic"]["verified"])
        self.assertEqual({f["key"]:f["value"] for f in reopened["fields"] if f["key"] in changes}, changes)
        # Missing or ambiguous source records do not become new authoring fields.
        ambiguous = dict(self.seed)
        ambiguous[ASPIRATIONS] = b'{"core_aspirations_list":[{"aspiration_id_str":"same","aspiration_description_str":"a","satisfaction_metric_str":"m"},{"aspiration_id_str":"same","aspiration_description_str":"b","satisfaction_metric_str":"m"}]}'
        self.assertFalse(any(k.startswith("aspiration_description_") for k in editable_fields(ambiguous)))

    def test_mismatch_and_archive_boundaries(self):
        w = Workspace(self.core)
        altered = dict(self.seed)
        altered[SOCIAL] += b"\n// changed\n"
        state = w.open(altered)
        self.assertFalse(state["diagnostic"]["verified"])
        self.assertEqual(state["fields"], [])
        with self.assertRaises(ValueError):
            w.propose(state["base"], {"public_name": "Test"})
        with self.assertRaises(ValueError):
            w.export(state["base"])
        for name in ("../escape", "/absolute", "spec/../../escape", "spec\\unsafe"):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as archive:
                archive.writestr(DESCRIPTION, "{}")
                archive.writestr(name, "bad")
            with self.assertRaises(ValueError):
                read_archive(out.getvalue())

    def test_ambiguous_project_root_matches_console_boundary(self):
        for names in (
            (DESCRIPTION, "extra/nested/" + DESCRIPTION),
            ("prefix" + DESCRIPTION,),
            ("extra/nested/" + DESCRIPTION,),
        ):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as archive:
                for name in names:
                    archive.writestr(name, "{}")
            with self.assertRaises(ValueError):
                read_archive(out.getvalue())

    def test_http_session_and_export(self):
        w = Workspace(self.core)
        server, token = create_server(w)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = "http://" + server.expected_host
        def call(path, data=None, *, auth=True, request_origin=origin, raw=False):
            headers = {"Origin": request_origin}
            if auth: headers["X-Profile-Session"] = token
            if data is not None and not raw: data = json.dumps(data).encode()
            with urlopen(Request(origin + path, data=data, headers=headers), timeout=80) as r:
                body = r.read()
                return body if path in ("/", "/api/export", "/app.js") else json.loads(body)
        try:
            self.assertIn(b"RGD Profile", call("/"))
            self.assertIn(b"/api/propose", call("/app.js"))
            with self.assertRaises(HTTPError) as e:
                call("/api/state", auth=False)
            self.assertEqual(e.exception.code, 403)
            with self.assertRaises(HTTPError) as e:
                call("/api/new", {"name":"wrong-origin"}, request_origin="http://example.invalid")
            self.assertEqual(e.exception.code, 403)
            state = call("/api/import", archive_project(self.seed), raw=True)
            base = state["base"]
            draft = call("/api/propose", {"base":base, "changes":{"public_name":"HTTP Profile"}})
            result = call("/api/confirm", {"base":base, "proposal":draft["proposal"]})
            self.assertTrue(result["saved"]["verified"])
            self.assertTrue(Workspace(self.core).open(read_archive(call("/api/export",{"base":base})))["diagnostic"]["verified"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)


if __name__ == "__main__":
    unittest.main()
