# PROFILE-01F — Console & Module Manager Integration

DRAFT · producer readiness · owner review · no production admission.

## Existing candidate chain (02 January 2027)

| Owner | Exact reviewed candidate |
| --- | --- |
| Profile #6 | 2dc414730670b2f51aa3edd5af91ce19fcd4da4b; CI 53264326650 PASS |
| Core #100 | a1066436aec8e2efc3dc328261d2fb3052c77329; D.4D external on-demand CLI |
| Registry #18 | a8cca7b85eed8acd8d6aae03ed905036b11e0439; D.4E separate approval and signed pair |
| Manager #21 | 7c2fc97b4a2775cf36ce710da82c49f15b5be5c0; D.4I local declarative command admission |
| Console main | 4c8b8b1e2332bb15afce02882ed95a29f7bd30c9; existing authenticated Manager workspace |

The producer proposal remains org.openrgd.profile, 0.1.0, model_tooling /
operator_interface, interpreted_module / on_demand. These are proposed
classifications and identity, not an allocated namespace or release key.
Python package rgd-profile==0.1.0 and single console_scripts entry
rgd-profile = rgd_profile.cli:main. No rgd.commands facade or private installer.

## Producer readiness — first usable delta

The existing wheel builds from explicit src package and static assets with
pinned setuptools 80.9.0 and wheel 0.45.1, SOURCE_DATE_EPOCH=946684800. CI
rebuilds the same exact Git revision twice in one environment and compares
the bytes. It retains actual tool/wheel bytes, source commit/tree, member
inventory and a hash-pinned root-only lock. This is not independent builder
provenance, D.4C materials, a complete editor closure or release approval.

New bounded command rgd-profile status: installed package version, entry
point, presence of the packaged static UI, Core/operational state NOT_ASSESSED,
editor_started=false, grants_authority=false. It requires no Core, opens no
socket, does not launch a subprocess or UI, and performs no document writes.
The existing entry point's interactive invocation is unchanged. The CI
installs the exact root wheel offline in a fresh venv without Core or Flask,
checks actual stdout/exit, and retains the exact status digest. This is
producer observation only, not a Manager-run result or an install receipt.
The existing full authoring, Console and Cognition acceptance still runs.

## Genuine blockers — shared owners, not Profile-specific shortcuts

1. **Core packaging**: [D.4C source recipe](https://github.com/OpenRGD/openrgd/blob/a1066436aec8e2efc3dc328261d2fb3052c77329/contracts/build-provenance/v0.3.0/distribution_source.py)
   restricts the project table/layout and payload to specific Python files and
   schemas/*.json plus LICENSE. Profile contains actual HTML/CSS/JS resources;
   its package layout is explicit but not that recipe. Do not hide assets in
   Python strings to bypass inspection. The owner should extend the common
   recipe to explicitly bounded package resources, exact Git membership,
   RECORD comparison and deterministic metadata. Confirm the repository's
   license with its owner; no license is invented here.
2. **Core dependency**: current local authoring requires the reviewed VCS
   installation of rgd 0.1.1 at 2647c38320b3085a932a0c1eab3d9b1b3aa46e24.
   Profile's root wheel does not declare or include that verified closure.
   Normal offline wheel installation may not carry PEP 610 VCS metadata.
   Do not forge metadata, accept a same-version package from an arbitrary
   publisher, or reuse the Vercel receipt as Manager authorization. Qualify
   exact Core wheel/provenance and dependencies via existing distribution
   policy and a common owner-verified installed-dependency receipt; then
   adapt the local verifier only after that contract is approved.
3. **Registry**: obtain namespace delegation, exact producer designation,
   builder evidence and independent approvals with existing D.4C–E flow;
   no release reservation, manifest, TUF targets or public index mutation
   in this delta. The root status evidence alone cannot establish publication.
4. **Manager interactive session**: D.4H/I permits one bounded read-only
   deterministic command, no network/subprocess/write, no free paths,
   interactive input or durable process. It cannot run Profile's actual
   authoring editor. Need a common, separately approved on-demand interactive
   application profile: finite owner-controlled session, explicit workspace
   copy and export capability, isolated loopback or protected per-session
   origin, verified interpreter/entry point, constrained Core subprocess,
   private writable temp area, resource/time bounds, no hardware or active
   robot tree mounts, no arbitrary egress, close/revoke/recovery. Separate
   install approval from session launch. Do not widen D.4I status sandbox.
5. **Console**: present only authenticated installed availability and an
   independently admitted session action; no static hardcoded Profile card,
   arbitrary executable/URL/iframe, custom direct launch, browser token in
   logs or fallback bypass. Reuse existing model-import API for explicit
   .rgd handback; export does not replace active instance or source.

## Ordered acceptance

- F.1 producer evidence, installed root status and exact full authoring
  regressions (this PR).
- F.2 Core/Registry common resource/closure/delegation review; genuine
  independently verified producer build and signed release. Manager
  authorizes installation using existing InstallationEngine/JobJournal.
- F.3 generic interactive session admission and lifecycle; independently
  tested against actual installed wheel and pinned Core. Same UI as local,
  no new frontend, launcher or store. Another producer should be admissible
  under the same general contract.
- F.4 Console operator flow: choose source copy, open admitted Profile,
  change and verify, download or explicit Console reimport, close and
  recover. Live Fedora acceptance and existing owner selection remain
  separate; no automatic robot activation.

Live AI admission remains separate and off. No actual user archive or robot
credentials in CI. Keep previous PRs draft. No merge, signing, release,
Manager installation, operational process or Console deployment is authorized
by this report.
