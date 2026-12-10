# Agent workflow and short-session handoffs
## Ownership and communication
ChatGPT owns integration, task board, story review, architecture, QA, coding and coordination; Claude owns rig/motion/physics and remote rendering tests; Gemini owns art/modeling/environment/materials/lighting and optional Flow experiments. David approves art, rule changes, costs and publication. Agents cannot assume direct messaging or shared conversation memory; David can relay one compact self-contained task packet. Jules/Claude Code availability and Blender execution unverified.
One session = one bounded task, suggested 1–3 acceptance criteria, one branch/PR; prefer 20–40 minutes of scoped work as planning target (not deadline), checkpoint before context grows, stop at task boundary or blocker. Never wait for token-limit failure. Parallel tasks only when paths/asset ownership disjoint; integration lead resolves conflicts. Read this folder from pinned commit; verify latest task status before editing. No direct main edits, force pushes, secret/public asset leaks or merging another agent's work without review. Draft PR for incomplete work; evidence required. Do not auto-merge/publish.
## Task packet / handoff template
- Task ID, owner, source commit, branch/PR, approved rule version, scope and explicit non-goals.
- Inputs with asset IDs, exact versions/hashes and access path (private pointers only in access-controlled tracker).
- Acceptance tests; commands/environment/version; changes and commits; artifact locations/checksums, preview timestamps, metrics (render time, CPU/GPU, credit spend).
- Pass/fail/blocked for each gate; defects, assumptions, conflicts, dependencies, next task and stop condition.
- Update a compact CURRENT_STATUS and task board in shared docs before ending; include exact next-session instruction. Keep large logs/artifacts outside conversation. New session reads AGENTS instructions, constitution, task packet and status, confirms scope; cold-start recovery test with another agent.
## Initial task board
INFRA-001A ChatGPT: verify actual remote Blender executable or bpy, headless render, save/reopen blend, 5-second MP4, metrics and artifact retrieval. OPEN.
INFRA-001B Claude: same test using Claude Code remote; OPEN.
INFRA-001C Gemini: same via Gemini/Jules if available, test Git transfer; OPEN.
INFRA-001D ChatGPT: independent GitHub Actions or other approved remote benchmark, pin Blender version and dependencies, private artifact strategy, cost/time; OPEN. No paid spend.
INFRA-002 ChatGPT: mobile workflow dispatch and playable artifact retrieval, permission checks, revision labels and cold-start recovery. BLOCKED on viable host.
STYLE-001 Gemini + Claude: three native style comparisons under same geometry/camera/lighting; David selects. BLOCKED.
ASSET-001 Claude/Gemini: fixed two rigs, modular park and props; BLOCKED on style + infra.
PILOT-001 all: 45-second audiovisual acceptance; BLOCKED.
PILOT-002 all: rearranged bench/path, alternate light and repeat render; BLOCKED.
STORY-001 ChatGPT: select rights-cleared classic, plot review and script; may research after review, no production until pilot passes.
## Session bootstrap
Read cartoon-production/README.md, PROJECT_CONSTITUTION.md, AGENT_WORKFLOW.md, ASSET_WORLD_STANDARD.md, ACCEPTANCE_CHECKLIST.md at assigned commit. Report rule conflicts before changes. Use concise task packet; end with a commit or documented blocker, not a promise. Never declare untested capabilities passed.
