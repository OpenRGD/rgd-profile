import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.workspace import Workspace
from rgd_profile.assistant import interview, AssistantError, context, guided_questions


class AssistantTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace=Workspace(CoreAdapter())
        cls.workspace.create("assistant-reference")

    def payload(self,**kw):
        return dict(mode="guided",story="",answers=[],draft={},consent=False,**kw) if not kw else {
            **dict(mode="guided",story="",answers=[],draft={},consent=False),**kw}

    def test_guided_existing_fields_no_mutation(self):
        w=self.workspace
        original=dict(w.files)
        policy,values,projection=context(w,{})
        questions=guided_questions(policy,values)
        self.assertEqual(len(questions),4)
        answers=[]
        for q in questions:
            res=interview(w,self.payload(answers=answers))
            self.assertEqual(res["question"],q)
            answer={"identity":"Aster","mission":"Advance shared robotics knowledge.",
                    "communication":"IT_IT","orchestra":"0.75"}[q["topic"]]
            answers.append({"topic":q["topic"],"answer":answer})
        res=interview(w,self.payload(answers=answers))
        self.assertTrue(res["complete"])
        self.assertEqual(len(res["suggestions"]),4)
        self.assertEqual(w.files,original)
        self.assertIsNone(w.pending)
        self.assertIsNone(w.saved)
        self.assertNotIn("did_public_id_str",str(projection))
        self.assertNotIn("robot_identification_number_str",str(projection))

    def test_ai_consent_followup_and_protected_field_refusal(self):
        calls=[]
        def ask(projection,story,answers):
            calls.append(1)
            return {"question":"Which language?","topic":"communication","suggestions":[],"cautions":[]}
        data=self.payload(mode="ai",story="Curious research companion.")
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=ask)
        self.assertEqual(calls,[])
        data["consent"]=True
        self.assertEqual(interview(self.workspace,data,model=ask)["question"]["topic"],"communication")
        data["answers"]=[{"topic":"communication","answer":"Italian"}]
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=ask)
        def propose(key,value):
            return lambda *args:{"question":None,"topic":None,"suggestions":[{"key":key,"value_json":value,"reason":"User intent"}],"cautions":[]}
        self.assertEqual(interview(self.workspace,data,model=propose("language_default",'"IT_IT"'))["suggestions"][0]["value"],"IT_IT")
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=propose("did_public_id_str",'"forged"'))
        with self.assertRaises(ValueError):
            interview(self.workspace,data,model=propose("divergent_thinking_weight_float","2"))
        self.assertIsNone(self.workspace.pending)
        with patch.dict("os.environ",{"PROFILE_AI_MODEL":"","AI_GATEWAY_API_KEY":""}):
            with self.assertRaises(AssistantError):
                interview(self.workspace,data)
