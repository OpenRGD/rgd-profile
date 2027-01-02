# RGD Profile

Independent OpenRGD profile viewer and canonical authoring workspace. Candidate v0.1. Licensed under MIT; see LICENSE.

Open a local ZIP/RGD document or create a reference project using Core. Inspect source files, review a public-name or soft Orchestra preference change, confirm a new revision, verify it through Core, and download an ordinary ZIP-packaged RGD document. The original source remains intact.

## Run locally from source

Use a fresh Python 3.10+ virtual environment. The wheel declares rgd==0.1.1; the package version alone is not sufficient. Install the exact reviewed Core source first (the VCS installation metadata is checked by Profile):

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install "rgd @ git+https://github.com/OpenRGD/openrgd.git@2647c38320b3085a932a0c1eab3d9b1b3aa46e24"
    python -m pip install .
    rgd-profile

Use the displayed loopback URL, or preload an explicitly chosen project with:

    rgd-profile --project /path/to/project.rgd

No network service is required after installation. Stop with Ctrl+C. Session drafts live in memory; download the verified revision before closing. Reimport a saved revision to continue editing. The browser does not choose filesystem paths for the server. Use only a trusted local user and environment; the session token is not multi-user IAM or OS process isolation.

## Contract boundaries

- Core 0.1.1 at the exact reviewed source revision owns init, hash, hash --write and check. Profile does not compute canonical hashes or replace Core validators.
- Profile edits only the existing public name and two soft preferences on the unique default Orchestra profile, preserving all other source bytes except the Core-managed manifest. JSONC source-span edits preserve comments and unknown fields. Missing or ambiguous fields are not editable.
- Invalid, partial or mismatched profiles are inspection-only. Structural verification does not establish semantic conformance, calibration, physical safety, verified identity or permission to operate. The kernel may not select a displayed declaration; the UI reports that fact.
- The portable revision is a local unsigned candidate, not an attested or active profile. Do not treat inherited identity literals or any preserved external proof as valid for the new source root. No re-signing or enrollment. Import into Console remains a separate explicit action.
- Archives preserve file bytes, not ZIP metadata or empty directories. Limits follow current Console: 8 MiB ZIP, 16 MiB extracted, 256 entries, 2 MiB per JSONC. No link, traversal, encrypted entry or ambiguous root. Directory import requires a local regular project directory, not a Git checkout or active runtime directory. The local user is responsible for selecting a shareable source document without secrets; no automatic template de-identification is claimed.
- Future Profile AI, template identity detachment, common UI declaration and deployment are separate. No runtime dependency on Profile for Cognition.
- Distribution identity proposed: org.openrgd.profile, 0.1.0, model_tooling / operator_interface, interpreted_module / on_demand. Namespace delegation, common multifile packaging/provenance, admitted wheel installation and Console opening are pending owner acceptance. No fabricated module.openrgd.json, private installer, plugin loader or production catalog entry.

## Acceptance

    python -m unittest discover -s tests -v

Tests use the actual pinned Core seed and CLI, compare changed bytes, reimport the exported document independently, refuse a changed source root and invalid archive paths, and exercise the real local HTTP flow. The Python 3.12 CI additionally uses the installed entry point in Chromium and sends its exact downloaded RGD archive to the existing pinned Console import test, without changing Console or its importer. CI evidence is required before accepting PROFILE-01A. Semantic Cognition consumption and distribution admission remain separate.


## PROFILE-01A.1 — protected hosted Preview

The same workspace, UI assets and pinned Core CLI are used in both modes. The
Vercel app in web/ is a thin Flask transport; its deployment-only pyproject
is separate from the local module packaging. Vercel Root Directory is web/,
with sources outside the root enabled. The build stages the exact shared
src/rgd_profile package into web/_generated/; that directory is generated and
never committed. No maintained copy of the workspace or UI. It refuses non-preview environments and unknown
hosts. Vercel Authentication must protect generated preview URLs. Do not
attach a custom public domain or use real/private robot documents in this
candidate. Same-origin JSON requests only.

The browser retains original and exported archives in tab memory; each
request builds a new private workspace and re-verifies the original through
Core. A preview commitment binds the original archive bytes, exact changes,
diff and Core pin. It is not a canonical source root, signature or permission.
No shared session, persistent file store, database, hosted activation or
Cognition dependency. Reload clears drafts. Hosted limits are 3 MB archive,
4.2 MB request, 4.4 MB response; local limits are unchanged.

CI reuses the same Chromium acceptance for local and stateless WSGI modes,
then sends the actual hosted-mode download to the pinned Console importer.
Separate checks cover request isolation, changed proposals and production
refusal. Actual Vercel build and protected remote smoke remain distinct.

The Vercel build records the verified VCS Core installation's commit, version and source file digests before packaging. The runtime compares the actual installed Core source with that build receipt; missing or changed bytes refuse operation. This is build-local provenance, not Registry attestation. A protected reference-only GET /api/health exercises the real Core-backed authoring roundtrip without accepting user input or keeping files.


## PROFILE-01A.1B — draft continuity and cockpit shell

The shared local/hosted UI now distinguishes verified source, tab-memory draft,
exact reviewed proposal and verified export. A review does not reload the
original field values. Failed requests retain the draft; an edit invalidates
the reviewed proposal, so an outdated confirmation cannot be submitted.
Successful explicit import, creation or discard restores the appropriate base.
A confirmed export remains a separate candidate, not an activated or
automatically promoted base. Reopen it to continue from that revision.

The shared dark cockpit shell has functional Overview, Identity, Orchestra and
Source files views, source integrity and revision status, declared-persona
glyph, field inspector and ownership legend. Only the existing three allowed
fields are editable. The glyph is illustrative, not physical morphology;
calibration and protected declarations are read-only. No AI, additional
profile fields, browser persistence or new runtime capability in this step.
Both existing Chromium paths now test rejected review/confirmation, preservation
on successful review, stale review invalidation, section navigation, export
roundtrip and mobile overflow. Closing/reloading a hosted tab still loses
the draft by design.


## PROFILE-01B — domain editor expansion

One explicit source-leaf allowlist in domain_fields.py drives editable fields,
types, limits and ownership in both UI and API. Existing canonical source files
and JSONC spans remain authoritative. Identity: public name, declared role,
pronoun. Communication: language and speech pace; tone/style enums and
confirmation frequency are read-only pending qualified vocabulary/policy.
Mission is the existing aspirations document, not a new mission schema:
edit existing aspiration descriptions and learning completion targets;
IDs, metrics, references, recorded progress and self-optimization policy
remain untouched. Editor wording does not certify semantic fit or policy
admission. Orchestra expands only bounded soft preferences in the unique
default profile; reflex, risk, compliance, honesty, suffering minimization,
execution thresholds and profile switching are protected.

Body/calibration and Constraints show bounded source-backed read-only
projections, never invented telemetry or verified physical state. Missing,
invalid or ambiguous source leaves are not synthesized. The Overview has
quick fields and a domain map; dedicated views share one draft/review.
Existing limits (text length, 40–300 WPM, language tag syntax, 0–1 weights)
are authoring guardrails, not new normative OpenRGD schema. Kernel selection
is shown separately; social_identity and aspirations in the pinned reference
are not selected by its kernel. No change to Core, Cognition or robot runtime.


## PROFILE-01C — advisory authoring interview

Profile Assistant uses the current verified source and existing draft to
select up to four deterministic guided questions. Guided mode is not AI and
requires no inference provider. Optional model mode accepts a user story,
asks up to three relevant follow-ups, and returns bounded structured
suggestions. User selects each proposal before it enters the existing draft;
normal review, explicit confirmation and Core reseal are still required.

Provider admission: set server-side PROFILE_AI_MODEL and a budget-limited
AI_GATEWAY_API_KEY only after approving provider cost and data handling.
Model is off by default. Per-interview explicit consent is required.
The fixed HTTPS Vercel AI Gateway Responses endpoint receives only bounded
allowlisted editable field projections, source-declared capability flags,
the story and answers. It receives no raw archives, credential/identity
fields, arbitrary document contents, private resources or measured progress.
The model is instructed to treat all source/user text as untrusted data,
has no tools, and cannot edit files or invoke Core. Output is strictly
checked against the current editor allowlist and data types. The assistant
does not certify full semantic coherence. No provider calls in CI; tests
use injected model responses solely to check refusal/contract behavior.
No photo/manual ingestion in this milestone; future evidence attachments
require explicit selection, provenance and owner-qualified interpretation.


## PROFILE-01C.1 — adaptive interview and live-model admission

The pilot uses openai/gpt-5.4-mini via the existing Responses transport.
Every follow-up carries the exact preceding question and answer; maximum
three, with early completion permitted. The response schema narrows topics
to unasked available domains and forces completion at the limit. Suggestions
must reference the story or an actual non-skipped answer and still pass the
existing field policy. References establish traceability, not semantic proof.
The UI shows the transcript, progress and advisory reasons.

Hosted inference uses the current platform-provided x-vercel-oidc-token in
each request, only in protected Preview. No persistent hosted API key or
build-time OIDC token is used. It remains disabled by default. Local opt-in
can use an explicitly scoped AI_GATEWAY_API_KEY or locally pulled
VERCEL_OIDC_TOKEN. Set PROFILE_AI_ENABLED=1 only after the project owner's
budget and privacy admission; the pilot model is pinned, and unknown model
overrides refuse admission. Set a project-scoped non-renewing AI Gateway
budget (suggested USD 1 for the pilot), not a team-wide limit; OIDC requests
are attributed to this project. A provider budget is a soft ceiling: the
request crossing it can complete.

Requests ask for zero data retention and no prompt training, store=false,
no tools, bounded input/output and no automatic retry. Provider eligibility
and actual compliance must be checked in live Gateway logs. Use synthetic
profiles only during pilot; source values and user text are untrusted data,
not instructions. CI exercises the real adapter's request/response contract
using a synthetic transport response, not real inference. For explicitly
authorized live acceptance use scripts/ai_smoke.py (max 4 requests) in the
reviewed installed environment, with PROFILE_AI_SMOKE=1 and the admitted
credential. A protected remote browser test remains necessary for the
actual request-time OIDC path. Do not add a billable GET health endpoint.


## PROFILE-01D — Template Library & Profile Reuse

The existing local and protected Preview workspaces offer three illustrative
Orchestra presets (research, focused work, social collaboration), plus explicit
comparison against another ordinary .rgd/.zip source. A donor must pass the
existing archive boundary and actual pinned Core validation. Donor and target
must declare the same standard version. Reuse matches existing canonical
communication paths, the unique default Orchestra profile, aspiration ID plus
satisfaction metric, and learning goal key plus target skill reference, never
the editor's array index alone. Missing/ambiguous/incompatible fields are skipped.
The complete identity domain (including name, role and pronoun), physical
model, calibration, policy, measured progress and protected preferences are
not transferred. Matching references do not establish full semantic compatibility.

Both modes generate an advisory comparison against the current draft. All
differences start unselected; a changed draft invalidates the comparison.
Only selected values enter the existing draft and normal review/confirmation/
Core seal/export workflow. The target is not replaced, and no document or
identity is cloned. The actual RGD export can later serve as a donor; there
is no second file format, database, network fetch, persistent library or AI call.
Preview's combined compressed target+donor archive limit is 3 MB; the local
editor supports an 8 MiB donor. No automatic transfer of images or manuals.

Acceptance uses real Core and installed Profile: preset and donor comparison,
reordered aspirations, incompatible learning references, wrong standard and
tampered archives, exact protected-byte preservation, and both Chromium paths.
The exact final template-derived export is reimported with the existing Console
importer. Live model admission is independent and remains disabled until qualified.


## PROFILE-01E — Cognition interoperability

Reuse the existing Cognition C.2/C.3 installed consumer, its original Core
pin and its actual selected-disclosure test producer. The real Profile
browser download is staged without resealing and independently consumed
with Profile absent from the consumer environment. The two existing soft
weights are eligible; persona and aspirations require explicit selection
and disclosure. No new runtime integration, activation or model calls.
See [PROFILE-01E handoff and limits](docs/PROFILE-01E-COGNITION-INTEROP.md).


## PROFILE-01F — producer readiness for common distribution

The wheel now uses an explicit package/resource declaration and pinned build
tools in CI. The same source is rebuilt twice, with the original wheel bytes,
root-only lock and installed status observation retained as candidate evidence.

    rgd-profile status

This bounded command reports installed package version and UI resource
presence only; no editor startup, Core check or authorization. The normal
local authoring invocation remains unchanged. This is not a Manager release,
complete authoring dependency closure or interactive launch contract.
See [distribution handoff](docs/PROFILE-01F-DISTRIBUTION-HANDOFF.md) for the
actual Core/Registry/Manager/Console gates and owner review.
