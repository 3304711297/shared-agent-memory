"""token-stats dashboard plugin — Google/Antigravity quota API, mounted at /api/plugins/token-stats/.

Port of the standalone quota micro-service into a Hermes dashboard-plugin backend router,
so the desktop app's own backend process serves the data — no scheduled task, no separate daemon.
Lifecycle follows the desktop app: app open → service up; app closed → service down.

Auth model: these routes inherit the dashboard's own auth middleware chain
(_plugin_api_runtime_gate in web_server.py + token/session auth). CORS is not needed —
the desktop renderer reaches the backend through the app's namespace-scoped REST door
(host.request / pluginRest / ctx.rest), never cross-origin.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import tempfile
import threading
import time
import datetime
from pathlib import Path
from typing import Any, Optional
from concurrent.futures import ThreadPoolExecutor

import sqlite3 as _sqlite3

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

log = logging.getLogger(__name__)

router = APIRouter()

CACHE_TTL = 30  # seconds — matches the standalone service's behaviour
PROXY_URL = os.environ.get("HERMES_QUOTA_PROXY", "http://127.0.0.1:3067")

_cache_lock = threading.Lock()
_cache_data: Optional[dict] = None
_cache_time = 0.0

_refreshed_token_lock = threading.Lock()
_refreshed_tokens: dict[str, dict[str, str]] = {}


def _hermes_home() -> Path:
    home = os.environ.get("HERMES_HOME")
    return Path(home) if home else Path.home() / ".hermes"


def _candidate_base_dirs() -> list[Path]:
    """Discover potential EasyCLIProxyAPI root directories dynamically."""
    candidates: list[Path] = []
    standard_roots = [
        Path(r"D:\EasyCLIProxyAPI-v0.3.8-Windows-amd64"),
        Path(r"D:\EasyCLIProxyAPI"),
        Path(r"D:\EasyCLIProxyAPI-v0.2.71-Windows-amd64"),
    ]
    for r in standard_roots:
        if r.exists() and r not in candidates:
            candidates.append(r)

    # 动态探测 D:\ 与 C:\ 盘下匹配 EasyCLIProxyAPI 的目录（按版本与修改时间降序优先最新目录）
    for drive in ["D:\\", "C:\\"]:
        drive_path = Path(drive)
        if drive_path.exists():
            try:
                matches = [p for p in drive_path.glob("*EasyCLIProxyAPI*") if p.is_dir()]
                matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                for p in matches:
                    if p not in candidates:
                        candidates.append(p)
            except Exception:
                pass
    return candidates


def _auth_dir() -> Path:
    override = os.environ.get("HERMES_QUOTA_AUTH_DIR")
    if override:
        return Path(override)

    # 遍历候选根目录，优先寻找同时存在且包含 antigravity-*.json 的 oauth 或 auth 子目录
    for base in _candidate_base_dirs():
        for sub in ("oauth", "auth"):
            cand = base / sub
            if cand.is_dir() and any(cand.glob("antigravity-*.json")):
                return cand

    # 降级：如果未找到包含 json 的目录，返回第一个存在的 oauth 或 auth 目录
    for base in _candidate_base_dirs():
        for sub in ("oauth", "auth"):
            cand = base / sub
            if cand.is_dir():
                return cand

    default_new = Path(r"D:\EasyCLIProxyAPI-v0.3.8-Windows-amd64\oauth")
    if default_new.exists():
        return default_new
    return Path(r"D:\EasyCLIProxyAPI\auth")


def _cache_file() -> Path:
    # Keep runtime cache outside desktop-plugins/token-stats/: Electron's reconcile
    # pass compares the full published file tree against plugins/token-stats/desktop/
    # and wipes/re-copies the directory whenever an extra file appears.
    return _hermes_home() / "cache" / "token-stats" / "direct-quota.json"


def _find_usage_db() -> Optional[Path]:
    auth = _auth_dir()
    candidates = [
        auth.parent / "usage-records" / "usage.db",
        Path(r"D:\EasyCLIProxyAPI-v0.3.8-Windows-amd64\usage-records\usage.db"),
        Path(r"D:\EasyCLIProxyAPI-v0.2.71-Windows-amd64\usage-records\usage.db"),
        Path(r"D:\EasyCLIProxyAPI\usage-records\usage.db"),
    ]
    for c in candidates:
        if c.exists():
            return c
    for base in _candidate_base_dirs():
        cand = base / "usage-records" / "usage.db"
        if cand.exists():
            return cand
    return None


def _get_active_email() -> Optional[str]:
    """Identify the currently active/most recently used account from EasyCLIProxyAPI."""
    db_path = _find_usage_db()
    if db_path and db_path.exists():
        try:
            import sqlite3
            conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
            try:
                row = conn.execute(
                    "SELECT source FROM usage_events WHERE source != '' ORDER BY id DESC LIMIT 1"
                ).fetchone()
                if row and row[0]:
                    return row[0].strip()
            finally:
                conn.close()
        except Exception:
            pass

    log_file = _auth_dir() / "logs" / "main.log"
    if log_file.exists():
        try:
            with open(log_file, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - 8192))
                tail = f.read().decode("utf-8", errors="ignore")
            import re
            matches = re.findall(r"auth=antigravity-([^ \t\r\n]+\.json)", tail)
            if matches:
                last = matches[-1]
                if last.endswith(".json"):
                    return last[:-5]
        except Exception:
            pass

    return None


def _read_keyring_email() -> str:
    """Read the most recent authenticated email from ~/.gemini/antigravity-cli/log/cli-*.log."""
    log_dir = Path.home() / ".gemini" / "antigravity-cli" / "log"
    if not log_dir.is_dir():
        return "Google Antigravity (Keyring)"
    try:
        logs = sorted(log_dir.glob("cli-*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        import re
        for lp in logs[:5]:
            txt = lp.read_text(encoding="utf-8", errors="ignore")
            m = re.findall(r"applyAuthResult:\s*email=([^\s,]+)", txt)
            if m:
                return m[-1]
    except Exception:
        pass
    return "Google Antigravity (Keyring)"


def _read_windows_keyring_antigravity() -> Optional[dict[str, Any]]:
    """Read Google Antigravity OAuth token from Windows Credential Manager (gemini:antigravity)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        import ctypes.wintypes as wt

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [
                ("Flags", wt.DWORD),
                ("Type", wt.DWORD),
                ("TargetName", wt.LPWSTR),
                ("Comment", wt.LPWSTR),
                ("LastWritten", wt.FILETIME),
                ("CredentialBlobSize", wt.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wt.DWORD),
                ("AttributeCount", wt.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wt.LPWSTR),
                ("UserName", wt.LPWSTR),
            ]

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        advapi32.CredReadW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
        advapi32.CredReadW.restype = wt.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]

        pcred = ctypes.POINTER(CREDENTIAL)()
        if not advapi32.CredReadW("gemini:antigravity", 1, 0, ctypes.byref(pcred)):
            return None
        try:
            cred = pcred.contents
            blob = bytes(cred.CredentialBlob[: cred.CredentialBlobSize])
        finally:
            advapi32.CredFree(pcred)

        obj = json.loads(blob.decode("utf-8"))
        tok = obj.get("token") if isinstance(obj, dict) else None
        if not isinstance(tok, dict) or not tok.get("access_token"):
            return None
        return {
            "access_token": tok["access_token"],
            "refresh_token": tok.get("refresh_token", ""),
            "expiry": tok.get("expiry", ""),
            "auth_method": str(obj.get("auth_method") or "consumer"),
            "project_id": "aicode-consumers",
            "email": _read_keyring_email(),
            "priority": 100,
            "_source_kind": "keyring",
        }
    except Exception:
        return None


def _magpie_bridge_accounts_dir() -> Path:
    """Resolve Magpie agy-bridge isolated accounts directory (agy-bridge preferred over legacy magpie-agy-bridge)."""
    override = os.environ.get("HERMES_MAGPIE_BRIDGE_DIR")
    if override:
        return Path(override) / "accounts"
    for rel in ("agy-bridge", "magpie-agy-bridge"):
        cand = Path.home() / ".local" / "state" / rel / "accounts"
        if cand.is_dir():
            return cand
    return Path.home() / ".local" / "state" / "agy-bridge" / "accounts"


def _read_magpie_bridge_metadata(bridge_root: Path) -> tuple[Optional[str], dict[str, dict[str, Any]]]:
    """Read active account hint from sessions.json and tier/activity metadata from models.json."""
    latest_acct_id: Optional[str] = None
    latest_at = -1
    sessions_file = bridge_root / "sessions.json"
    if sessions_file.is_file():
        try:
            sdata = json.loads(sessions_file.read_text(encoding="utf-8"))
            for entry in sdata.get("entries") or []:
                key = str(entry.get("key") or "")
                at_val = int(entry.get("at") or 0)
                if key.startswith("acct:") and at_val >= latest_at:
                    parts = key.split(":")
                    if len(parts) >= 2 and parts[1]:
                        latest_acct_id = parts[1]
                        latest_at = at_val
        except Exception:
            pass

    model_meta: dict[str, dict[str, Any]] = {}
    models_file = bridge_root / "models.json"
    if models_file.is_file():
        try:
            mdata = json.loads(models_file.read_text(encoding="utf-8"))
            by_agy = mdata.get("byAgy") if isinstance(mdata, dict) else None
            if isinstance(by_agy, dict):
                for k, info in by_agy.items():
                    if "#" not in str(k) or not isinstance(info, dict):
                        continue
                    acct_id = str(k).rsplit("#", 1)[-1].strip()
                    if not acct_id:
                        continue
                    at_val = int(info.get("at") or 0)
                    prev = model_meta.get(acct_id)
                    if prev is None or at_val >= prev.get("at", 0):
                        model_meta[acct_id] = {
                            "at": at_val,
                            "tier": str(info.get("tier") or ""),
                            "tierName": str(info.get("tierName") or ""),
                        }
        except Exception:
            pass

    return latest_acct_id, model_meta


def _read_magpie_bridge_accounts() -> list[tuple[Path, dict[str, Any]]]:
    """Read Google Antigravity OAuth tokens saved by Magpie's agy-bridge plugin."""
    primary_dir = _magpie_bridge_accounts_dir()
    scan_dirs: list[Path] = []
    if primary_dir.is_dir():
        scan_dirs.append(primary_dir)

    if not os.environ.get("HERMES_MAGPIE_BRIDGE_DIR"):
        default_new = Path.home() / ".local" / "state" / "agy-bridge" / "accounts"
        default_old = Path.home() / ".local" / "state" / "magpie-agy-bridge" / "accounts"
        if primary_dir == default_new and default_old.is_dir() and default_old not in scan_dirs:
            scan_dirs.append(default_old)

    if not scan_dirs:
        return []

    found: list[tuple[tuple[int, float], Path, dict[str, Any]]] = []
    seen_emails: dict[str, int] = {}

    for accounts_dir in scan_dirs:
        latest_acct_id, model_meta = _read_magpie_bridge_metadata(accounts_dir.parent)
        for acct_dir in sorted(accounts_dir.iterdir()):
            if not acct_dir.is_dir():
                continue
            tok_file = acct_dir / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
            if not tok_file.is_file():
                continue
            try:
                obj = json.loads(tok_file.read_text(encoding="utf-8"))
                tok = obj.get("token") if isinstance(obj, dict) else None
                if not isinstance(tok, dict) or not (tok.get("access_token") or tok.get("refresh_token")):
                    continue
                email = str(obj.get("id_token_email") or acct_dir.name).strip()
                cli_log = acct_dir / ".gemini" / "antigravity-cli" / "cli.log"
                tok_mtime = tok_file.stat().st_mtime
                log_mtime = cli_log.stat().st_mtime if cli_log.exists() else 0.0
                meta = model_meta.get(acct_dir.name, {})
                meta_at = float(meta.get("at") or 0) / 1000.0
                activity = max(tok_mtime, log_mtime, meta_at)
                is_session_active = acct_dir.name == latest_acct_id
                sort_key = (1 if is_session_active else 0, activity)

                tier_str = f"{meta.get('tier', '')} {meta.get('tierName', '')}".lower()
                is_pro = "pro" in tier_str
                auth_payload: dict[str, Any] = {
                    "access_token": tok.get("access_token", ""),
                    "refresh_token": tok.get("refresh_token", ""),
                    "expiry": tok.get("expiry", ""),
                    "auth_method": str(obj.get("auth_method") or "consumer"),
                    "project_id": "aicode-consumers",
                    "email": email,
                    "priority": 100,
                    "_source_kind": "magpie_bridge",
                    "_mtime": activity,
                    "_is_session_active": is_session_active,
                }
                if is_pro:
                    auth_payload["plan"] = "pro"
                    auth_payload["is_pro"] = True

                email_key = email.lower()
                existing_idx = seen_emails.get(email_key)
                if existing_idx is not None:
                    if sort_key > found[existing_idx][0]:
                        found[existing_idx] = (sort_key, tok_file, auth_payload)
                else:
                    seen_emails[email_key] = len(found)
                    found.append((sort_key, tok_file, auth_payload))
            except Exception:
                continue

    found.sort(key=lambda item: item[0], reverse=True)
    return [(p, auth) for _, p, auth in found]


def get_auth_files() -> list[tuple[Path, dict]]:
    """Return all valid Antigravity auth files and their parsed metadata."""
    auth_dir = _auth_dir()
    if not auth_dir.exists():
        return []
    files: list[tuple[Path, dict]] = []
    for f in sorted(auth_dir.iterdir()):
        if f.name.startswith("antigravity-") and f.name.endswith(".json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if not data.get("disabled", False):
                    files.append((f, data))
            except Exception:
                continue
    return files


def get_auth_file() -> Optional[str]:
    auth_items = get_auth_files()
    if not auth_items:
        return None
    active_email = _get_active_email()
    if active_email:
        for p, d in auth_items:
            if d.get("email") == active_email:
                return str(p)
    auth_items.sort(key=lambda x: (x[1].get("priority", 0), x[1].get("timestamp", 0)), reverse=True)
    return str(auth_items[0][0])


def _stale_disk_cache() -> Optional[dict]:
    cache = _cache_file()
    if not cache.exists():
        return None
    try:
        old = json.loads(cache.read_text(encoding="utf-8"))
        old["stale"] = True
        return old
    except Exception:
        return None


_rl_cache: Optional[dict] = None
_rl_cache_time = 0.0
RL_CACHE_TTL = 20  # seconds — log scanning is cheap but not free; panel polls every 15s


def _fmt_credits_exact(value: Any) -> str:
    """积分的精确呈现（保留 2 位小数、去尾零，不约数、不显示浮点噪声）。

    上游 `CycleRemainCapacity` 是量化到 2 位小数的字符串，经 float64 呈现会带二进制
    尾数（实测 `"833.33000192"` 真值即 833.33 —— `833.33000192 + 3316.66999808 == 4150`
    精确闭合，证明尾数是浮点噪声而非真实额度）。故此处按 2 位小数量化后再去尾零：
    既保住真值精度，也不把噪声当有效数字展示。
    """
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    if num != num or num in (float("inf"), float("-inf")):  # NaN / inf
        return "—"
    text = f"{num:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def _workbuddy_rate_limit() -> dict[str, Any]:
    """WorkBuddy(8787) 上游频率限制状态与滚动用量观测（只读，不发起任何探测请求）。

    数据来源与优先级：
      ① 反代自曝端点 http://127.0.0.1:8787/api/rate_limit（新版 converter.py 提供，
         由真实上游 6004 报文落盘，最准）；
      ② 回退：扫描 Hermes 自身 logs/errors.log(+.1) 中的 6004 报文
         （老版构建没有 ① 时仍可用，纯被动解析，不消耗任何配额）。
    滚动用量一律来自反代 usage.jsonl 的本地统计（近 5h / 24h）。

    注意：腾讯侧并未公开固定阈值，实测「触发时的 5h 请求数」在 46~212 之间、
    「5h token 量」在 9.3M~20.3M 之间均出现过，且与未触发区间存在重叠，
    因此这里**只报实测值，不伪造百分比/阈值**。
    """
    global _rl_cache, _rl_cache_time
    if _rl_cache is not None and (time.time() - _rl_cache_time) < RL_CACHE_TTL:
        return dict(_rl_cache)

    import re as _rl_re
    import urllib.request as _u

    chat = _read_current_chat_route()
    model = chat.get("model") or ""
    out: dict[str, Any] = {
        "model": model,
        "state": "unknown",
        "resetAt": None,
        "resetLocal": None,
        "remainingSec": None,
        "message": None,
        "observed": {},
        "source": None,
    }

    # ---------- ① 优先：反代自曝端点 ----------
    try:
        opener = _u.build_opener(_u.ProxyHandler({}))
        with opener.open("http://127.0.0.1:8787/api/rate_limit", timeout=1.5) as r:
            rl = json.loads(r.read().decode("utf-8"))
        models = (rl or {}).get("models") or {}
        entry = models.get(model) if model else None
        if not entry and not model and models:
            entry = next(iter(models.values()))
        if entry:
            out.update(
                state=entry.get("state") or "unknown",
                resetAt=entry.get("resetAt"),
                resetLocal=entry.get("resetLocal"),
                remainingSec=entry.get("remainingSec"),
                message=entry.get("message"),
                source="workbuddy2api /api/rate_limit",
                limitedUid=entry.get("limitedUid"),
                limitedNickname=entry.get("limitedNickname"),
                isActiveAccountLimited=entry.get("isActiveAccountLimited"),
            )
            # 反代自 a404e80 起把「冷却已结束」从 ok 细化为 expired，三态语义：
            #   limited=正在冷却 / expired=曾限过已恢复 / ok=从未被限（无条目）
            # 这里原样透传给展示层，不做折叠——否则已恢复会被误报成「正常」或「未知」。
        elif rl is not None:
            out.update(
                state="ok",
                source="workbuddy2api /api/rate_limit",
            )
        if rl:
            if "rotation" in rl:
                out["rotation"] = rl.get("rotation")
            if "server" in rl:
                out["server"] = rl.get("server")
            if "nickname" in rl:
                out["nickname"] = rl.get("nickname")
            if "models" in rl:
                out["allModels"] = rl.get("models")
            if "accountCooldowns" in rl:
                out["accountCooldowns"] = rl.get("accountCooldowns")
            if "nightFree" in rl:
                out["nightFree"] = bool(rl.get("nightFree"))
            if "nightWindow" in rl:
                out["nightWindow"] = rl.get("nightWindow")
            # 降级感知透传（converter d311129+）：/api/rate_limit.fallbacks =
            # {requested: {actual, reason, count, lastLocal}}。当前会话模型命中时
            # 提升为顶层 fallback 字段，展示层据此渲染「你以为在用 ≠ 实际在用」。
            fbs = rl.get("fallbacks") or {}
            if fbs:
                out["allFallbacks"] = fbs
                hit = fbs.get(model)
                if hit:
                    out["fallback"] = {"requested": model, **hit}
            ru = rl.get("rollingUsage") or {}
            u_entry = ru.get(model) if model else None
            if not u_entry and not model and ru:
                u_entry = next(iter(ru.values()))
            if u_entry:
                out.setdefault("observed", {}).update(u_entry)
    except Exception:
        pass

    # ---------- ② 回退：解析 Hermes errors.log 的 6004 报文 ----------
    if not out.get("resetAt"):
        found: dict[str, Any] = {}
        for name in ("errors.log.1", "errors.log"):
            p = _hermes_home() / "logs" / name
            if not p.exists():
                continue
            try:
                size = p.stat().st_size
                with open(p, "rb") as f:
                    f.seek(max(0, size - 4 * 1024 * 1024))
                    tail = f.read().decode("utf-8", errors="ignore")
            except Exception:
                continue
            for m in _rl_re.finditer(
                r"model=([\w.\-]+).*?\"code\":6004,\"msg\":\"([^\"]*?将在\s*"
                r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*UTC\+8\s*重置[^\"]*?)\"",
                tail,
            ):
                try:
                    ts = datetime.datetime.strptime(m.group(3), "%Y-%m-%d %H:%M:%S").replace(
                        tzinfo=datetime.timezone(datetime.timedelta(hours=8))
                    )
                except Exception:
                    continue
                sec = ts.timestamp() - time.time()
                if sec <= 0:
                    continue  # 已过期，冷却结束
                cand = {
                    "model": m.group(1),
                    "state": "limited",
                    "resetAt": ts.isoformat(),
                    "resetLocal": m.group(3)[11:],
                    "remainingSec": int(sec),
                    "message": m.group(2),
                }
                # 命中当前聊天模型的优先；否则取最近一次
                if model and cand["model"] == model:
                    found = cand
                    break
                if not found:
                    found = cand
        if found:
            out.update(found)
            out["source"] = "Hermes errors.log (6004 报文)"
        elif out.get("source") is None:
            out["state"] = "ok"
            out["source"] = "Hermes errors.log (无 6004)"

    # ---------- 滚动用量观测（usage.jsonl） ----------
    try:
        now_ms = time.time() * 1000
        tz8 = datetime.timezone(datetime.timedelta(hours=8))
        now_dt = datetime.datetime.now(tz8)
        today_start_ms = now_dt.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000
        reqs_today = tok_today = err_today = 0
        reqs5 = reqs24 = err5 = 0
        tok5 = tok24 = 0
        last429: Optional[float] = None
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "workbuddy2api" / "usage" / "usage.jsonl"
        if not p.exists():
            p = Path(os.environ.get("LOCALAPPDATA", "")) / "codebuddy2openai" / "usage" / "usage.jsonl"
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    ts = rec.get("ts")
                    if not ts or (now_ms - ts) > 24 * 3600 * 1000:
                        continue
                    if model and rec.get("model") != model:
                        continue
                    age5 = (now_ms - ts) <= 5 * 3600 * 1000
                    tokens = (rec.get("input_tokens") or 0) + (rec.get("output_tokens") or 0)
                    if rec.get("ok"):
                        reqs24 += 1
                        tok24 += tokens
                        if age5:
                            reqs5 += 1
                            tok5 += tokens
                        if ts >= today_start_ms:
                            reqs_today += 1
                            tok_today += tokens
                    elif rec.get("error") == "HTTP 429":
                        if age5:
                            err5 += 1
                        if ts >= today_start_ms:
                            err_today += 1
                        if last429 is None or ts > last429:
                            last429 = ts
        observed_local = {
            "reqsToday": reqs_today,
            "tokensToday": tok_today,
            "err429_today": err_today,
            "reqs5h": reqs5,
            "reqs24h": reqs24,
            "tokens5h": tok5,
            "tokens24h": tok24,
            "err429_5h": err5,
            "last429Local": (
                time.strftime("%m-%d %H:%M:%S", time.localtime(last429 / 1000)) if last429 else None
            ),
        }
        if "observed" not in out or not out["observed"]:
            out["observed"] = observed_local
        else:
            # 补齐可能缺失的字段
            for k, v in observed_local.items():
                out["observed"].setdefault(k, v)
        if "nightFree" not in out:
            out["nightFree"] = (now_dt.hour >= 23 or now_dt.hour < 8)
    except Exception:
        pass

    if out.get("state") == "unknown" and out.get("observed"):
        out["state"] = "limited" if out["observed"].get("err429_5h") else "ok"
    try:
        out["observedAt"] = time.strftime("%H:%M:%S")
    except Exception:
        pass
    with _cache_lock:
        _rl_cache = out
        _rl_cache_time = time.time()
    return out


def _magpie_log_file() -> Path:
    override = os.environ.get("HERMES_MAGPIE_LOG")
    if override:
        return Path(override)
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        return Path(local_app) / "magpie" / "logs" / "app.log"
    return Path.home() / "AppData" / "Local" / "magpie" / "logs" / "app.log"


def _magpie_agy_exe() -> Path:
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        return Path(local_app) / "magpie-agy-cli" / "agy.exe"
    return Path.home() / "AppData" / "Local" / "magpie-agy-cli" / "agy.exe"


def check_magpie_usage() -> dict[str, Any]:
    """Read-only observation of Magpie Antigravity plugin usage from app.log.

    Magpie's agy-bridge does not expose remaining 5h/weekly quota percentages,
    so this reports live token & call metrics parsed from [agy-bridge] logs.
    """
    log_path = _magpie_log_file()
    agy_exe = _magpie_agy_exe()
    today_prefix = time.strftime("%Y/%m/%d")

    agy_version: Optional[str] = None
    ver_file = agy_exe.parent / "agy.exe.version"
    if ver_file.exists():
        try:
            agy_version = ver_file.read_text(encoding="utf-8", errors="ignore").strip() or None
        except Exception:
            pass

    calls_today = 0
    input_today = 0
    cache_read_today = 0
    output_today = 0
    thinking_today = 0
    models_today: dict[str, dict[str, int]] = {}
    last_model: Optional[str] = None
    last_context = 0
    last_time_local: Optional[str] = None

    if log_path.exists():
        try:
            with open(log_path, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                # Read up to last 4 MB for fast bounded parsing
                f.seek(max(0, size - 4 * 1024 * 1024))
                chunk = f.read().decode("utf-8", errors="ignore")
            for line in chunk.splitlines():
                if "[agy-bridge]" not in line:
                    continue
                brace = line.find("{")
                if brace < 0:
                    continue
                try:
                    ev = json.loads(line[brace:])
                except Exception:
                    continue
                if ev.get("agy_version"):
                    agy_version = str(ev["agy_version"])
                if ev.get("action") != "model_usage":
                    continue
                line_date = line[:10]
                line_time = line[11:19] if len(line) >= 19 else ""
                m_name = str(ev.get("model") or "unknown")
                inp = int(ev.get("input_tokens") or 0)
                cread = int(ev.get("cache_read_tokens") or 0)
                outp = int(ev.get("output_tokens") or 0)
                think = int(ev.get("thinking_tokens") or 0)
                ctx_tok = int(ev.get("context_tokens") or 0)

                last_model = m_name
                last_context = ctx_tok
                if line_time:
                    last_time_local = line_time

                if line_date == today_prefix:
                    calls_today += 1
                    input_today += inp
                    cache_read_today += cread
                    output_today += outp
                    thinking_today += think
                    m_bucket = models_today.setdefault(
                        m_name,
                        {"calls": 0, "inputTokens": 0, "cacheReadTokens": 0, "outputTokens": 0, "thinkingTokens": 0},
                    )
                    m_bucket["calls"] += 1
                    m_bucket["inputTokens"] += inp
                    m_bucket["cacheReadTokens"] += cread
                    m_bucket["outputTokens"] += outp
                    m_bucket["thinkingTokens"] += think
        except Exception:
            pass

    is_online = log_path.exists() or agy_exe.exists()
    prompt_total = input_today + cache_read_today
    cache_hit_pct = round(cache_read_today / prompt_total * 100, 1) if prompt_total > 0 else 0.0
    total_tokens = input_today + cache_read_today + output_today + thinking_today

    return {
        "id": "magpie",
        "name": "Magpie (Antigravity 插件)",
        "status": "online" if is_online else "offline",
        "statusLabel": "托管中" if is_online else "未检测到",
        "quotaSupported": False,
        "agyVersion": agy_version,
        "today": {
            "calls": calls_today,
            "inputTokens": input_today,
            "cacheReadTokens": cache_read_today,
            "outputTokens": output_today,
            "thinkingTokens": thinking_today,
            "totalTokens": total_tokens,
            "cacheHitPercent": cache_hit_pct,
            "models": models_today,
        },
        "recent": {
            "model": last_model,
            "contextTokens": last_context,
            "timeLocal": last_time_local,
        },
        "note": (
            f"今日 {calls_today} 次调用 · 缓存命中 {cache_hit_pct}% · 暂不支持剩余额度接口"
            if is_online
            else "未检测到 Magpie Antigravity 插件"
        ),
    }


def check_workbuddy_status() -> dict[str, Any]:
    """Non-blocking check for local WorkBuddy / workbuddy2api gateway (port 8787).

    Probes /v1/models for liveness, then fetches /api/usage_summary for
    credits & active account (endpoint added by ZCode, commit 5b4381c).
    """
    import urllib.request

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    endpoint = "http://127.0.0.1:8787/v1"
    try:
        req = urllib.request.Request(f"{endpoint}/models")
        with opener.open(req, timeout=1.5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = data.get("data", [])
                base: dict[str, Any] = {
                    "id": "workbuddy",
                    "name": "WorkBuddy (workbuddy2api)",
                    "status": "online",
                    "statusLabel": "运行中",
                    "endpoint": endpoint,
                    "modelsCount": len(models),
                    "note": f"已挂载 {len(models)} 个可用模型",
                }
                # Fetch credits & account summary
                try:
                    req2 = urllib.request.Request("http://127.0.0.1:8787/api/usage_summary")
                    with opener.open(req2, timeout=4) as resp2:
                        usage = json.loads(resp2.read().decode("utf-8"))
                    if "error" not in usage:
                        remain = usage.get("remain", 0.0)
                        total = usage.get("total", 0.0)
                        pct = round(remain / total * 100, 1) if total > 0 else 0.0
                        base.update({
                            "usage": {
                                "nickname": usage.get("nickname", "—"),
                                "total": total,
                                "remain": remain,
                                "used": usage.get("used", 0.0),
                                "remainPercent": pct,
                                "isPaidUser": usage.get("is_paid_user", False),
                                "packages": usage.get("packages", []),
                            },
                            "note": f"账号「{usage.get('nickname', '—')}」· 积分 {_fmt_credits_exact(remain)}/{_fmt_credits_exact(total)} ({pct}%)",
                        })
                    else:
                        base["usageError"] = usage.get("error", "unknown")
                except Exception as exc:
                    base["usageError"] = f"积分获取失败: {exc}"
                # 上游频率限制状态（只读，不消耗配额）
                try:
                    base["rateLimit"] = _workbuddy_rate_limit()
                except Exception as exc:
                    base["rateLimit"] = {"state": "unknown", "error": str(exc)}
                return base
    except Exception:
        pass

    return {
        "id": "workbuddy",
        "name": "WorkBuddy (workbuddy2api)",
        "status": "offline",
        "statusLabel": "未启动",
        "endpoint": endpoint,
        "modelsCount": 0,
        "note": "本地反代服务待机中 (端口 8787)",
        "rateLimit": {"state": "offline"},
    }


def _resolve_google_proxy_url() -> Optional[str]:
    """Return explicit HERMES_QUOTA_PROXY or reachable local 3067 proxy URL, else None."""
    import socket
    from urllib.parse import urlparse

    explicit_proxy = os.environ.get("HERMES_QUOTA_PROXY")
    if explicit_proxy:
        return explicit_proxy
    try:
        parsed = urlparse(PROXY_URL)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 3067
        with socket.create_connection((host, port), timeout=0.25):
            return PROXY_URL
    except Exception:
        return None


def _build_google_opener():
    """Build urllib opener using HERMES_QUOTA_PROXY, reachable local 3067 proxy, or system default."""
    import urllib.request

    proxy_url = _resolve_google_proxy_url()
    if proxy_url:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    return urllib.request.build_opener()


def _parse_expiry_ts(expiry_str: Any) -> Optional[float]:
    """Parse ISO-8601 expiry timestamp (handling Z suffix and >6 fractional digits)."""
    if not expiry_str or not isinstance(expiry_str, str):
        return None
    s = expiry_str.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    s = re.sub(r"(\.\d{6})\d+", r"\1", s)
    try:
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def _is_token_expired(expiry_str: Any, leeway_sec: float = 30.0) -> bool:
    """Return True only when expiry_str parses cleanly and is already expired (within leeway)."""
    ts = _parse_expiry_ts(expiry_str)
    if ts is None:
        return False
    return ts <= (time.time() + leeway_sec)


def _refresh_google_access_token(auth: dict, opener) -> Optional[str]:
    """Refresh OAuth access_token when client credentials and refresh_token are available."""
    refresh_token = auth.get("refresh_token") or ""
    client_id = auth.get("client_id") or os.environ.get("HERMES_GOOGLE_CLIENT_ID", "")
    client_secret = auth.get("client_secret") or os.environ.get("HERMES_GOOGLE_CLIENT_SECRET", "")
    if not (refresh_token and client_id and client_secret):
        return None
    try:
        import urllib.parse
        import urllib.request

        body = urllib.parse.urlencode({
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with opener.open(req, timeout=8) as res:
            if res.status != 200:
                return None
            tok = json.loads(res.read().decode("utf-8"))
            return tok.get("access_token")
    except Exception:
        return None


def _parse_quota_groups(groups: list[dict[str, Any]]) -> tuple[Optional[float], Optional[str], Optional[float], Optional[str]]:
    """Extract Gemini 5h & weekly remaining percentages and reset timestamps from API or agy CLI groups."""
    quota_5h: Optional[float] = None
    reset_5h: Optional[str] = None
    quota_weekly: Optional[float] = None
    reset_weekly: Optional[str] = None

    for g in groups or []:
        if not isinstance(g, dict):
            continue
        dname = str(g.get("displayName") or g.get("name") or "")
        for b in g.get("buckets") or []:
            if not isinstance(b, dict):
                continue
            bid = str(b.get("bucketId") or b.get("id") or "")
            window = str(b.get("window") or "").lower()
            frac_raw = b.get("remainingFraction")
            if frac_raw is None:
                frac_raw = b.get("remaining_fraction")
            if frac_raw is None:
                frac_raw = 1.0
            try:
                pct = round(float(frac_raw) * 100, 1)
            except (TypeError, ValueError):
                continue
            reset_time = b.get("resetTime") or b.get("reset_time")

            if "gemini" in dname.lower() or "gemini" in bid.lower():
                if ("5h" in bid.lower() or window == "5h") and quota_5h is None:
                    quota_5h = pct
                    reset_5h = reset_time
                elif ("week" in bid.lower() or "weekly" in bid.lower() or window == "weekly") and quota_weekly is None:
                    quota_weekly = pct
                    reset_weekly = reset_time

    return quota_5h, reset_5h, quota_weekly, reset_weekly


def _fetch_quota_via_agy_cli(auth: dict, cache_key: str) -> Optional[dict]:
    """Refresh OAuth token and fetch quota via agy.exe usage --json in an isolated temp home.

    Running in a temporary directory avoids SQLite/log lock contention with active agy ACP
    processes and captures the refreshed access_token in memory for fast subsequent HTTP polls.
    """
    import shutil

    agy_exe = _magpie_agy_exe()
    if not agy_exe.is_file():
        return None
    if not (auth.get("refresh_token") or auth.get("access_token")):
        return None

    tmp_dir = tempfile.mkdtemp(prefix="hermes-agy-quota-")
    try:
        tmp_path = Path(tmp_dir)
        cli_dir = tmp_path / ".gemini" / "antigravity-cli"
        cli_dir.mkdir(parents=True, exist_ok=True)
        tok_file = cli_dir / "antigravity-oauth-token"
        payload = {
            "token": {
                "access_token": auth.get("access_token", ""),
                "token_type": "Bearer",
                "refresh_token": auth.get("refresh_token", ""),
                "expiry": auth.get("expiry", ""),
            },
            "auth_method": str(auth.get("auth_method") or "consumer"),
            "id_token_email": auth.get("email", ""),
        }
        tok_file.write_text(json.dumps(payload), encoding="utf-8")

        env = os.environ.copy()
        env["USERPROFILE"] = str(tmp_path)
        env["HOME"] = str(tmp_path)
        env["AGY_CLI_DISABLE_AUTO_UPDATE"] = "1"
        # Force agy.exe composite_token_storage to use the isolated file token instead of Windows Credential Manager.
        env["SSH_CONNECTION"] = "127.0.0.1 1 127.0.0.1 22"
        proxy_url = _resolve_google_proxy_url()
        if proxy_url:
            env.setdefault("HTTP_PROXY", proxy_url)
            env.setdefault("HTTPS_PROXY", proxy_url)

        run_kwargs: dict[str, Any] = {
            "cwd": str(tmp_path),
            "env": env,
            "capture_output": True,
            "text": True,
            "timeout": 20,
            "encoding": "utf-8",
            "errors": "replace",
        }
        if os.name == "nt":
            run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

        proc = subprocess.run([str(agy_exe), "usage", "--json"], **run_kwargs)
        if proc.returncode != 0 or not proc.stdout:
            return None

        parsed_out = json.loads(proc.stdout)
        groups = ((parsed_out.get("command") or {}).get("data") or {}).get("groups")
        if not isinstance(groups, list):
            return None

        try:
            updated_obj = json.loads(tok_file.read_text(encoding="utf-8"))
            updated_tok = updated_obj.get("token") if isinstance(updated_obj, dict) else None
            if isinstance(updated_tok, dict) and updated_tok.get("access_token"):
                with _refreshed_token_lock:
                    _refreshed_tokens[cache_key] = {
                        "access_token": updated_tok["access_token"],
                        "expiry": updated_tok.get("expiry", ""),
                    }
        except Exception:
            pass

        return {"groups": groups}
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _token_cache_key(auth_path: Path, auth: dict) -> str:
    ident = str(auth.get("email") or auth_path).strip().lower()
    secret_hint = str(auth.get("refresh_token") or auth.get("access_token") or "")[:24]
    return f"{ident}|{secret_hint}"


def _fetch_single_google_quota(auth_path: Path, auth: dict) -> Optional[dict]:
    token = auth.get("access_token", "")
    expiry = auth.get("expiry", "")
    refresh_token = auth.get("refresh_token", "")
    project_id = auth.get("project_id", "aicode-consumers")
    email = auth.get("email", "")
    priority = auth.get("priority", 0)

    if not token and not refresh_token:
        return None

    cache_key = _token_cache_key(auth_path, auth)
    with _refreshed_token_lock:
        cached = _refreshed_tokens.get(cache_key)
    if cached and cached.get("access_token") and not _is_token_expired(cached.get("expiry")):
        disk_ts = _parse_expiry_ts(expiry) or 0.0
        cached_ts = _parse_expiry_ts(cached.get("expiry")) or 0.0
        if cached_ts >= disk_ts or _is_token_expired(expiry):
            token = cached["access_token"]
            expiry = cached.get("expiry", "")

    url = "https://daily-cloudcode-pa.googleapis.com/v1internal:retrieveUserQuotaSummary"
    payload = json.dumps({"project": project_id}).encode("utf-8")
    opener = _build_google_opener()

    def _call_api(bearer: str) -> Optional[dict]:
        import urllib.request

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {bearer}",
                "Content-Type": "application/json",
                "User-Agent": "antigravity/hub/2.8.1 windows/amd64",
            },
        )
        with opener.open(req, timeout=8) as res:
            if res.status != 200:
                return None
            return json.loads(res.read().decode("utf-8"))

    raw: Optional[dict] = None
    needs_refresh = (not token) or _is_token_expired(expiry)
    if not needs_refresh:
        try:
            raw = _call_api(token)
        except Exception as exc:
            if getattr(exc, "code", None) == 401:
                needs_refresh = True
            else:
                return None

    if raw is None and needs_refresh:
        refreshed = _refresh_google_access_token(auth, opener)
        if refreshed:
            with _refreshed_token_lock:
                _refreshed_tokens[cache_key] = {"access_token": refreshed, "expiry": ""}
            try:
                raw = _call_api(refreshed)
            except Exception:
                raw = None

        if raw is None and auth.get("_source_kind") in ("magpie_bridge", "keyring"):
            raw = _fetch_quota_via_agy_cli(auth, cache_key)

    if raw is None:
        return None

    quota_5h, reset_5h, quota_weekly, reset_weekly = _parse_quota_groups(raw.get("groups", []))

    is_pro = (auth.get("plan") == "pro") or (auth.get("is_pro") is True)
    return {
        "account": email,
        "email": email,
        "plan": "Google AI Pro" if is_pro else "Google AI",
        "priority": priority,
        "quota5h": quota_5h if quota_5h is not None else 100,
        "reset5h": reset_5h,
        "quotaWeekly": quota_weekly if quota_weekly is not None else 100,
        "resetWeekly": reset_weekly,
    }


def fetch_google_quota(force: bool = False) -> dict:
    """Fetch quota from Google's official endpoint via the local proxy (30s in-memory cache).

    Supports multi-account pools with concurrent querying and dynamic active-account routing detection.
    """
    global _cache_data, _cache_time

    now = time.time()
    with _cache_lock:
        if not force and _cache_data is not None and (now - _cache_time < CACHE_TTL):
            # Check if active account shifted
            active_email = _get_active_email()
            if not active_email and _cache_data.get("mode") == "magpie_bridge" and len(_cache_data.get("accounts", [])) > 1:
                bridge_items = _read_magpie_bridge_accounts()
                if bridge_items:
                    active_item = next((a for _, a in bridge_items if a.get("_is_session_active")), bridge_items[0][1])
                    active_email = active_item.get("email")
            if active_email and _cache_data.get("account") != active_email:
                accounts = _cache_data.get("accounts", [])
                target = next((a for a in accounts if a.get("account") == active_email), None)
                if target:
                    _cache_data["account"] = target["account"]
                    _cache_data["activeAccount"] = target["account"]
                    _cache_data["plan"] = target["plan"]
                    _cache_data["quota5h"] = target["quota5h"]
                    _cache_data["reset5h"] = target["reset5h"]
                    _cache_data["quotaWeekly"] = target["quotaWeekly"]
                    _cache_data["resetWeekly"] = target["resetWeekly"]
                    for a in accounts:
                        a["isActive"] = (a.get("account") == active_email)
            return _cache_data

    auth_items = get_auth_files()
    source_kind = "cpa"
    if not auth_items:
        bridge_items = _read_magpie_bridge_accounts()
        seen_emails = {str(a.get("email") or "").lower() for _, a in bridge_items if a.get("email")}
        if bridge_items:
            auth_items.extend(bridge_items)
            source_kind = "magpie_bridge"
        kr_auth = _read_windows_keyring_antigravity()
        if kr_auth:
            kr_email = str(kr_auth.get("email") or "").lower()
            if not kr_email or kr_email not in seen_emails:
                auth_items.append((Path("keyring://gemini:antigravity"), kr_auth))
                if source_kind == "cpa":
                    source_kind = "keyring"

    if not auth_items:
        magpie_status = check_magpie_usage()
        wb_status = check_workbuddy_status()
        plan_label = f"agy {magpie_status['agyVersion']}" if magpie_status.get("agyVersion") else "Magpie 托管"
        result = {
            "status": "ok",
            "mode": "magpie" if magpie_status["status"] == "online" else "gateway_only",
            "googleQuotaAvailable": False,
            "account": "Magpie (agy-bridge)" if magpie_status["status"] == "online" else "未配置 CPA",
            "activeAccount": "Magpie (agy-bridge)" if magpie_status["status"] == "online" else "未配置 CPA",
            "plan": plan_label,
            "quota5h": None,
            "reset5h": None,
            "quotaWeekly": None,
            "resetWeekly": None,
            "accounts": [],
            "accountsCount": 0,
            "source": "Magpie Antigravity 插件 (本地日志观测)",
            "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "updatedAtLocal": time.strftime("%H:%M:%S"),
            "magpie": magpie_status,
            "workbuddy": wb_status,
            "providers": [magpie_status, wb_status],
        }
        with _cache_lock:
            _cache_data = result
            _cache_time = now
        return result

    active_email = _get_active_email()
    if not active_email and source_kind in ("magpie_bridge", "keyring") and auth_items:
        active_item = next((a for _, a in auth_items if a.get("_is_session_active")), auth_items[0][1])
        active_email = active_item.get("email")

    parsed_accounts: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(4, len(auth_items))) as executor:
        futures = [executor.submit(_fetch_single_google_quota, p, a) for p, a in auth_items]
        for f in futures:
            try:
                acc = f.result()
                if acc:
                    parsed_accounts.append(acc)
            except Exception:
                pass

    if not parsed_accounts:
        # Google 拉取全失败（网络不可达 / token 过期 401 等）：降级而非整体失败。
        # WorkBuddy 积分是独立数据源，必须保持实时 —— 旧实现整端点退回磁盘缓存，
        # 导致 force 刷新后 WorkBuddy 积分永远钉在缓存快照（用户可见 bug）。
        wb_status = check_workbuddy_status()
        magpie_status = check_magpie_usage()
        providers_degraded = ([magpie_status] if magpie_status.get("status") == "online" else []) + [wb_status]
        degraded: dict[str, Any] = {
            "status": "degraded",
            "degraded": True,
            "degradedReason": "Google 官方配额接口拉取失败（OAuth 凭据已过期或网络代理不可达，可检查 Magpie agy-bridge / 本地代理）；Google 额度为磁盘缓存快照，WorkBuddy 积分为实时探测",
            "magpie": magpie_status,
            "workbuddy": wb_status,
            "providers": providers_degraded,
            "source": f"⚠️ 降级模式：Google 配额不可用 · WorkBuddy 实时 · {time.strftime('%H:%M:%S')}",
            "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "updatedAtLocal": time.strftime("%H:%M:%S"),
        }
        old = _stale_disk_cache()
        if old is not None:
            for k in ("account", "activeAccount", "plan", "quota5h", "reset5h", "quotaWeekly",
                      "resetWeekly", "accounts", "accountsCount"):
                if k in old:
                    degraded[k] = old[k]
        # 清掉内存缓存：降级期间每次轮询都重新实时探测，恢复后无缝回到正常路径
        with _cache_lock:
            _cache_data = None
            _cache_time = 0.0
        return degraded

    for acc in parsed_accounts:
        acc["isActive"] = (acc.get("account") == active_email)

    primary = next((a for a in parsed_accounts if a.get("isActive")), None)
    if not primary:
        parsed_accounts.sort(key=lambda a: (a.get("priority", 0), a.get("account", "")), reverse=True)
        primary = parsed_accounts[0]
        primary["isActive"] = True

    # Probe WorkBuddy & Magpie
    wb_status = check_workbuddy_status()
    magpie_status = check_magpie_usage()

    providers: list[dict[str, Any]] = []
    for acc in parsed_accounts:
        active_label = " (当前活跃)" if acc.get("isActive") else ""
        providers.append({
            "id": f"antigravity_{acc['account']}",
            "name": f"Google AI{active_label}",
            "plan": acc["plan"],
            "account": acc["account"],
            "status": "active" if acc.get("isActive") else "standby",
            "priority": acc["priority"],
            "windows": [
                {"label": "Gemini 5h 滚动额度", "remaining": acc["quota5h"], "reset": acc["reset5h"]},
                {"label": "Gemini 每周总配额", "remaining": acc["quotaWeekly"], "reset": acc["resetWeekly"]},
            ],
        })
    if magpie_status.get("status") == "online":
        providers.append(magpie_status)
    providers.append(wb_status)

    source_labels = {
        "magpie_bridge": "Google 官方直连 (Magpie 插件凭据)",
        "keyring": "Google 官方直连 (Windows 凭据库)",
        "cpa": "Google 官方直连 (EasyCLIProxyAPI)",
    }
    result: dict[str, Any] = {
        "status": "ok",
        "mode": source_kind,
        "googleQuotaAvailable": True,
        "account": primary["account"],
        "activeAccount": primary["account"],
        "plan": primary["plan"],
        "quota5h": primary["quota5h"],
        "reset5h": primary["reset5h"],
        "quotaWeekly": primary["quotaWeekly"],
        "resetWeekly": primary["resetWeekly"],
        "accounts": parsed_accounts,
        "accountsCount": len(parsed_accounts),
        "source": source_labels.get(source_kind, "Google 官方直连 (Hermes 内置)"),
        "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "updatedAtLocal": time.strftime("%H:%M:%S"),
        "magpie": magpie_status,
        "workbuddy": wb_status,
        "providers": providers,
    }

    with _cache_lock:
        _cache_data = result
        _cache_time = now

    try:
        cache = _cache_file()
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    return result


def format_quota_markdown(data: dict) -> str:
    """Render quota and gateway data into crisp, readable markdown for CLI and chat."""
    if "error" in data:
        return f"⚠️ **配额获取异常**: {data.get('error')}"

    sync = data.get("updatedAtLocal", "--")
    wb = data.get("workbuddy", {})
    wb_status = wb.get("statusLabel", "未启动")
    wb_note = wb.get("note", "")

    accounts = data.get("accounts")
    if not accounts:
        accounts = [{
            "account": data.get("account", "未知账号"),
            "plan": data.get("plan", "Google AI Pro"),
            "quota5h": data.get("quota5h", 100),
            "quotaWeekly": data.get("quotaWeekly", 100),
            "reset5h": data.get("reset5h", "--"),
            "resetWeekly": data.get("resetWeekly", "--"),
            "isActive": True,
        }]

    lines = [f"### 📊 模型配额与本地网关监控 (`{sync}`)\n"]

    if data.get("googleQuotaAvailable") is False:
        mp = data.get("magpie") or {}
        today = mp.get("today") or {}
        recent = mp.get("recent") or {}
        ver = f" `v{mp['agyVersion']}`" if mp.get("agyVersion") else ""
        lines.append(f"**Magpie (Antigravity 插件{ver})**")
        lines.append(f"- **状态**：`{mp.get('statusLabel', '未知')}` · *当前插件未暴露 5h/周剩余配额接口*")
        lines.append(
            f"- **今日用量**：`{today.get('calls', 0)}` 次调用 · "
            f"输入 `{(today.get('inputTokens') or 0):,}` · "
            f"缓存命中 `{(today.get('cacheReadTokens') or 0):,}` (`{today.get('cacheHitPercent', 0)}%`) · "
            f"输出 `{(today.get('outputTokens') or 0):,}` · "
            f"思考 `{(today.get('thinkingTokens') or 0):,}`"
        )
        if recent.get("model"):
            lines.append(
                f"- **最近请求**：`{recent['model']}`"
                + (f" · 上下文 `{(recent.get('contextTokens') or 0):,}`" if recent.get("contextTokens") else "")
                + (f" (`{recent['timeLocal']}`)" if recent.get("timeLocal") else "")
            )
    else:
        if data.get("degraded"):
            lines.append(f"> ⚠️ **降级模式**：{data.get('degradedReason', 'Google 配额不可用')}\n")
        lines.append(f"**{data.get('source') or 'Google AI (官方直连)'}**")

        for acc in accounts:
            active_badge = " `● 当前活跃`" if acc.get("isActive") else ""
            lines.append(f"- **账号**：`{acc['account']}` ({acc.get('plan', 'Google AI')}){active_badge}")
            lines.append(
                f"  - Gemini 5h: `{acc['quota5h']}%` *(重置: `{acc.get('reset5h') or '--'}`)* | 周配额: `{acc['quotaWeekly']}%` *(重置: `{acc.get('resetWeekly') or '--'}`)*"
            )

    lines.append("")
    lines.append("**WorkBuddy (workbuddy2api)**")
    lines.append(f"- **网关状态**：`{wb_status}` · `{wb_note}`")
    lines.append("- **本地端点**：`http://127.0.0.1:8787/v1`")

    rl = wb.get("rateLimit") or {}
    if rl:
        fb = rl.get("fallback")
        if fb:
            reason_str = f" · {fb.get('reason')}" if fb.get("reason") else ""
            lines.append(
                f"- ⚠️ **模型降级中**：请求 `{fb.get('requested')}` 上游未授权，"
                f"实际运行 `{fb.get('actual')}` *(已降级 {fb.get('count', 1)} 次{reason_str})*"
            )
        st = rl.get("state", "unknown")
        icon = {"limited": "🔴", "ok": "🟢", "expired": "🟡", "offline": "⚪"}.get(st, "⚪")
        obs = rl.get("observed") or {}
        rot = rl.get("rotation") or {}
        if rot:
            mode_label = {
                "failover": "故障自动避让 (failover)",
                "roundrobin": f"按请求轮询 (每 {rot.get('rotate_count', 1)} 次)",
                "off": "单账号固定 (off)",
            }.get(rot.get("mode"), rot.get("mode", "off"))
            acc_cnt = rot.get("accounts_count", 1)
            src_tag = "已热加载" if rot.get("config_source") == "hot" else "默认"
            soonest_tag = f" · `临期优先: {rot.get('soonest_expire_day')}`" if rot.get("soonest_expire_day") else ""
            lines.append(f"- **账号调度**：`{mode_label}` · `{acc_cnt} 个可用账号`{soonest_tag} *({src_tag})*")
        if st == "limited":
            bits = [f"{icon} **频率限制**：已触发（上游 code 6004）"]
            if rl.get("resetLocal"):
                bits.append(f"重置于 `{rl['resetLocal']}`")
            if rl.get("remainingSec") is not None:
                h, m2 = divmod(int(rl["remainingSec"]) // 60, 60)
                bits.append(f"剩余 `{h}h{m2}m`")
            lines.append("- " + " · ".join(bits))
        elif st == "expired":
            # 曾触发过 6004 且冷却时刻已过：服务可用，但额度刚被消耗过，值得提示
            bits = [f"{icon} **频率限制**：已恢复（冷却结束）"]
            if rl.get("resetLocal"):
                bits.append(f"重置于 `{rl['resetLocal']}`")
            lines.append("- " + " · ".join(bits))
        else:
            label = "正常" if st == "ok" else ("网关离线" if st == "offline" else "未知")
            lines.append(f"- {icon} **频率限制**：{label}")
        if rl.get("model"):
            lines.append(f"- **监控模型**：`{rl['model']}`")
        all_models = rl.get("allModels") or {}
        limited_others = [
            f"`{m}` (重置于 `{info.get('resetLocal')}`)"
            for m, info in all_models.items()
            if info.get("state") == "limited" and m != rl.get("model")
        ]
        if limited_others:
            lines.append(f"- ⚠️ **其他冷却中模型**：{', '.join(limited_others)}")
        nw = rl.get("nightWindow") or {}
        nf_models = nw.get("nightFreeModels") or ["hy4-preview"]
        cur_model = rl.get("model") or ""
        is_cur_nf = cur_model in nf_models or any(m in cur_model for m in ["hy4"])
        if rl.get("nightFree"):
            if is_cur_nf and cur_model:
                lines.append(f"- 🌙 **夜间限免**：当前模型 `{cur_model}` `限免中 (23:00–08:00)` · 调用不扣积分")
            else:
                nf_names = ", ".join(f"`{m}`" for m in nf_models[:3])
                lines.append(f"- 🌙 **夜间限免**：`指定模型限免中 (23:00–08:00)` · 仅 {nf_names} 等免积分，其他模型正常计费")
        elif rl.get("nightWindow"):
            if is_cur_nf and cur_model:
                lines.append(f"- ☀️ **时段计费**：当前模型 `{cur_model}` `白天按量计费` (夜间 23:00–08:00 免积分)")
            else:
                lines.append("- ☀️ **时段计费**：`白天按量计费` (夜间 23:00–08:00 指定模型免积分)")
        srv = rl.get("server") or {}
        if srv.get("protocols"):
            proto_str = "/".join(p.capitalize() for p in srv["protocols"])
            lines.append(f"- **协议网关**：`{proto_str}` (413保护: {srv.get('maxBodyMb', 16)}MB)")
        if obs:
            reqs_today = obs.get("reqsToday")
            tok_today = obs.get("tokensToday")
            if reqs_today is not None:
                lines.append(
                    f"- **今日用量**：`{reqs_today}` 次 / `{(tok_today or 0)/1e6:.2f}M` tokens"
                    + (f" · 429 次数 `{obs.get('err429_today', 0)}`" if obs.get("err429_today") else "")
                )
            lines.append(
                f"- **近 5h 用量**：`{obs.get('reqs5h', 0)}` 次 / `{(obs.get('tokens5h') or 0)/1e6:.2f}M` tokens"
                + (f" · 429 次数 `{obs.get('err429_5h', 0)}`" if obs.get("err429_5h") else "")
            )
            if obs.get("last429Local"):
                lines.append(f"- **最近一次 429**：`{obs['last429Local']}`")
        if rl.get("source"):
            lines.append(f"- *限制状态数据源：{rl['source']}*")

    usage = wb.get("usage")
    if wb.get("status") == "online" and usage:
        pct = usage.get("remainPercent", 0)
        paid = "付费版" if usage.get("isPaidUser") else "免费版"
        packages = usage.get("packages", [])
        pkg_lines = "\n".join(
            f"  - 包 `{p.get('code', '')[-8:]}`: `{_fmt_credits_exact(p.get('remain', 0))}`/`{_fmt_credits_exact(p.get('total', 0))}` {p.get('unit', 'credits')}"
            for p in packages
        )
        lines.append(f"- **当前账号**：`{usage.get('nickname', '—')}` ({paid})")
        lines.append(f"- **积分余量**：`{_fmt_credits_exact(usage.get('remain', 0))}` / `{_fmt_credits_exact(usage.get('total', 0))}` (`{pct}%`)")
        if pkg_lines:
            lines.append(f"- **积分包明细**：\n{pkg_lines}")
    elif wb.get("usageError"):
        lines.append(f"- **积分查询**: ⚠️ {wb.get('usageError')}")

    lines.append("\n*(输入 `/quota refresh` 可强制穿透刷新)*")
    return "\n".join(lines)


@router.get("/rate_limit")
def rate_limit():
    """WorkBuddy(8787) 上游频率限制状态与滚动用量观测（只读，不消耗配额）。"""
    return _workbuddy_rate_limit()


@router.get("/quota")
def quota(force: str = Query("", description="force=1 bypasses the 30s cache")):
    data = fetch_google_quota(force=force in ("1", "true", "yes"))
    if "error" in data:
        return JSONResponse(status_code=502, content=data)
    return data



def _read_current_chat_route() -> dict[str, Any]:
    """当前聊天模型真源：state.db.sessions 最新活跃一行（只读连接）。

    billing_provider 形如 custom:workbuddy-(127.0.0.1:8787) = "custom:" + provider名小写空格转横线。
    """
    out: dict[str, Any] = {"model": None, "provider": None, "session_id": None, "last_activity": None}
    db_path = _hermes_home() / "state.db"
    if not db_path.exists():
        out["error"] = "state.db not found"
        return out
    try:
        db = _sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        try:
            row = db.execute(
                "SELECT id, model, billing_provider, last_activity_at FROM sessions "
                "WHERE model IS NOT NULL ORDER BY last_activity_at DESC LIMIT 1"
            ).fetchone()
        finally:
            db.close()
        if row:
            out.update(session_id=row[0], model=row[1], provider=row[2], last_activity=row[3])
    except Exception as exc:
        out["error"] = str(exc)
    return out


@router.get("/health")
async def health():
    return {"status": "ok", "plugin": "token-stats"}
