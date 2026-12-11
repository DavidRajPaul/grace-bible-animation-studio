# Pre-production gates
No animation implementation until infrastructure and proposed governance reviewed. Check only on actual evidence with revision, reviewer and artifact. **2026-12-11: the final INFRA-002B/R15B decision below supersedes older open infrastructure checkpoints; G0 is satisfied for the initial MVP style diagnostic only, subject to amendment merge. Later artistic, asset, rights and production gates remain open.**
## G0 feasibility and governance
- [x] David approves initial-MVP governance and documented recovery limitations (R15A/R15B); agents own technical review/merge. Creative style remains unlocked and requires David's G1 selection.
- [x] At least one remote Blender environment actually creates/saves/reopens blend, renders 5-second MP4; logs, version, resource and cost metrics. Evidence: exact PR head, independent artifact verification and run links in CURRENT_STATUS.md.
- [x] Compare viable agents and independent render. GitHub Actions, Claude Code, the independent same-version reproduction, and Gemini's no-cost remote run are recorded in CURRENT_STATUS.md. Gemini's shared ZIP was independently hash/metadata/decode verified; Claude's exact ephemeral files remain unavailable. Initial-MVP private cross-provider recovery and independent reviewer access are recorded in the R15B closeout below; separate-account loss resilience remains unverified.
- [x] Authorized GitHub interface triggers the allowed render and the owner watches the revision-labelled private artifact on a real phone. Owner-approved R15A permits dispatch-origin equivalence when no agent-controlled mobile surface exists; run #6 and iPhone playback evidence satisfy this trigger/playback portion.
- [x] Initial-MVP infrastructure: private storage/recovery verified under R15B; license/provenance and public/private policies documented (R07/R09/R10 and ASSET_WORLD_STANDARD), clean diagnostic checkout and pinned Blender dependencies evidenced in INFRA-001; no credit spend. Actual future asset rights/dependency completeness must be verified per asset before use.
- [x] Legacy archive recoverability checked and open PR disposition reviewed; target <=2, hard cap 3 including drafts, no blind merges or destructive cleanup. GOV-001 retirement evidence and separate disposition review are recorded in [GOV-001.md](GOV-001.md). Private evidence recovery is partial.
- [x] Bounded task, handoff and fresh-session recovery demonstrated; independent Claude review/merge evidence in GOV-001, PR #18 reviewer evidence and INFRA-002B Claude-to-ChatGPT readback in issue #26; no David technical review. Relay of agent-start prompt remains necessary where direct invocation is unavailable.
## G1 artistic and asset gates
- [ ] Native Blender style comparison and approved canonical character/lighting/environment references; style locked only by David.
- [ ] Two fixed appealing characters, front/side/three-quarter/back, proportions/colors stable, no deformation/skin/limb errors; expressions and natural locomotion test.
- [ ] Park visually cohesive, metric scale; paths, slope, pond exclusion, bridge, bench/table/cup/ball anchors and physics.
- [ ] Tripo optional: no spend until specifically approved; import, neutral and canonical renders, geometry/material/rig and reopen test if used.
- [ ] Modular interior/exterior standard applies to every building (homes, shops, cafes, public buildings etc.); representative entry/exit, prop contact and lighting continuity validated before first use of interactive architecture (not a blocker for park-only pilot).
## G2 45-second audiovisual acceptance (approved sequence)
00–05 establishing pond/bridge/bench with ripples, leaves and birds; 05–12 character walks curved path, crosses bridge, approaches friend; 12–18 turns/greeting/dialogue; 18–25 cup pickup/handoff; 25–32 both sit on bench, converse/laugh; 32–39 ball rolls down slope into pond, splash/reaction; 39–45 closing laugh and camera move.
- [ ] Attractive characters, natural front/side/diagonal walking, foot planting/weight transfer, smooth turns, stable proportions, expressive gaze/reactions, lip sync, sit/stand.
- [ ] Correct terrain/bridge contact, no walking on water, correct scale, seating/table use, no visible clipping, accurate cup pickup/handover, gravity/rolling, splash/ripples, vegetation movement.
- [ ] Camera continuity, readable framing and stable appearance from all angles, cinematic motion, coherent visual style.
- [ ] Natural illumination, facial readability, contact shadows, continuity across cuts, no washed-out/dull colors, no flicker/noise; same park six lighting/weather presets (stills + selected motion); weather/wind/water coherent, indoor/outdoor test when applicable.
- [ ] Emotional voices and acting, natural listener reactions, synced Foley, ambience, original/cleared music, balanced mix and silence where appropriate.
- [ ] Actual native Blender MP4 reviewed by David, no Gemini dependency, actual editables and preview artifacts available, no concealed placeholders.
- [ ] Rearrange bench and route, change light morning to evening, repeat render and validate interactions; reproducible pinned build, measured effort/cost and no extra subscription.
## G3 first episode readiness
- [ ] Rights-cleared public-domain source in distribution markets; script plot/logic/emotion review (proposed >=85/100), character continuity, no forced moral.
- [ ] Storyboard, animatic, audio, shot continuity and final 60–90-second pilot; audience review and revised cost estimates. Publish only after David approves.
- [ ] Three episodes with consistent art, then consider expanding cast, environments, production automation, screening room and audience metrics.
Stop after two failed iterations per gate and reassess. Never weaken acceptance criteria to claim success. Overall production gates remain OPEN/BLOCKED; this is a review document, not production evidence.

## Mobile-only owner gate (G0)
- [x] Initial-MVP mobile infrastructure: David played the private diagnostic MP4 on iPhone; revision-labelled storage supports version identification and R15A authorized dispatch passed; no mandatory desktop/code review/large manual transfer. 
- [ ] Actual visual version comparison on David's phone is a STYLE-001 deliverable, not yet observed; keep this owner-facing acceptance open until the comparison is played.
- [x] Initial-MVP diagnostic native recovery and exact-byte verification by separate agent via private second provider, prior exact-head technical review/merge and relay fallback documented. 
- [ ] Actual production asset dependency recovery still requires per-asset evidence before production use.


### INFRA-001D evidence (2026-12-11)

- [x] A–C benchmark evidence reviewed; an identical Blender 4.3.2 smoke rerun was retired as duplicative. The pinned version, archive digest and acceptance criteria remain unchanged.
- [x] Generic `.blend`, H.264 MP4 and checksum/revision manifest uploaded to owner-only Drive storage; SHA-256 readback matched. A separate owner-only recovery copy was created and its hashes matched. No production art or public link was used.
- [x] Independent second-session retrieval/recovery verified: a fresh ChatGPT reviewer session fetched the primary and recovery `.blend` and MP4 through Drive download references and matched all four SHA-256 values, without David downloading or re-uploading them.
- [ ] Durable retention after account/provider loss and separate-account/provider reviewer access. Authorized dispatch, phone playback and same-account agent-session recovery are verified under owner-approved R15A.


### INFRA-002 evidence checkpoint (2026-12-11) — partial; G0 remains open

- [x] Desktop-browser `workflow_dispatch` to public GitHub Actions run #6 / 48720463944 at source `e29fc25b560c648965e07cae7fa480094d462cb1` succeeded; pinned Blender 4.3.2 smoke workflow and criteria were not changed.
- [x] Private primary/recovery storage, owner-only permissions, full source/run/revision manifest, checksums and byte-identical fresh-session same-account recovery verified for the generic diagnostic files.
- [x] Authorized GitHub dispatch plus real-phone playback accepted under owner-approved R15A. Run #6 was dispatched from desktop web at source `e29fc25b560c648965e07cae7fa480094d462cb1`; David played the matching private MP4 on his iPhone. No claim is made that the phone dispatched the run.
- [x] Play the private MP4 on an actual phone. David confirmed playback on his iPhone with two owner-observed screenshots; container metadata alone was not treated as sufficient.
- [ ] Verify durable retention and recovery after provider/account failure; the GitHub artifact expires 2026-12-25 and Drive retention is unverified.
- [ ] Verify access through a separate reviewer account/provider. Same-account fresh-session retrieval is the only independent recovery path tested.

INFRA-002 remains OPEN on durable recovery and separate reviewer-access checks. The trigger/playback portion is complete under R15A. Do not start production until the remaining G0 checks pass.


### INFRA-002 mobile playback update (2026-12-11)

- [x] Playable private MP4 opened and played on David's iPhone, confirmed by David with two attached screenshots (owner-observed evidence; no screenshots or private URLs committed publicly).
- [x] Dispatch-origin requirement amended by David under R15A: verified desktop-web dispatch plus verified real-iPhone playback satisfies this gate when no agent mobile-control surface exists.
- [ ] Verify durable retention/recovery after provider or account failure.
- [ ] Verify access from a separate reviewer account/provider.

INFRA-002 remains OPEN on durable storage/recovery and separate reviewer-access gates. The GitHub trigger/phone-playback gate is complete under R15A. No production work is authorized yet.


### INFRA-002 fresh-session recovery recheck (2026-12-11)

- [x] From public main `9860f2516625b9dfad0a8cfd4dd5b8ceba5f3904`, a later ChatGPT session independently rediscovered the private primary and recovery folders by the revision label `INFRA-002 run 6 e29fc25`.
- [x] Both folders contained the revision-labelled `.blend`, playable MP4, `manifest.json` and `SHA256SUMS`; every item reported `shared=false` with owner-only permission.
- [x] Drive-reported SHA-256 values matched across primary/recovery copies and the stored checksum list: `.blend` `1aebf5e32b50dfc633d4310a4be85de705fcfc9a238b8f6296ae8a4c2fa9be93`; MP4 `5e7b256314639f4d474107a3ec1279ca446dc27a9b5cea22ed03454a04bbddba`; manifest `23df0f15a5daf7e39888561e6e8c036db5db2a587a00e4542c94c02e5e4554bb`; checksum file `9fccaceebd939ae482228df5832b7d166f462765dd5f4782e7c07c2c1396ff1e`.
- [x] Same-account recovery after an agent/chat session boundary required no David download, re-upload or technical action.
- [ ] Recovery after Google authentication/account/provider loss remains unverified; this recheck does not prove independent-account access or indefinite retention.

No device-specific check remains open: real-iPhone playback passed, and dispatch-origin equivalence was owner-approved under R15A. G0 and production remain closed on durable recovery and separate reviewer access.


### Owner-approved mobile dispatch amendment (2026-12-11)

- [x] David explicitly approved replacing the GitHub Mobile dispatch-origin requirement with the R15A evidence combination: authorized GitHub dispatch, exact revision/run/checksums, owner-only artifact storage, and actual private MP4 playback on his iPhone.
- [x] Run #6 / `48720463944` and the owner-observed iPhone playback evidence satisfy the amended trigger/playback gate. This does not claim that the phone initiated the run.
- [ ] `INFRA-002B` must still verify durable cross-provider recovery and access by an independently assigned reviewer without David transferring large files.

Next owner: ChatGPT. G0 and production remain closed until `INFRA-002B` passes.


## INFRA-002B / R15B final initial-MVP disposition (2026-12-11)
- [x] Claude established private second-provider backup and retrieved exact original four files; ChatGPT independently retrieved all four from that provider alone, checked SHA-256 against the expected hashes and all three entries in SHA256SUMS, and parsed the manifest. See [issue #26](https://github.com/DavidRajPaul/grace-bible-animation-studio/issues/26).
- [x] David explicitly accepted dual-provider owner-controlled recovery with retention/account-loss limitations for the initial MVP, recorded as R15B. This is a scoped equivalence, not a successful account-loss or protected-retention test.
- [ ] Before full-scale production: reassess and strengthen account-loss/branch-deletion/retention protection. Separate-account access remains unverified; do not represent it as passed.
- [ ] STYLE-001: actual private matched native Blender comparisons, reviewer evidence and owner artistic selection. No style has been chosen, no production asset or episode authorized.

G0 initial-MVP feasibility passes under R15A/R15B once this amendment is merged; G1 style diagnostic is the only next authorized task. Full-scale production/publication remain closed. Earlier unchecked historical recovery items above are preserved as historical evidence, superseded for the initial-MVP decision only.


## STYLE-001 / STYLE-001B decision checkpoint (2026-12-11)
- [x] Native matched style comparison and refined C technical review, exact-byte private backup readback and explicit owner selection (see issue #28 and CURRENT_STATUS.md).
- [x] Artistic direction selected: refined C cel-shaded 3D; no new rule amendment. This does not approve canonical asset references.
- [x] Actual revision-labelled STYLE-001B before/after comparison played on David's iPhone, explicitly owner-confirmed 2026-12-11 ([issue #28](https://github.com/DavidRajPaul/grace-bible-animation-studio/issues/28#issuecomment-7627516064)); not a claim that all original individual clips were played.
- [ ] Canonical character, environment and lighting references approved; fixed rigs and modular park validated. G1 remains open; ASSET-001A preparation complete (#29); reference art ASSET-001B ready (#31), no production asset acceptance.
