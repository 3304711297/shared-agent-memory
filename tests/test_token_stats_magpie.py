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


def test_magpie_bridge_accounts_dir_prefers_agy_bridge_over_legacy(tmp_path, monkeypatch):
    monkeypatch.delenv("HERMES_MAGPIE_BRIDGE_DIR", raising=False)
    monkeypatch.setattr(plugin_api.Path, "home", staticmethod(lambda: tmp_path))

    legacy = tmp_path / ".local" / "state" / "magpie-agy-bridge" / "accounts"
    modern = tmp_path / ".local" / "state" / "agy-bridge" / "accounts"
    legacy.mkdir(parents=True)
    assert plugin_api._magpie_bridge_accounts_dir() == legacy

    modern.mkdir(parents=True)
    assert plugin_api._magpie_bridge_accounts_dir() == modern

    # When both hold the same email, newer token wins without duplicate rows
    old_tok = legacy / "old-acct" / ".gemini" / "antigravity-cli"
    new_tok = modern / "new-acct" / ".gemini" / "antigravity-cli"
    old_tok.mkdir(parents=True)
    new_tok.mkdir(parents=True)
    (old_tok / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "old-tok", "expiry": "2099-01-01T00:00:00Z"}, "id_token_email": "dup@example.com"}),
        encoding="utf-8",
    )
    (new_tok / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "new-tok", "expiry": "2099-01-01T00:00:00Z"}, "id_token_email": "dup@example.com"}),
        encoding="utf-8",
    )
    (modern.parent / "sessions.json").write_text(
        json.dumps({"entries": [{"key": "acct:new-acct:hash1", "at": 9999999999999}]}),
        encoding="utf-8",
    )

    items = plugin_api._read_magpie_bridge_accounts()
    assert len(items) == 1
    assert items[0][1]["access_token"] == "new-tok"
    assert items[0][1]["_is_session_active"] is True


def test_read_magpie_bridge_metadata_selects_active_account_and_pro_tier(tmp_path, monkeypatch):
    monkeypatch.delenv("HERMES_MAGPIE_BRIDGE_DIR", raising=False)
    bridge_root = tmp_path / "agy-bridge"
    acct_a = bridge_root / "accounts" / "acct-a" / ".gemini" / "antigravity-cli"
    acct_b = bridge_root / "accounts" / "acct-b" / ".gemini" / "antigravity-cli"
    acct_a.mkdir(parents=True)
    acct_b.mkdir(parents=True)

    (acct_a / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "tok-a", "refresh_token": "ref-a"}, "auth_method": "consumer", "id_token_email": "a@example.com"}),
        encoding="utf-8",
    )
    (acct_b / "antigravity-oauth-token").write_text(
        json.dumps({"token": {"access_token": "tok-b", "refresh_token": "ref-b"}, "auth_method": "consumer", "id_token_email": "b@example.com"}),
        encoding="utf-8",
    )
    (acct_b / "cli.log").write_text("older-cli\n", encoding="utf-8")

    (bridge_root / "sessions.json").write_text(
        json.dumps({"entries": [
            {"key": "acct:acct-b:1", "at": 1000},
            {"key": "acct:acct-a:2", "at": 5000},
        ]}),
        encoding="utf-8",
    )
    (bridge_root / "models.json").write_text(
        json.dumps({"byAgy": {
            "agy.exe#acct-a": {"at": 5000, "tier": "g1-pro-tier", "tierName": "Google AI Pro · Trial"},
            "agy.exe#acct-b": {"at": 1000, "tier": "free-tier", "tierName": "Google AI"},
        }}),
        encoding="utf-8",
    )

    monkeypatch.setattr(plugin_api, "_magpie_bridge_accounts_dir", lambda: bridge_root / "accounts")
    items = plugin_api._read_magpie_bridge_accounts()
    assert [a["email"] for _, a in items] == ["a@example.com", "b@example.com"]
    assert items[0][1]["_is_session_active"] is True
    assert items[0][1].get("plan") == "pro"
    assert items[1][1].get("plan") is None


def test_parse_quota_groups_supports_both_http_and_cli_schemas():
    http_groups = [{
        "displayName": "Gemini Models",
        "buckets": [
            {"bucketId": "gemini-5h", "remainingFraction": 0.6762, "resetTime": "2099-01-01T05:00:00Z"},
            {"bucketId": "gemini-weekly", "remainingFraction": 0.1704, "resetTime": "2099-01-07T00:00:00Z"},
        ],
    }]
    assert plugin_api._parse_quota_groups(http_groups) == (67.6, "2099-01-01T05:00:00Z", 17.0, "2099-01-07T00:00:00Z")

    cli_groups = [{
        "name": "Gemini Models",
        "buckets": [
            {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.4856, "reset_time": "2099-01-07T00:00:00Z"},
            {"id": "gemini-5h", "window": "5h", "remaining_fraction": 1, "reset_time": "2099-01-01T05:00:00Z"},
        ],
    }]
    assert plugin_api._parse_quota_groups(cli_groups) == (100.0, "2099-01-01T05:00:00Z", 48.6, "2099-01-07T00:00:00Z")


def test_fetch_single_google_quota_refreshes_expired_token_via_agy_cli_and_caches(tmp_path, monkeypatch):
    fake_exe = tmp_path / "agy.exe"
    fake_exe.write_bytes(b"")
    monkeypatch.setattr(plugin_api, "_magpie_agy_exe", lambda: fake_exe)
    monkeypatch.setattr(plugin_api, "_resolve_google_proxy_url", lambda: None)
    monkeypatch.setattr(plugin_api, "_refreshed_tokens", {})

    cli_calls = []

    class FakeProc:
        returncode = 0
        stdout = json.dumps({
            "status": "SUCCESS",
            "command": {
                "name": "usage",
                "data": {
                    "groups": [{
                        "name": "Gemini Models",
                        "buckets": [
                            {"id": "gemini-5h", "window": "5h", "remaining_fraction": 0.75, "reset_time": "2099-01-01T05:00:00Z"},
                            {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.5, "reset_time": "2099-01-07T00:00:00Z"},
                        ],
                    }]
                },
            },
        })

    def fake_run(cmd, **kwargs):
        cli_calls.append((cmd, kwargs))
        assert kwargs["env"].get("SSH_CONNECTION")
        tok_path = Path(kwargs["cwd"]) / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
        payload = json.loads(tok_path.read_text(encoding="utf-8"))
        assert payload["auth_method"] == "consumer"
        payload["token"]["access_token"] = "fresh-bearer-token"
        payload["token"]["expiry"] = "2099-01-01T00:00:00Z"
        tok_path.write_text(json.dumps(payload), encoding="utf-8")
        return FakeProc()

    http_calls = []

    class FakeHttpResp:
        status = 200

        def read(self):
            return json.dumps({
                "groups": [{
                    "displayName": "Gemini Models",
                    "buckets": [
                        {"bucketId": "gemini-5h", "remainingFraction": 0.74, "resetTime": "2099-01-01T05:00:00Z"},
                        {"bucketId": "gemini-weekly", "remainingFraction": 0.49, "resetTime": "2099-01-07T00:00:00Z"},
                    ],
                }]
            }).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class FakeOpener:
        def open(self, req, timeout=None):
            http_calls.append(req.get_header("Authorization"))
            return FakeHttpResp()

    monkeypatch.setattr(plugin_api.subprocess, "run", fake_run)
    monkeypatch.setattr(plugin_api, "_build_google_opener", lambda: FakeOpener())

    auth = {
        "access_token": "expired-token",
        "refresh_token": "refresh-tok-123",
        "expiry": "2020-01-01T00:00:00+08:00",
        "auth_method": "consumer",
        "email": "test@example.com",
        "priority": 100,
        "_source_kind": "magpie_bridge",
    }

    first = plugin_api._fetch_single_google_quota(tmp_path / "tok", auth)
    assert first is not None
    assert first["quota5h"] == 75.0
    assert first["quotaWeekly"] == 50.0
    assert len(cli_calls) == 1
    assert len(http_calls) == 0

    # Second call reuses the refreshed bearer token in memory via fast HTTP without spawning agy.exe
    second = plugin_api._fetch_single_google_quota(tmp_path / "tok", auth)
    assert second is not None
    assert second["quota5h"] == 74.0
    assert second["quotaWeekly"] == 49.0
    assert len(cli_calls) == 1
    assert http_calls == ["Bearer fresh-bearer-token"]


def test_degraded_mode_includes_magpie_status(tmp_path, monkeypatch):
    monkeypatch.setattr(plugin_api, "_cache_data", None)
    monkeypatch.setattr(plugin_api, "_cache_time", 0.0)
    monkeypatch.setattr(plugin_api, "_cache_file", lambda: tmp_path / "missing.json")
    monkeypatch.setattr(plugin_api, "get_auth_files", lambda: [])
    monkeypatch.setattr(
        plugin_api,
        "_read_magpie_bridge_accounts",
        lambda: [(tmp_path / "tok", {"access_token": "bad", "email": "x@example.com", "_source_kind": "magpie_bridge"})],
    )
    monkeypatch.setattr(plugin_api, "_read_windows_keyring_antigravity", lambda: None)
    monkeypatch.setattr(plugin_api, "_fetch_single_google_quota", lambda p, a: None)
    monkeypatch.setattr(plugin_api, "check_workbuddy_status", lambda: {"id": "workbuddy", "status": "offline", "statusLabel": "未启动", "note": "待机"})
    monkeypatch.setattr(plugin_api, "check_magpie_usage", lambda: {"id": "magpie", "status": "online", "statusLabel": "托管中", "today": {"calls": 3}})

    out = plugin_api.fetch_google_quota(force=True)
    assert out["status"] == "degraded"
    assert out["degraded"] is True
    assert out["magpie"]["today"]["calls"] == 3
    assert [p["id"] for p in out["providers"]] == ["magpie", "workbuddy"]
