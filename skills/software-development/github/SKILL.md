---
name: github
description: "GitHub via gh CLI: PRs, issues, reviews, repos, auth."
version: 2.0.0
author: Ben Barclay (benbarclay), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [github, gh, git, pull-requests, issues, code-review, repos, auth, ci]
    category: software-development
    related_skills: [codebase-inspection, requesting-code-review]
---

# GitHub

Work GitHub end to end with the `gh` CLI (REST fallback where noted): auth,
issues, the PR lifecycle, issue-to-PR delivery, code review, and repo
management. This skill consolidates six former skills; each workflow lives
complete in its reference file — ALWAYS read the matching reference before
starting that workflow, the body below only routes.

## Routing

| Task | Read first |
|---|---|
| Auth broken / new machine / token or SSH setup / gh login | `references/auth.md` |
| Create, triage, label, assign, close issues | `references/issues.md` |
| Branch, commit, open PR, watch CI, merge | `references/pr-workflow.md` |
| Carry an ISSUE to a verified PR (full delivery loop) | `references/issue-to-pr.md` |
| Review someone's PR: diffs, inline comments, verdict | `references/code-review.md` |
| Clone/create/fork repos, remotes, releases | `references/repo-management.md` |

Supporting assets: `scripts/gh-env.sh` + `scripts/git-credential-token.py`
(auth helpers), `templates/` (PR bodies, bug report, feature request),
`references/ci-troubleshooting.md`, `references/conventional-commits.md`,
`references/github-api-cheatsheet.md`, `references/review-output-template.md`.

## Local Proxy Setup (Windows)

On this Windows host, git routes through the local proxy `127.0.0.1:3067`, persisted as **global URL-scoped config** (inherited automatically by any newly initialized repo):

```bash
git config --global 'http.https://github.com.proxy'  http://127.0.0.1:3067
git config --global 'https.https://github.com.proxy' http://127.0.0.1:3067
```

**Three verified pitfalls:**

1. **Hermes `terminal` strips `ALL_PROXY`/`HTTP(S)_PROXY`** — having proxy env vars set does not mean git uses them. Relying only on env vars timed out after 45s on direct `ls-remote`. Persist it in `git config` instead of depending on shell env.
2. **URL-scoped keys still match after `url.insteadOf` injects credentials** — even with global `url.https://<token>@github.com/.insteadof https://github.com/`, `git config --get-urlmatch` still returns the proxy for `https://user:TOKEN@github.com/...`. Do not replace it with a generic `http.proxy`.
3. **URL-scoped config takes precedence over repo-local generic keys** — when both exist, the URL-scoped entry wins. Keeping both is harmless redundancy.

**Debugging discipline**: Reproduce network issues in a clean environment (`env -u ALL_PROXY -u HTTP_PROXY -u HTTPS_PROXY ...`), otherwise results may look falsely healthy. Confirm the failure exists first (direct timeout), then verify the fix (succeeds with proxy).

When a single repo fails to push, compare: `git -C <repo> config --local --get http.proxy`.

## Core discipline (applies to every workflow)

- Load THIS skill before any push/PR/CI work — do not hand-roll `gh` loops from
  memory. Monitoring CI with a bash `for` + `sleep` poll is the classic mistake:
  it either blocks the main session or gets backgrounded and floods the chat.
  Use `gh pr checks <n> --watch --interval 15` (or `--fail-fast`) instead; it
  blocks once and prints the final state. Only fall back to polling when
  `--watch` is unavailable.
- Preflight once per session: `gh auth status` — if it fails, go to
  `references/auth.md` before anything else.
- Prefer `gh` over raw REST; drop to `gh api` only for endpoints the
  porcelain lacks (the cheatsheet lists them).
- Never report CI green without checking `gh pr checks` yourself; never
  claim merged without verifying `state,mergedAt`.
- Read full context before writing: `gh issue view --comments` /
  `gh pr view --comments` — decisions live in threads, not titles.
- Sweep for duplicates before creating anything:
  `gh pr list --search` / `gh issue list --search`.
- **Bulk-merging dependabot PRs**: serial squash merges of same-ecosystem dependency PRs cause lockfile conflicts (`mergeable=CONFLICTING`, `mergeStateStatus=DIRTY`, `mergePullRequest: Pull Request has merge conflicts`) because every branch is cut from the same old base. Do NOT hand-resolve: dependabot auto-rebases its own branch when the base moves. Re-read `mergeable` after a short pause (`UNSTABLE` = rebase landed, checks re-running), confirm `gh pr checks` pass, then merge. The `update-branch` API returning 422 "There are no new commits on the base branch" means that auto-rebase has already happened — just retry the merge. If an `@dependabot rebase` comment receives no reaction/response for several minutes, fall back to `gh api -X PUT /repos/{owner}/{repo}/pulls/{n}/update-branch -f expected_head_sha=<sha>` to update the branch and retrigger checks cleanly.
- **`gh api -f` silently turns GET into POST**: `gh api notifications -f all=true` sends a POST to `/notifications` and returns 404 (endpoint has no POST). Query params belong in the URL — `gh api '/notifications?all=true'` — or pair `-f` with `-X GET`. Cost of not knowing: a false "token lacks the notifications scope" conclusion.
- **`gh run list --commit <short-sha>` can come back empty** even when a run exists for that revision (observed on freshly pushed commits). List with `-L 5 --json databaseId,headSha,status,conclusion` and filter `headSha[0:7]` yourself before concluding "no workflow applies"; then `gh run watch <id> --exit-status`.

## Verification

- The workflow's own reference file defines done for that task.
- Cross-cutting: every claim about remote state (CI, merge, release,
  issue state) is backed by a fresh `gh` read, never memory.
