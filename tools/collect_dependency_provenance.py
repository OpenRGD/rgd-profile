"""CI preparation only: collect public PEP 740 objects, never approve their identities."""
from pathlib import Path
import hashlib
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def main():
    report = Path(sys.argv[1])
    closure = json.loads((report / "closure-evidence.json").read_text())
    proof_dir = report / "public-provenance"
    proof_dir.mkdir()
    rows = []
    for wheel in closure["wheels"]:
        name = re.sub(r"[-_.]+", "-", wheel["name"]).lower()
        filename, version = wheel["filename"], wheel["version"]
        row = {"name": name, "filename": filename, "wheel_sha256": wheel["sha256"],
               "publisher_verified": False}
        if name in ("rgd-profile", "rgd"):
            row["state"] = "OPENRGD_BUILDER_EVIDENCE_REQUIRED"
            rows.append(row)
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or not re.fullmatch(r"[A-Za-z0-9_.!+-]+", version) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.whl", filename):
            raise SystemExit("Unexpected candidate dependency identity.")
        # Fixed origin, public dependency names, no credentials. No trust
        # policy is derived from the returned publisher or certificate.
        url = "https://pypi.org/integrity/" + "/".join(quote(x, safe="") for x in (name, version, filename)) + "/provenance"
        try:
            with urlopen(url, timeout=15) as response:
                raw = response.read(65537)
            if not 0 < len(raw) <= 65536:
                raise ValueError("proof size")
            doc = json.loads(raw)
            bundles = doc.get("attestation_bundles")
            if not isinstance(bundles, list) or not 1 <= len(bundles) <= 16:
                raise ValueError("proof structure")
            (proof_dir / (filename + ".json")).write_bytes(raw)
            row.update(state="RECEIVED_UNVERIFIED", provenance_sha256=digest(raw),
                       publishers=[b.get("publisher") for b in bundles if isinstance(b, dict)])
        except HTTPError as exc:
            row.update(state="NO_PUBLIC_PROOF" if exc.code == 404 else "FETCH_UNAVAILABLE",
                       http_status=exc.code)
        except (URLError, TimeoutError, ValueError, OSError):
            row["state"] = "FETCH_UNAVAILABLE"
        rows.append(row)
        print("PROFILE_PUBLIC_PROVENANCE", json.dumps(row, ensure_ascii=True, sort_keys=True))
    (report / "dependency-provenance-discovery.json").write_text(json.dumps({
        "scope": "DISCOVERY_ONLY", "publisher_verified": False,
        "rows": rows, "registry_admitted": False, "grants_authority": False,
    }, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
