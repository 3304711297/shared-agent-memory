# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `pip install faster-whisper` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **Copilot 403**: `gh auth login` tokens do NOT work for Copilot API. You must use the Copilot-specific OAuth device code flow via `hermes model` → GitHub Copilot.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first:
```bash
grep -i "failed to send\|error" ~/.hermes/logs/gateway.log | tail -20
```

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Session stuck on "context compression in progress"
Preflight compression triggers when context crosses the threshold (e.g. ~524k tokens on a 1M-ctx model). It is NOT a deadlock — verify via `compression_locks` in state.db (holder pid, expires_at keeps renewing) and `agent.log` (`grep -a "<session_id>" logs/agent.log | grep -a compress`). Typical loop: compression streams 120s+ with `last progress 0.0s ago` → user/UI interrupt → `commit_status: aborted, failure_class: explicit_interrupt` → auto-retry from scratch. A ~530k-token compression takes ~2.5 min; interrupting or sending new messages resets it.
1. Let it run: wait 3-5 min, watch agent.log for `commit_status: committed` / `in_place_committed`, then verify message_count shrank (sessions table, state.db).
2. If `last progress 0.0s ago` persists to the 600s ceiling every attempt: the provider is likely dropping the huge request (check for WinError 10053 near the turn in agent.log) — switch model/provider or start a fresh session; do not keep poking the stuck one.
3. A background watcher on agent.log for `commit_status` lines wakes you when it resolves.

### Token numbers: sidebar session row vs status bar (two different gauges)
- Sidebar session-row number = **cumulative consumption**: `input_tokens + output_tokens` summed over ALL API calls of the session (session-row.tsx L182). Each turn resends the whole context, so it grows every call; cache-read tokens are NOT included. Think odometer/流量表.
- Status bar `38k/1M` + its hover card (system prompt / tool defs / subagents / memory / conversation) = **current context size** = what the NEXT request will send. This is the number compression thresholds apply to. Think fuel gauge/油表.
- Once a session has several turns, sidebar ≥ status bar always; a 100k-vs-38k gap is normal, not a bug. Current Hermes threshold: compression preflight at ~524k tokens on 1M-ctx models.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### Reasoning effort `ultra`/`max`/`minimal` falls back to `medium` (8000) on non-adaptive `anthropic_messages` providers
- **Symptom**: Setting `agent.reasoning_effort: "ultra"` (or `"max"` / `"minimal"`) sends `budget_tokens: 8000` (`medium`) when using a non-Claude, non-Kimi model over `api_mode: anthropic_messages` (e.g., custom/local gateways serving Gemini or other models).
- **Cause**: `_supports_adaptive_thinking()` returns `False`, so `_thinking_kwargs()` in `agent/anthropic_adapter.py` reads `THINKING_BUDGET.get(effort, 8000)` where `THINKING_BUDGET` only defines `xhigh`/`high`/`medium`/`low` (tracked upstream in `NousResearch/hermes-agent#61334`).
- **Workaround**: Set `reasoning_effort` (or per-model `reasoning_overrides`) to `"xhigh"` (`32000`) or `"high"` (`16000`).

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

### Hermes update failure, hang, or crash (Windows)
See the dedicated skill `hermes-update-troubleshooting` (`skill_view('hermes-update-troubleshooting')`). It provides diagnosis for handoff chain breaks (window closes without relaunching), uv sync timeouts and NO_PROXY fixes, idle watchdog 124 terminations, and `[WinError 5]` DLL locks on `.previous-*` restore points.

