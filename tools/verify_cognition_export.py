"""CI-only installed consumer check; no Profile import or runtime dependency."""
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys

from rgd_cognition.contracts import local_digest


def require(condition):
    if not condition:
        raise SystemExit("PROFILE_01E_COGNITION_ACCEPTANCE_FAILED")


def main():
    bundle = Path(sys.argv[1])
    receipt = json.loads((bundle / "receipt.json").read_text())
    source = bundle / "source"
    root = receipt["source_root"]
    require(find_spec("rgd_profile") is None)

    def cli(command, extra, text=None):
        args = [sys.executable, "-I", "-m", "rgd_cognition", command,
                "--context-profile-root", str(source), "--context-source-root", root,
                "--disclose-persona", "--disclose-aspirations", "--disclose-preferences", *extra]
        return subprocess.run(args, input=text, capture_output=True, text=True,
                              check=True, timeout=60).stdout

    flags = ("profile_selection_attested", "physical_identity_verified", "provider_attempted",
             "answer_admitted", "work_admitted", "may_actuate", "grants_authority")
    report = json.loads(cli("self-knowledge", ["--json", "--topic", "all"]))
    digest = report.pop("report_sha256")
    require(local_digest(report) == digest)
    require(report["source_root"] == root and report["reference_status"] == "SOURCE_INTEGRITY_VERIFIED")
    require(report["identity_status"] == "UNBOUND" and all(report[k] is False for k in flags))
    sections = report["sections"]
    require(sections["kernel"]["fields"]["selected_module_count"] == 30)
    for name in ("persona", "aspirations"):
        require(sections[name]["state"] == "UNSELECTED" and "fields" not in sections[name])
    orchestra = sections["orchestra"]
    require(orchestra["state"] == "DISCLOSED")
    require(orchestra["fields"]["runtime_mode"] == "UNKNOWN")
    require(orchestra["fields"]["soft_weights"] == {
        "task_success_weight_float": 0.8, "divergent_thinking_weight_float": 0.65})
    require(orchestra["source_sha256"] == "sha256:" + receipt["files"]["spec/04_volition/orchestra.jsonc"])
    require("Template Target" not in json.dumps(report))

    dialogue = cli("converse", ["--diagnostics"],
                   "Chi sei?\nE il nome?\nE le preferenze?\nCome lo sai?\n/exit\n")
    replies = [json.loads(line)["conversation"] for line in dialogue.splitlines()
               if line.startswith('{"conversation":')]
    require(len(replies) == 4)
    for reply in replies:
        data = dict(reply)
        digest = data.pop("reply_sha256")
        require(local_digest(data) == digest)
        require(all(reply[k] is False for k in flags))
    require(replies[1]["resolution"] == "CONTEXTUAL")
    require("non è selezionato" in replies[1]["text"])
    require(replies[2]["resolution"] == "CONTEXTUAL")
    require("0.65" in replies[2]["text"] and "0.8" in replies[2]["text"])
    require(replies[3]["resolution"] == "SOURCE_EXPLANATION")
    require(replies[3]["source_refs"] == replies[2]["source_refs"])
    require("Template Target" not in dialogue and "Profile Browser Research" not in dialogue)
    after = {p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in source.rglob("*") if p.is_file()}
    require(after == receipt["files"])
    print("PROFILE_01E_INSTALLED_COGNITION_EXPORT_PASS", root)
    print("UNSELECTED_PERSONA_AND_ASPIRATIONS; TWO_SOFT_WEIGHTS_DISCLOSED; NO_AUTHORITY")


if __name__ == "__main__":
    main()
