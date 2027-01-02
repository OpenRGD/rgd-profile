# PROFILE-01E — Cognition Integration & Profile Awareness

DRAFT · isolated local candidate acceptance · Profile authoring only.

## Existing owners and immutable pins

- Profile #5 (01D): 23a53c38923ceeecc56d879d7124a8c6a33ee723, CI 53221836838 PASS.
- Cognition #44 C.2 / #45 C.3: consume the exact existing C.3 head
  ff4e8790fa8c5fe076366cd5491b87a78fef1bc5, CI 53220970549 PASS.
- Profile Core 2647c38320b3085a932a0c1eab3d9b1b3aa46e24; Cognition Core
  afe1a831b950a4e6560f0285a0103fc4eaa343b7. Keep both pins. Their canonical.py,
  profile.py and utils.py blobs are identical; no new hash or loader.
- Core #96 candidate: independently admitted selection, disclosure and owner
  generation are required for an active profile. No local activation claim.

## Transfer boundary

Profile produces the same portable, verified .rgd source archive used by
Console. A test-only harness unpacks it through the existing archive reader
and rechecks the actual root without resealing, then starts the installed
Cognition consumer in a separate environment with no Profile package or
running Profile server. Only this supplied source and its expected root
cross the authoring boundary. The browser receipt is CI evidence, not a
new document format, a signed assertion, or an active-instance attestation.
No runtime Profile API, AI provider, database, installer or Core change.

One real template-derived browser export is checked through the existing
Cognition self-knowledge and converse CLI, including root, two soft weights,
source commitments, follow-up, and absence of physical or effect authority.
The reference kernel selects 30 modules, not social_identity or aspirations.
Their contents remain withheld as UNSELECTED, even with local disclosure flags.
No attempt to infer identity or purpose from their presence in the archive.

For the other direction, reuse Cognition's original C.2 fixture producer
and C.2/C.3 installed tests against this actual Profile wheel. The separate
disposable fixture explicitly selects 32 modules before authoring, exercises
public persona disclosure and refusal, aspiration IDs, weights, freshness,
source mutation and conversation. It never changes the reference kernel,
the user's source or a running robot.

## Coverage and owner handoff

| Declaration | Current Cognition candidate |
| --- | --- |
| Public name, declared role, pronoun | Selected source and explicit local disclosure only |
| Orchestra | Two existing bounded default weights (task success, divergent thinking); no runtime mode inferred |
| Aspirations | Selected IDs only; no description, progress, Work admission |
| Communication, remaining seven editable soft weights, aspiration text and learning targets | Not consumed as semantic behavior by this candidate |
| Physical model, calibration, authority, policy | Existing owner boundaries remain; no new physical claims |

The source-root verification is not a semantic-coherence proof. For example,
an edited aspiration description can conflict with its existing satisfaction
metric. Profile may flag that; Cognition must not invent a goal from the text.
The next consumer-owner review may qualify the additional Profile-01B fields
using a versioned disclosure projection and exact field semantics. Do not
expand the closed context slice, inject raw prompts, or add runtime preferences
without that review. The live owner/selection-generation path remains HOLD
until Core/Console and Cognition supply the independent evidence required by
Core #96. Local supplied-profile acceptance does not satisfy live robot
integration, speech, model-based semantic conversation, or distribution.

## Gates

- Keep existing Profile + Console CI, then add the exact browser artifact
  check and reuse the C.2/C.3 local tests. No Qdrant/model install or provider
  invocation is required for these local queries.
- Preserve the installed consumer source pin and existing Core fingerprints.
  No modification to #44/#45 or to Profile #1–5; keep stacked PRs draft.
- Actual Fedora/robot supplied-profile acceptance and owner admission remain
  separate. The user's previously exported RGD is not committed to CI.
- Live Profile AI admission remains separate and unchanged.
