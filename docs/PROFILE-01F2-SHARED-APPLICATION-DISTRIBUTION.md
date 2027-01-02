# PROFILE-01F.2 — Shared application distribution and producer review

DRAFT · isolated producer/closure evidence · no release admission.

## Frozen source and common review

Retain the PROFILE-01F.1 wheel from #7 source a0d7e16ef6dacde783cbe9d0f749f7b8d15c66a6,
SHA-256 0220ca290e2b0a5001c93fddfef479bd2a1b4d507e83c8583e35b38bd7c28e0e.
This delta changes only CI, evidence tools and documentation outside the
packaged README. CI refuses changed root bytes.

[Core #103](https://github.com/OpenRGD/openrgd/pull/103) introduces a distinct,
explicit offline resource review through the existing Git and RECORD verifier
at 567eef5ef020f9d1d57f606d3207a85fde8a3539. It rebuilds the exact Profile
wheel and compares actual UI assets; the existing D.4C CLI publication recipe
remains unchanged. The new review is not an admitted build materials format.

## Exact offline authoring closure

Reuse the existing reviewed Core pin (2647c38320b3085a932a0c1eab3d9b1b3aa46e24)
and the existing Cognition #45 constraints (ff4e8790fa8c5fe076366cd5491b87a78fef1bc5).
Build Core with the same pinned build tools; resolve only the two explicit roots
and the already reviewed constraints, collect actual wheels and reuse the
common Core candidate_application_lock emitter at 567eef5ef020f9d1d57f606d3207a85fde8a3539.
The actual Pygments 2.20.0 pure wheel exceeds D.4A's 1 MiB ceiling.
The shared candidate inventory records this explicitly under separate bounded
review limits, preserving the existing admission verifier and pin syntax.
Install offline with --require-hashes, compare installed versions and pip check.
The current Profile wheel intentionally retains its original metadata. Core is
a separate explicitly selected root here, not a secretly inferred dependency.
This is **not** a D.4A single-root admitted closure.

Use the existing CoreAdapter build-receipt verifier for a test-only roundtrip
from the actual pinned VCS install to the actual installed offline wheel.
Compare every source file in the installed Core package, refuse a changed
inventory, execute real Core init/hash/check, edit two permitted fields,
reseal, export and reimport. Preserve original bytes. The ordinary CLI still
refuses the offline wheel without its required trusted VCS metadata. Do not
ship the CI receipt as a Manager grant or forge direct_url.json. The production
local/hosted trust paths and existing browser/Console/Cognition checks are
unchanged.

## Remaining independent decisions

- Resource recipe: review Core #103; version and adopt shared producer
  provenance/binding support only after owner review.
- Complete editor closure: approve a common offline Core provenance,
  dependency declaration and installed-dependency receipt. The two-root
  candidate lock and successful install are not publisher/build attestations.
- Profile license is absent; obtain explicit license choice. Proposed module
  identity org.openrgd.profile@0.1.0 needs independent delegation and exact
  producer designation. Do not infer either from the package or repo visibility.
- Registry #18's authenticated publication and Manager #19–21 installation/
  command paths remain independent. Do not submit a fake approval or relax
  deterministic CLI execution to host the browser. F.3 interactive lifecycle
  and F.4 Console acceptance remain separate.

Live AI off; no user documents, new runtime path, merge, signature or release.
