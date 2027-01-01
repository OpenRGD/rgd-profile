import base64
import json
import os
from unittest import TestCase
from unittest.mock import patch

from rgd_profile.preview import MAX_ZIP, make_app
from rgd_profile.workspace import read_archive, SOCIAL, KERNEL

ORIGIN = "http://127.0.0.1:8123"
HEADERS = {"Origin":ORIGIN,"X-Profile-Preview":"1","Sec-Fetch-Site":"same-origin"}


class PreviewTests(TestCase):
    def client(self):
        # A fresh app per request demonstrates absence of server sessions.
        return make_app(test_origin=ORIGIN).test_client()

    def post(self, payload, headers=HEADERS):
        return self.client().post("/api/preview", base_url=ORIGIN, json=payload, headers=headers)

    def test_stateless_real_core(self):
        original = self.post({"op":"new","name":"preview-reference"})
        self.assertEqual(original.status_code, 200, original.get_data(as_text=True)[:300])
        source = original.json["archive"]
        base = original.json["state"]["base"]
        changes = {"public_name":"Preview Research", "divergent_thinking_weight_float":0.65,
                   "primary_role":"RESEARCH_ASSISTANT","language_default":"IT_IT",
                   "aspiration_description_0":"Support verified community research."}
        payload = {"archive":source,"base":base,"changes":changes}
        proposed = self.post({"op":"propose",**payload})
        self.assertEqual(proposed.status_code,200)
        proposal = proposed.json["state"]["proposal"]
        self.assertEqual(len(proposed.json["state"]["pending"]),len(changes))
        self.assertEqual(self.post({"op":"confirm",**payload,"proposal":"sha256:"+"0"*64}).status_code,400)
        self.assertEqual(self.post({"op":"confirm",**payload,"changes":{"public_name":"Different"},"proposal":proposal}).status_code,400)
        self.assertEqual(self.post({"op":"propose",**payload,"base":"sha256:"+"0"*64}).status_code,400)
        self.assertEqual(self.post({"op":"propose",**payload,"changes":{"did_public_id_str":"no"}}).status_code,400)
        confirmed = self.post({"op":"confirm",**payload,"proposal":proposal})
        self.assertEqual(confirmed.status_code,200,confirmed.get_data(as_text=True)[:300])
        self.assertTrue(confirmed.json["state"]["saved"]["verified"])
        revised = confirmed.json["archive"]
        before = read_archive(base64.b64decode(source))
        after = read_archive(base64.b64decode(revised))
        self.assertEqual(before[KERNEL],after[KERNEL])
        self.assertIn(b"Preview Research",after[SOCIAL])
        reopened = self.post({"op":"import","archive":revised})
        self.assertTrue(reopened.json["state"]["diagnostic"]["verified"])
        self.assertNotEqual(base,reopened.json["state"]["base"])
        self.assertEqual({f["key"]:f["value"] for f in reopened.json["state"]["fields"] if f["key"] in changes},changes)
        original_again = self.post({"op":"import","archive":source})
        self.assertEqual(base,original_again.json["state"]["base"])
        self.assertIsNone(self.client().get("/api/state",base_url=ORIGIN).json["base"])

    def test_preview_boundary(self):
        self.assertEqual(self.client().get("/",base_url=ORIGIN).status_code,200)
        self.assertIn(b'data-mode="preview"',self.client().get("/",base_url=ORIGIN).data)
        self.assertEqual(self.post({"op":"new","name":"test"},headers={**HEADERS,"Origin":"http://example.invalid"}).status_code,403)
        self.assertEqual(self.post({"op":"new","name":"test"},headers={}).status_code,403)
        self.assertEqual(self.post({"op":"import","archive":"A"*4_000_004}).status_code,400)
        with patch.dict(os.environ, {"VERCEL_ENV":"production","VERCEL_URL":"test.vercel.app"}):
            self.assertEqual(make_app().test_client().get("/",base_url="https://test.vercel.app").status_code,403)
        with patch.dict(os.environ, {"VERCEL_ENV":"preview","VERCEL_URL":"test.vercel.app"}):
            app=make_app().test_client()
            self.assertEqual(app.get("/",base_url="https://evil.vercel.app").status_code,403)
            self.assertEqual(app.get("/",base_url="https://test.vercel.app").status_code,200)
