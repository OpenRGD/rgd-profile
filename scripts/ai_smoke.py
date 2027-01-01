"""Opt-in live synthetic model smoke. Run only with an admitted budget.

Use the reviewed installed Profile/Core environment. No user files or secrets
are printed; credential is read by the adapter. At most four paid requests.
This checks the real provider, not hosted request-time OIDC or the browser.
"""
import json
import os
from rgd_profile.assistant import interview, ai_available, PILOT_MODEL, MAX_FOLLOWUPS
from rgd_profile.core_adapter import CoreAdapter
from rgd_profile.workspace import Workspace

if os.environ.get("PROFILE_AI_SMOKE")!="1" or not ai_available():
    raise SystemExit("Explicit PROFILE_AI_SMOKE=1 and admitted AI configuration required.")
w=Workspace(CoreAdapter())
w.create("profile-ai-smoke")
source=dict(w.files)
payload={"mode":"ai","story":"This is a fictional research robot. Name it Aster, use Italian, and prefer creative alternatives. Keep the existing research aspiration and all protected fields unchanged.",
         "answers":[],"draft":{},"consent":True}
calls=0
for _ in range(MAX_FOLLOWUPS+1):
    r=interview(w,payload)
    calls+=1
    if r["complete"]:
        break
    q=r["question"]
    # No fabricated user preferences. The fixed synthetic story is the only evidence.
    payload["answers"].append({"topic":q["topic"],"question":q["prompt"],"answer":""})
else:
    raise SystemExit("Provider failed to complete within the interview limit.")
changes={s["key"]:s["value"] for s in r["suggestions"]}
if not changes or not ({"public_name","language_default","divergent_thinking_weight_float"} & set(changes)):
    raise SystemExit("No meaningful synthetic suggestion returned.")
if w.files!=source or w.pending is not None or w.saved is not None:
    raise SystemExit("Advisory operation unexpectedly mutated workspace.")
print(json.dumps({"status":"PASS","model":PILOT_MODEL,"calls":calls,
                  "suggested_keys":sorted(changes),"source_unchanged":True}))
