"""Contract tests for Magpie (agy-bridge) usage observation in token-stats."""

import json
import sys
import time
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "plugins" / "token-stats" / "dashboard"
sys.path.insert(0, str(PLUGIN_DIR))

import plugin_api  # noqa: E402


def test_check_magpie_usage_parses_today_model_usage(tmp_path, monkeypatch):
    today = time.strftime("%Y/%m/%d")
    log_file = tmp_path / "app.log"
    agy_dir = tmp_path / "magpie-agy-cli"
    agy_dir.mkdir()
    (agy_dir / "agy.exe").write_bytes(b"")
    (agy_dir / "agy.exe.version").write_text("1.5.21\n", encoding="utf-8")

    lines = [
        f'2020/01/01 09:00:00 plugin: [agy-bridge] {json.dumps({"action": "model_usage", "model": "old-model", "input_tokens": 9999, "cache_read_tokens": 0, "output_tokens": 99, "thinking_tokens": 0, "context_tokens": 9999})}',
        f'{today} 10:00:00 plugin: [agy-bridge] {json.dumps({"action": "replay", "agy_version": "1.5.21"})}',
        f'{today} 10:01:00 plugin: [agy-bridge] {json.dumps({"action": "model_usage", "model": "model-a", "input_tokens": 1000, "cache_read_tokens": 3000, "output_tokens": 200, "thinking_tokens": 100, "context_tokens": 4000})}',
    ]
    log_file.write_text("\n".join(lines), encoding="utf-8")

    monkeypatch.setattr(plugin_api, "_magpie_log_file", lambda: log_file)
    monkeypatch.setattr(plugin_api, "_magpie_agy_exe", lambda: agy_dir / "agy.exe")

    res = plugin_api.check_magpie_usage()
    assert res["status"] == "online"
    assert res["quotaSupported"] is False
    assert res["agyVersion"] == "1.5.21"
    assert res["today"]["calls"] == 1
    assert res["today"]["inputTokens"] == 1000
    assert res["today"]["cacheReadTokens"] == 3000
    assert res["today"]["cacheHitPercent"] == 75.0
    assert res["today"]["outputTokens"] == 200
    assert res["today"]["thinkingTokens"] == 100
    assert "old-model" not in res["today"]["models"]
    assert res["recent"]["model"] == "model-a"


def test_fetch_google_quota_returns_ok_in_magpie_mode_without_cpa(tmp_path, monkeypatch):
    today = time.strftime("%Y/%m/%d")
    log_file = tmp_path / "app.log"
    log_file.write_text(
        f'{today} 11:00:00 plugin: [agy-bridge] {json.dumps({"action": "model_usage", "model": "model-b", "input_tokens": 500, "cache_read_tokens": 500, "output_tokens": 50, "thinking_tokens": 25, "context_tokens": 1000})}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(plugin_api, "_cache_data", None)
    monkeypatch.setattr(plugin_api, "_cache_time", 0.0)
    monkeypatch.setattr(plugin_api, "get_auth_files", lambda: [])
    monkeypatch.setattr(plugin_api, "_read_magpie_bridge_accounts", lambda: [])
    monkeypatch.setattr(plugin_api, "_read_windows_keyring_antigravity", lambda: None)
    monkeypatch.setattr(plugin_api, "_magpie_log_file", lambda: log_file)
    monkeypatch.setattr(plugin_api, "_magpie_agy_exe", lambda: tmp_path / "missing" / "agy.exe")
    monkeypatch.setattr(plugin_api, "check_workbuddy_status", lambda: {"id": "workbuddy", "status": "offline", "statusLabel": "未启动", "note": "待机"})

    out = plugin_api.fetch_google_quota(force=True)
    assert out["status"] == "ok"
    assert out["mode"] == "magpie"
    assert out["googleQuotaAvailable"] is False
    assert "degraded" not in out
    assert out["magpie"]["today"]["calls"] == 1

    md = plugin_api.format_quota_markdown(out)
    assert "Magpie (Antigravity 插件" in md
    assert "降级模式" not in md


def test_read_magpie_bridge_accounts_and_fetch_quota(tmp_path, monkeypatch):
    acct_a = tmp_path / "accounts" / "acct-a" / ".gemini" / "antigravity-cli"
    acct_b = tmp_path / "accounts" / "acct-b" / ".gemini" / "antigravity-cli"
    acct_a.mkdir(parents=True)
    acct_b.mkdir(parents=True)

    (acct_a / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "dummy-a", "expiry": "2099-01-01T00:00:00Z"}, "id_token_email": "a@example.com"}),
        encoding="utf-8",
    )
    (acct_b / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "dummy-b", "expiry": "2099-01-01T00:00:00Z"}, "id_token_email": "b@example.com"}),
        encoding="utf-8",
    )
    (acct_b / "cli.log").write_text("newer\n", encoding="utf-8")

    monkeypatch.setattr(plugin_api, "_magpie_bridge_accounts_dir", lambda: tmp_path / "accounts")
    monkeypatch.setattr(plugin_api, "_cache_data", None)
    monkeypatch.setattr(plugin_api, "_cache_time", 0.0)
    monkeypatch.setattr(plugin_api, "get_auth_files", lambda: [])
    monkeypatch.setattr(plugin_api, "_read_windows_keyring_antigravity", lambda: None)
    monkeypatch.setattr(plugin_api, "_get_active_email", lambda: None)
    monkeypatch.setattr(plugin_api, "_magpie_log_file", lambda: tmp_path / "missing.log")
    monkeypatch.setattr(plugin_api, "_magpie_agy_exe", lambda: tmp_path / "missing" / "agy.exe")
    monkeypatch.setattr(plugin_api, "check_workbuddy_status", lambda: {"id": "workbuddy", "status": "offline", "statusLabel": "未启动", "note": "待机"})
    monkeypatch.setattr(
        plugin_api,
        "_fetch_single_google_quota",
        lambda path, auth: {
            "account": auth["email"],
            "plan": "Google AI",
            "priority": 100,
            "quota5h": 88.0 if auth["email"] == "b@example.com" else 50.0,
            "reset5h": "2099-01-01T05:00:00Z",
            "quotaWeekly": 95.0,
            "resetWeekly": "2099-01-07T00:00:00Z",
            "claudeQuota5h": 100,
            "claudeQuotaWeekly": 100,
        },
    )

    out = plugin_api.fetch_google_quota(force=True)
    assert out["status"] == "ok"
    assert out["mode"] == "magpie_bridge"
    assert out["googleQuotaAvailable"] is True
    assert out["accountsCount"] == 2
    assert out["source"] == "Google 官方直连 (Magpie 插件凭据)"
