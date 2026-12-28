Hermes is the user's sole primary agent (ZCode was decommissioned on 2026-09-09 and serves only as a promo-token reverse proxy).
§
Shared memory lives in 3304711297/shared-agent-memory (main = shared truth, hermes = Hermes home backup); both branches are public and sanitized before entry (paths generalized to %USERPROFILE%/%LOCALAPPDATA%, credentials redacted).
§
Scraping preference: user expects scraping to pause for confirmation after 2 consecutive anti-bot hits, without unapproved mirror exhaustion, new browser launches, or login-gated access.
§
Browser asset baseline: Edge/Chrome automation expects 10 extensions in Default\Extensions (checked before and after runs) and graceful shutdown via CloseMainWindow rather than forced termination.
§
UI preference: user favors micro-interactions, a dark geek-IDE aesthetic, and live interactive HTML widgets embedded inline in chat.
§
GUI build workflow: user builds GUI/Tauri apps manually from the repo root (for workbuddy2api: Push-Location "<repo>"; try { npm run build:sidecar; if ($LASTEXITCODE -eq 0) { npm run tauri build -- --no-bundle } } finally { Pop-Location }, because beforeBuildCommand skips the sidecar and causes version/build_sha mismatch) and prefers a "Ready to build" notice once code changes finish rather than agent-run builds or workarounds.
§
Workspace integrity: user keeps active build copies untouched during builds and authors upstream PRs/issues from separate clones or worktrees so original build copies stay aligned with upstream.
§
tweakbyjie upstream tracking: newly benchmarked or adopted upstream tuning items belong in tools/upstream-sources.json and the README.md upstream adoption table in the same turn.
§
Local image generation (Qwen-Image-2.1): user prioritizes quality over speed and locks to the lossless full-precision bf16 trio matching the official template rather than GGUF or int8_convrot quantizations.
§
Session closeout workflow (4 steps on "delete/end session" or green completion): 1. audit learnings into topics/ or skills; 2. remove temporary probes/logs; 3. archive via python tools/upload_session.py in shared-agent-sessions; 4. commit and push shared-agent-memory (main/hermes) with green CI before deletion.
§
CI notifications: completed all-green tasks have their related GitHub notification threads marked Done via DELETE /notifications/threads/{id}.
§
Knowledge base and issue workflow: writes to youshouldknow require explicit user confirmation; upstream-watch and evaluation GitHub issues without code changes are summarized and closed.
§
Hermes update workflow: user updates via a pwsh script that warms 20 critical files (cat-file --batch-check), bulk-fetches when >1500 commits behind, runs hermes update --yes --branch main (without --keep-stash), and rebuilds desktop inside the install tree.