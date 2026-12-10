# Agent workflow and short-session handoffs
## Ownership and communication
ChatGPT owns integration, task board, story review, architecture, QA, coding and coordination; Claude owns rig/motion/physics and remote rendering tests; Gemini owns art/modeling/environment/materials/lighting and optional Flow experiments. David approves art, rule changes, costs and publication. Agents cannot assume direct messaging or shared conversation memory; David can relay one compact self-contained task packet. Jules/Claude Code availability and Blender execution unverified.
One session = one bounded task, suggested 1–3 acceptance criteria, one branch/PR; prefer 20–40 minutes of scoped work as planning target (not deadline), checkpoint before context grows, stop at task boundary or blocker. Never wait for token-limit failure. Parallel tasks only when paths/asset ownership disjoint; integration lead resolves conflicts. Read this folder from pinned commit; verify latest task status before editing. No direct main edits, force pushes, secret/public asset leaks or merging another agent's work without review. Draft PR for incomplete work; evidence required. Merge eligible technical PRs without David's routine review under the policy below; never auto-publish.
## Task packet / handoff template
- Task ID, owner, source commit, branch/PR, approved rule version, scope and explicit non-goals.
- Inputs with asset IDs, exact versions/hashes and access path (private pointers only in access-controlled tracker).
- Acceptance tests; commands/environment/version; changes and commits; artifact locations/checksums, preview timestamps, metrics (render time, CPU/GPU, credit spend).
- Pass/fail/blocked for each gate; defects, assumptions, conflicts, dependencies, next task and stop condition.
- Update a compact CURRENT_STATUS and task board in shared docs before ending; include exact next-session instruction. Keep large logs/artifacts outside conversation. New session reads AGENTS instructions, constitution, task packet and status, confirms scope; cold-start recovery test with another agent.
## Initial task board
GOV-001 ChatGPT + independent agent: triage #8–14, verify recoverable exact heads and private evidence, resolve obsolete vs portable work, finish #15 review; reduce open PRs to <=3 before new PRs. COMPLETE. #8–14 retired with recoverable refs, #15 merged. Follow-on session work is INFRA-001A. See [closeout](CURRENT_STATUS.md).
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

## Technical review and merge policy (owner mobile-only)
- Target 1–2 open PRs, hard maximum 3 including drafts, stacked and experimental work. At 3, no additional PR/new implementation scope until capacity exists; first priority is review/fix/merge eligible PRs or preserve/retire obsolete ones. The #8–15 migration exception expired at GOV-001 closeout. Follow the normal PR cap. No blanket merge.
- At session start every agent reads all open PR metadata, changed paths, dependencies, relevant diff/reviews, latest main and recently merged relevant work. Log scanned PR numbers and head SHAs. Identify overlap and claim one task/paths before editing. Recheck before pushing/merging. For review tasks inspect complete relevant diff, test logs and actual artifact, not just summary.
- One independently testable change per PR, preferably 1–3 acceptance criteria; avoid stacked dependencies; split large work sequentially without exceeding cap. No indefinite draft; record explicit blocker or retire/archive at checkpoint. Prioritize completing current PRs over opening more.
- Author supplies tests and evidence; independent agent (ChatGPT/Claude/Gemini, not same agent's self-approval) checks scope, rules, regression, asset/privacy/license, exact head revision, CI and audiovisual evidence where applicable. Log real review findings and reviewer, don't invent cross-agent review. If no independent agent accessible, substantive change remains blocked; orchestrator may self-review low-risk docs with explicit label and tests/link checks as applicable.
- ChatGPT is merge coordinator; Claude/Gemini may merge when assigned and authorized after documented independent review, relevant checks green, required branch protection satisfied, no unresolved blockers/conflicts, latest base and reviewed head unchanged. Recheck on changed head. Merge technical work without David; do not merge solely to clear quota. Verify merge and update task board/handoff. Creative acceptance, canon/rule amendment, spending and publication remain David's decisions.
- Agents cannot directly assume access to other subscriptions; use shared GitHub handoffs and compact relay if necessary, never require David to review code. Test actual agent access and review/merge mechanics in INFRA-002. Avoid implying autonomous cross-agent communication exists before verified.
- Mobile-only workflow: agents own Blender, Git, CI, storage and technical recovery; David can view/compare playable MP4s and stills, trigger simple remote render, approve art through phone. Native .blend ownership/access preserved without requiring David to open it. No requirement to download/re-upload large asset packs manually. If artifact or preview flow needs desktop, mark blocked and fix before production.

## Agent-to-agent handoffs and owner next steps (R16–R17)
For a task explicitly requiring a handoff to another agent, the outgoing agent owns delivery. Send the complete packet to the named next agent using an available shared task channel, GitHub issue or PR, or connected integration. Include task ID, source revision, branch/PR, scope, acceptance evidence, blockers, stop boundary and one next action. Verify the recipient can open the packet and record where it was delivered. Do not assume Claude, Gemini, ChatGPT or Jules share chat history, subscriptions, or direct messaging.

If no direct delivery route is available, tell David why the relay is necessary. Give him one complete mobile-friendly prompt and specify agent, direct app/site, mode, project/repository/branch, new session or resume, setup/permissions, attachments and expected result. Never ask him to assemble scattered context or perform technical review, Git, or Blender work.

For ordinary task completion without an assigned agent handoff, give David a concise recommended next action in plain language. Do not give a copy-paste prompt or ask him to relay content.

### Tool and agent routing reference
- ChatGPT planning/creative: regular Chat within one project named Independent Cartoon Studio (working title). Execution/orchestration: fresh Work thread using the same project context if offered; otherwise standalone Work with complete repository-linked task context. Codex cloud may be specifically assigned for repo coding after feasibility checks.
- Claude technical coding/rendering: Claude Code cloud at https://claude.ai/code (or Code tab in mobile app), select DavidRajPaul/grace-bible-animation-studio and assigned base branch, create a new task/session. Connect GitHub once if required. Ordinary Claude chat or Project is for discussion unless execution and repository access are verified.
- Gemini creative/reference work: https://gemini.google.com/ fresh conversation or designated Gem if useful. Google Jules at https://jules.google.com/ for GitHub coding/cloud execution if accessible. Flow at https://flow.google.com/ only for explicitly authorized video experiments. Gemini/Jules Blender feasibility and account access remain unverified.
- GitHub versioned documents are source of truth across providers. A handoff can be delivered through a shared GitHub task thread when direct agent messaging is unavailable. One project can contain many short sessions.

## Next task owner in every closeout (R18)
At task completion, tell David the next task ID and owner, or explicitly say no further task is queued. State the next action and any prerequisite or blocker. The owner can be ChatGPT, Claude, Gemini, or David. If David owns a decision, ask only for that decision. If an agent owns the next task, send it directly under R17. Do not give David a relay prompt for an ordinary next step.
