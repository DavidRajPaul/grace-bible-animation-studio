> **New cartoon project tasks:** read [cartoon-production/README.md](cartoon-production/README.md) and its linked constitution, short-session workflow, asset/world standard and acceptance checklist before any new-series work. This is a draft review, not permission to start production or override legacy rules. Legacy tasks retain the instructions below.

## Mandatory collaboration rules — independent cartoon series
- David is mobile-only and is not a technical reviewer, tester, GitHub operator or Blender operator. Agents own technical review, corrections and merges; David approves creative direction, rule amendments, spending and publication.
- Target at most two open PRs; hard cap three including drafts and stacked PRs. If three exist, or backlog exceeds three, no new PR/implementation task: prioritize reviewing, fixing and merging eligible work or archiving/closing superseded work. Never merge merely to reduce count. Legacy backlog is a migration exception only for finishing existing PR #15 and triaging existing work.
- Before editing or reviewing, every agent reads the latest main, task board and every open PR's purpose, head/base, changed paths, dependencies, review state and relevant diff; review overlap and recent merged changes. Claim a task and nonoverlapping paths; record what was checked. Do not repeat or overwrite another agent's changes.
- Small single-purpose PRs; split by independently testable task, not to evade cap. Aim 1–3 acceptance criteria; no sprawling unrelated refactors or long-lived draft PRs.
- Author self-checks; a different agent reviews substantive changes against exact head SHA, rules, tests, evidence and scope. Record review identity and actual findings; no fabricated independent review. If only one agent is available, mark independent review blocked for substantive work. Low-risk documentation maintenance may use explicitly labelled orchestrator self-review; never substitute that for independent production review.
- ChatGPT coordinates review and merges when checks/evidence, review, current base/head and dependencies are satisfied; another authorized agent may merge under same rules. No blind merges, bypass of required checks, force-pushes or waiting for David to review code. Technical merge is not creative approval or publication.
- Before starting animation production prove mobile-only end-to-end access, including private native projects, playable previews, render controls and rollback. No required desktop step for David.

# Working agreement for AI and human contributors

- Read README, documentation/STATUS.md, documentation/AUDIT.md, documentation/ANIMATION_STANDARD.md, documentation/ASSET_LIBRARY.md and CHANGELOG.md before editing.
- Keep this project isolated from production rendering and publishing workflows. Never commit credentials, personal data, private assets, model weights or generated videos.
- Start with a scoped issue, create a branch from main, keep commits reviewable, and open a PR. Never merge changes solely because a model asserts they work.
- Preserve character identity and script accuracy. Separate world-space staging from camera and speaker state. Only speaking actors receive speech visemes. Natural motion and fixed foot anchors are independent of audio.
- Prefer recorded speech and aligned cues. Never silently substitute robotic fallback voices. Treat visual-only exports as diagnostics, not finished cartoons.
- Run `python -m unittest discover -s tests -v` and compile checks. For render changes, attach before/after frame evidence and an actual playable MP4, with FFprobe/decode output and honest limitations. Test voice changes against real audio where possible.
- Keep README general, update documentation/STATUS.md and CHANGELOG.md with capability changes, and identify untested paths in the PR. Update documentation/AUDIT.md or file an issue when discovering defects.
- Do not claim automatic script-to-cartoon support, native HD, professional rigging, or release quality without evidence. No public publishing without owner approval.

- Follow the animation production standard for every renderer. The other contributor reviews all substantial changes and media. Include a Claude/ChatGPT handoff with PR URL, commit, evidence and precise review questions. The owner approves film quality; GitHub CI is not artistic acceptance.
- New painted characters, garments and faces come from real drawings, referenced by SHA-256 (cut-outs and overlays stay in the private pack). Recolouring one drawing is not a new garment. Mark concept art as pending approval in `library/asset_manifest.json` until David approves it. Clips must name their skeleton and `needs`; never fake a capability a rig does not have (e.g. walking without legs).

- When resuming an interrupted contributor session, recover local changes before synchronizing with main and open PRs; do not force-push or discard work. Read documentation/V06_HANDOFF.md for the v0.6 milestones. Keep actual private art and videos outside Git; maintain checksummed asset indexes and reproducible diagnostic sources.

- Apply documentation/WORLD_SCALE.md and library/world_scale.json for all character and environment artwork. Calibrate metric size and ground/depth, keep identities and body types fixed, allow explicit script overrides, and do not claim runtime scale validation until implemented.

- For any face or rig change, attach before/after facial quality boards and crop sheets (`tools/face_board.py`) at native resolution on light and dark backgrounds, and bump the separation cache version in `studio/raster_rig.py` when layer cutting changes.
