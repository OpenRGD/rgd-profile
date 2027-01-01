import io
import json
from urllib.error import HTTPError
from unittest import TestCase
from unittest.mock import patch
from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.workspace import Workspace
from rgd_profile.assistant import (interview, AssistantError, context, guided_questions,
                                  gateway_model, gateway_credential, PILOT_MODEL)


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
            answers.append({"topic":q["topic"],"question":q["prompt"],"answer":answer})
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
        data["answers"]=[{"topic":"communication","question":"Which language?","answer":"Italian"}]
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=ask)
        def propose(key,value):
            return lambda *args:{"question":None,"topic":None,"suggestions":[{"key":key,"value_json":value,"reason":"User intent","basis":["answer:communication"]}],"cautions":[]}
        self.assertEqual(interview(self.workspace,data,model=propose("language_default",'"IT_IT"'))["suggestions"][0]["value"],"IT_IT")
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=propose("did_public_id_str",'"forged"'))
        with self.assertRaises(ValueError):
            interview(self.workspace,data,model=propose("divergent_thinking_weight_float","2"))
        self.assertIsNone(self.workspace.pending)
        with patch.dict("os.environ",{"PROFILE_AI_MODEL":"","AI_GATEWAY_API_KEY":""}):
            with self.assertRaises(AssistantError):
                interview(self.workspace,data)


    def test_gateway_request_scoped_oidc_and_structured_output(self):
        _,_,projection=context(self.workspace,{})
        answers=[{"topic":"communication","question":"Which language should it use?","answer":"Italian"}]
        output={"question":None,"topic":None,"suggestions":[
            {"key":"language_default","value_json":'"IT_IT"',"reason":"Language explicitly requested.","basis":["answer:communication"]}],"cautions":[]}
        wire=json.dumps({"status":"completed","output":[{"type":"message","content":[
            {"type":"output_text","text":json.dumps(output)}]}]}).encode()
        with patch.dict("os.environ",{"PROFILE_AI_ENABLED":"1","PROFILE_AI_MODEL":PILOT_MODEL,
                        "VERCEL_ENV":"preview","AI_GATEWAY_API_KEY":"local-only-test-key"},clear=False):
            self.assertIsNone(gateway_credential(hosted=True))
            self.assertEqual(gateway_credential(hosted=True,oidc_token="test-oidc"),"test-oidc")
            with patch("rgd_profile.assistant.build_opener") as opener:
                opener.return_value.open.return_value.__enter__.return_value=io.BytesIO(wire)
                result=gateway_model(projection,"Synthetic research robot.",answers,hosted=True,oidc_token="test-oidc")
                self.assertEqual(result,output)
                req=opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url,"https://ai-gateway.vercel.sh/v1/responses")
                self.assertEqual(req.get_header("Authorization"),"Bearer test-oidc")
                body=json.loads(req.data)
                self.assertEqual(body["model"],PILOT_MODEL)
                self.assertFalse(body["store"])
                self.assertEqual(body["tool_choice"],"none")
                self.assertTrue(body["providerOptions"]["gateway"]["zeroDataRetention"])
                self.assertTrue(body["providerOptions"]["gateway"]["disallowPromptTraining"])
                self.assertEqual(json.loads(body["input"])["answers"],answers)
                self.assertNotIn("communication",body["text"]["format"]["schema"]["properties"]["topic"]["enum"])
            with patch("rgd_profile.assistant.build_opener") as opener:
                opener.return_value.open.side_effect=HTTPError("https://ai-gateway.vercel.sh",402,"budget",{},io.BytesIO())
                with self.assertRaises(AssistantError) as error:
                    gateway_model(projection,"Synthetic research robot.",answers,hosted=True,oidc_token="test-oidc")
                self.assertEqual(error.exception.status,402)
                self.assertEqual(opener.return_value.open.call_count,1)
        with patch.dict("os.environ",{"PROFILE_AI_ENABLED":"0","PROFILE_AI_MODEL":PILOT_MODEL,
                        "VERCEL_ENV":"preview"}):
            self.assertIsNone(gateway_credential(hosted=True,oidc_token="test-oidc"))

    def test_adaptive_transcript_and_evidence(self):
        answers=[{"topic":"communication","question":"Which language?","answer":"Italian"}]
        data=self.payload(mode="ai",story="Curious research companion.",consent=True,answers=answers)
        def model(projection,story,transcript):
            self.assertEqual(transcript,answers)
            return {"question":None,"topic":None,"suggestions":[
                {"key":"language_default","value_json":'"IT_IT"',"reason":"Explicit answer","basis":["answer:communication"]}],"cautions":[]}
        result=interview(self.workspace,data,model=model)
        self.assertEqual(result["suggestions"][0]["basis"],["answer:communication"])
        answers[0]["answer"]=""
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=model)
        def repeated(*args):
            return {"question":"Another language?","topic":"communication","suggestions":[],"cautions":[]}
        with self.assertRaises(AssistantError):
            interview(self.workspace,data,model=repeated)
        self.assertIsNone(self.workspace.pending)
