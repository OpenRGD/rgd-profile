import base64
import json
import tempfile
from pathlib import Path
from unittest import TestCase
from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.domain_fields import ASPIRATIONS, BODY, CAL, ALIGNMENT, ORCHESTRA, SOCIAL, parsed
from rgd_profile.workspace import Workspace, MANIFEST, KERNEL, archive_project, materialize, read_directory, read_archive
from rgd_profile.templates import template_catalog, template_proposal, TemplateError


class TemplateTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=CoreAdapter()

    def create(self,name):
        w=Workspace(self.core)
        w.create(name)
        return w

    def encode(self,files):
        return base64.b64encode(archive_project(files)).decode("ascii")

    def reseal(self,files):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"candidate"
            materialize(files,root)
            self.assertTrue(self.core.reseal(root)["verified"])
            return read_directory(root)

    def test_preset_advisory_and_target_identity(self):
        target=self.create("target-preset")
        source=dict(target.files)
        self.assertEqual(len(template_catalog()),3)
        result=template_proposal(target,{"mode":"preset","preset":"research",
                                         "draft":{"public_name":"Keep my name"}})
        self.assertTrue(result["suggestions"])
        self.assertTrue(all(s["group"]=="orchestra" for s in result["suggestions"]))
        self.assertEqual(target.files,source)
        self.assertIsNone(target.pending)
        self.assertIsNone(target.saved)
        with self.assertRaises(TemplateError):
            template_proposal(target,{"mode":"preset","preset":"unknown","draft":{}})
        with self.assertRaises(TemplateError):
            template_proposal(target,{"mode":"preset","preset":"research","draft":{"risk_margin_weight_float":0}})

    def test_donor_semantic_matching_and_exact_target_preservation(self):
        target=self.create("target-robot")
        donor=self.create("donor-robot")
        before=dict(target.files)
        changes={"public_name":"Donor name","primary_role":"DONOR_ROLE","preferred_pronoun":"THEY",
                 "language_default":"IT_IT","divergent_thinking_weight_float":0.75,
                 "aspiration_description_0":"Advance shared robotics knowledge.",
                 "learning_target_0":0.99}
        proposal=donor.propose(donor.token,changes)
        donor.confirm(donor.token,proposal["proposal"])
        donor_files=read_archive(donor.export(donor.token))
        doc,_=parsed(donor_files,ASPIRATIONS)
        doc["core_aspirations_list"].reverse()
        goals=doc["learning_goals_map"]
        key=sorted(goals)[0]
        goals[key]["target_skill_ref_str"]="different.skill.reference"
        goals[key]["current_progress_pct_float"]=0.99
        donor_files[ASPIRATIONS]=json.dumps(doc).encode()
        donor_files=self.reseal(donor_files)
        result=template_proposal(target,{"mode":"donor","donor":self.encode(donor_files),
                                        "draft":{"public_name":"My target","language_default":"FR_FR"}})
        proposed={s["key"]:s["value"] for s in result["suggestions"]}
        self.assertEqual(proposed,{"language_default":"IT_IT","divergent_thinking_weight_float":0.75,
                                  "aspiration_description_0":"Advance shared robotics knowledge."})
        self.assertEqual(next(s for s in result["suggestions"] if s["key"]=="language_default")["before"],"FR_FR")
        self.assertTrue(any("Learning target" in s["label"] for s in result["skipped"]))
        self.assertEqual(target.files,before)
        self.assertIsNone(target.pending)
        self.assertIsNone(target.saved)
        selected={k:proposed[k] for k in ("language_default","divergent_thinking_weight_float")}
        draft=target.propose(target.token,selected)
        target.confirm(target.token,draft["proposal"])
        revision=read_archive(target.export(target.token))
        self.assertEqual({p for p in before if before[p]!=revision[p]},{SOCIAL,ORCHESTRA,MANIFEST})
        for p in (BODY,CAL,ALIGNMENT,KERNEL,ASPIRATIONS):
            self.assertEqual(before[p],revision[p])
        original_social,_=parsed(before,SOCIAL)
        new_social,_=parsed(revision,SOCIAL)
        self.assertEqual(original_social["persona_group"],new_social["persona_group"])
        self.assertEqual(original_social["decentralized_identity_config"],new_social["decentralized_identity_config"])
        self.assertTrue(Workspace(self.core).open(revision)["diagnostic"]["verified"])

    def test_invalid_or_incompatible_donor(self):
        target=self.create("target-invalid")
        donor=self.create("donor-invalid")
        files=dict(donor.files)
        encoded=self.encode(files)
        with self.assertRaises(TemplateError):
            template_proposal(target,{"mode":"donor","donor":encoded,"draft":{}},max_donor=16)
        files[SOCIAL]+=b"\n// changed without reseal\n"
        with self.assertRaises(TemplateError):
            template_proposal(target,{"mode":"donor","donor":self.encode(files),"draft":{}})
        files=dict(donor.files)
        manifest,_=parsed(files,MANIFEST)
        manifest["meta_group"]["rgd_standard_version_semver_str"]="9.0.0"
        files[MANIFEST]=json.dumps(manifest).encode()
        files=self.reseal(files)
        with self.assertRaises(TemplateError):
            template_proposal(target,{"mode":"donor","donor":self.encode(files),"draft":{}})
        self.assertIsNone(target.pending)
