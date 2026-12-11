# INFRA-001D — infrastructure reassessment and private artifact strategy

Status: **CLOSEOUT IN THIS PR** (2026-12-11). Source main: `96c698bbf7adf653cf014820e3a645eb24506a82`. Scope is infrastructure only; no production, animation, character, environment or style work.

## Benchmark decision

Do not run another Blender benchmark in INFRA-001D. The accepted smoke remains Blender **4.3.2**, archive SHA-256 `4da1c956673c0485e63054e563ee69198cc8f80d8157dd7592dffc8a6a5592e6`, saved/reopened native `.blend`, and 120 frames at 320×180/24 fps encoded as a 5-second H.264 MP4. INFRA-001A proved this on public GitHub Actions; INFRA-001B recorded Claude Code execution and a separate same-version reproduction; INFRA-001C recorded Gemini execution and independent file-level verification of its shared output. Repeating the same smoke would establish no new execution, reproducibility, media-integrity or runtime acceptance criterion. It would not test private storage, owner-only permissions, phone playback, agent access, retention, or recovery. Preserve all existing pinned-version and acceptance rules.

## Selected private storage design

Use the connected Google Drive account as an access-controlled media store, with the public GitHub repository holding only code, reproducible scripts, non-sensitive provenance/checksum metadata and workflow documentation. Do not store production `.blend` files, private asset packs, playable production previews, credentials, access URLs or Drive IDs in public Git. Never use anyone-with-link sharing for production assets.

For each immutable task/source revision, store:

1. The native editable `.blend` and its required dependencies, in a private primary folder.
2. A playable H.264 MP4 in the same private revision folder for phone review.
3. A private JSON manifest and SHA-256 checksum file recording task ID, repository commit, Blender version and archive digest, dependencies, render engine/settings, FFprobe metadata, file sizes/hashes, creation time and reviewer/status.
4. A matching private recovery copy in a separate folder. Use revision-pinned names and never overwrite an accepted artifact; rollback means selecting the prior manifest and restoring the matching prior files after checksum verification.

Keep permission metadata restricted to the owner unless an explicitly assigned reviewer has a verified authenticated route. The owner's mobile path is through the Drive app, but phone playback must be tested before G0 can close. A reviewing ChatGPT session with the same connected Drive identity may access files through the Drive connector without David downloading/re-uploading them; Claude/Gemini access is not assumed and remains unverified.

Drive binary revision history can be inspected, but the test revisions reported `keepForever=false`. Therefore version history is not an indefinite-retention guarantee. Retain immutable revision-named primary and recovery copies and run a cold-start recovery check before production. The duplicate protects against in-place corruption/overwrite but is still within one account; independent-account disaster recovery is unproven. No retention period is claimed.

## What was validated at zero additional cost

Only the synthetic INFRA-001A diagnostic was used: source head `bb8554d6676422553a76d87dc51e8765e43278e9`. The source ZIP was downloaded from Actions, its files extracted locally, and the native `.blend`, H.264 MP4 and manifest uploaded to a new private Drive folder. Google Drive readback showed owner-only permission (`shared=false`) for each primary file, returned SHA-256 values matching source, and exposed revision records. A distinct private recovery folder received separate copies; metadata readback confirmed matching SHA-256 values and owner-only permissions. Artifact sizes: blend 448,368 bytes; MP4 35,939 bytes; manifest 957 bytes. The manifest includes the source commit, Blender pin and archive digest above. The previously shared INFRA-001C ZIP is explicitly anyone-with-link and was excluded from the private strategy.

No private production asset was transferred or exposed. No paid storage or compute was purchased and no Tripo credits were spent. Small test files consume existing Drive quota. This test does not close actual mobile playback, durable retention, cross-provider agent access or independent-account recovery.

## Handoff and open gates

Independent review round 1: a separate Codex agent `/root/infra_001d_independent_review` reviewed PR #21 at head `3c59a4b64f6d7041f0cb05751f662127c5cc1f4b` and returned **PASS WITH LIMITATIONS**. It reviewed the full diff and exact-head CI, confirmed no private Drive URLs/IDs or assets were added, then used a fresh Drive session to fetch both `.blend` and MP4 from primary and recovery folders. All four downloaded byte streams matched their expected SHA-256 values; both folders reported owner-only permissions. It did not play the MP4. The updated final PR head must receive a final exact-head review before merge.

After this closeout, INFRA-002 is owned by ChatGPT: test mobile trigger, phone playback, exact revision labels and session-expiry/cold-start recovery. Overall G0 remains open. Do not start INFRA-002 in this session and do not start production.