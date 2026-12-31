"""Build an offline Codex usage dashboard from local rollout metadata."""
import argparse
from contextlib import contextmanager
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import traceback

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
CONFIG = HERE / "settings.json"
CACHE = HERE / ".usage-cache.json"
FIELDS = ("input", "cached", "output", "reasoning", "total")
UUID = re.compile(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$", re.I)

def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

def write_atomic(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)

@contextmanager
def collector_lock():
    """Prevent scheduled and manual runs from writing the cache concurrently."""
    with (HERE / ".collector.lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            if f.seek(0, os.SEEK_END) == 0:
                f.write(b"0")
                f.flush()
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                yield False
                return
        else:
            import fcntl
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
        # Closing the file releases the operating-system lock.
        yield True

def digest(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()

def files():
    found = {}
    for root in (HOME / "sessions", HOME / "archived_sessions"):
        for p in root.rglob("*.jsonl"):
            m = UUID.search(p.name)
            if m:
                key = m.group(1).lower()
                if key not in found or p.stat().st_size > found[key].stat().st_size:
                    found[key] = p
    return found

def account_of(path):
    with path.open("rb") as f:
        for _ in range(30):
            line = f.readline()
            if not line:
                break
            try:
                o = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if o.get("type") == "session_meta":
                value = o.get("payload", {}).get("creator_account_id")
                return digest(value) if value else None
    return None

def usage(u):
    return dict(zip(FIELDS, (int(u.get(k) or 0) for k in (
        "input_tokens", "cached_input_tokens", "output_tokens",
        "reasoning_output_tokens", "total_tokens"))))

def local_day(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone().date().isoformat()

def scan(path, old):
    stat = path.stat()
    with path.open("rb") as f:
        head = digest(f.read(4096).hex())
    if old and (old.get("head") != head or stat.st_size < old.get("offset", 0)
                or (stat.st_size == old.get("size") and stat.st_mtime_ns != old.get("mtime"))):
        old = None
    if old and old.get("size") == stat.st_size and old.get("mtime") == stat.st_mtime_ns:
        return old
    state = old or {"offset": 0, "model": None, "prev": None, "rows": {}, "warnings": 0}
    with path.open("rb") as f:
        f.seek(state["offset"])
        while True:
            line = f.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                break
            state["offset"] = f.tell()
            if b'"turn_context"' not in line and b'"token_count"' not in line:
                continue
            try:
                o = json.loads(line)
                p = o.get("payload") or {}
                if o.get("type") == "turn_context":
                    state["model"] = p.get("model") or None
                    continue
                if o.get("type") != "event_msg" or p.get("type") != "token_count":
                    continue
                info = p.get("info") or {}
                if not info.get("total_token_usage"):
                    continue
                cur = usage(info["total_token_usage"])
                prev = state["prev"]
                if prev is not None and cur["total"] == prev["total"]:
                    continue
                if prev is None or cur["total"] < prev["total"]:
                    delta = cur.copy()
                else:
                    delta = {k: cur[k] - prev[k] for k in FIELDS}
                last = usage(info.get("last_token_usage") or {})
                if any(v < 0 for v in delta.values()) or (last["total"] and delta != last):
                    state["warnings"] += 1
                    if last["total"]:
                        delta = last
                state["prev"] = cur
                if delta["total"] <= 0:
                    continue
                day = local_day(o["timestamp"])
                model = state["model"] or "未标注模型"
                row = state["rows"].setdefault(day, {}).setdefault(model, {k: 0 for k in FIELDS})
                for k in FIELDS:
                    row[k] += delta[k]
            except (ValueError, KeyError, TypeError, UnicodeError):
                state["warnings"] += 1
    state.update(head=head, size=stat.st_size, mtime=stat.st_mtime_ns)
    return state

def main():
    global HOME
    ap = argparse.ArgumentParser()
    binding = ap.add_mutually_exclusive_group()
    binding.add_argument("--bind-session", help="Bind to the account ID recorded in this local session UUID")
    binding.add_argument("--bind-latest", action="store_true", help="Bind to the newest local session with an account ID")
    args = ap.parse_args()
    saved = read_json(CONFIG, {})
    if not os.environ.get("CODEX_HOME") and saved.get("codex_home"):
        HOME = Path(saved["codex_home"]).expanduser()
    else:
        HOME = HOME.expanduser()
    current = files()
    if args.bind_latest:
        for p in sorted(current.values(), key=lambda x: x.stat().st_mtime_ns, reverse=True):
            account = account_of(p)
            if account:
                write_atomic(CONFIG, json.dumps({"account_hash": account, "codex_home": str(HOME.resolve())}, indent=2))
                break
        else:
            raise RuntimeError("未找到包含账户信息的本机 Codex 会话。请先在此设备使用 Codex。")
    if args.bind_session:
        p = current.get(args.bind_session.lower())
        account = account_of(p) if p else None
        if not account:
            raise RuntimeError("无法从指定会话识别账户")
        write_atomic(CONFIG, json.dumps({"account_hash": account, "codex_home": str(HOME.resolve())}, indent=2))
    config = read_json(CONFIG, {})
    account = config.get("account_hash")
    if not account:
        raise RuntimeError("缺少账户绑定，请先使用 --bind-session 会话 UUID")
    now = dt.datetime.now().astimezone()
    zone = str(now.tzinfo) + str(now.utcoffset())
    cache = read_json(CACHE, {"version": 1, "files": {}})
    if cache.get("zone") != zone or cache.get("account") != account:
        cache = {"version": 1, "files": {}}
    cache.update(zone=zone, account=account)
    errors = []
    for key, p in current.items():
        try:
            if account_of(p) != account:
                continue
            cache["files"][key] = scan(p, cache["files"].get(key))
        except (OSError, ValueError) as e:
            errors.append(p.name + ": " + type(e).__name__)
    rows = {}
    warnings = 0
    for state in cache["files"].values():
        warnings += state.get("warnings", 0)
        for day, models in state["rows"].items():
            for model, counts in models.items():
                row = rows.setdefault((day, model), {"day": day, "model": model, "sessions": 0, **{k: 0 for k in FIELDS}})
                row["sessions"] += 1
                for k in FIELDS:
                    row[k] += counts[k]
    data = {"updated": now.isoformat(timespec="seconds"), "today": now.date().isoformat(),
            "zone": zone, "warnings": warnings, "errors": len(errors),
            "rows": sorted(rows.values(), key=lambda r: (r["day"], r["model"]))}
    template = (HERE / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    write_atomic(CACHE, json.dumps(cache, ensure_ascii=False, separators=(",", ":")))
    write_atomic(HERE / "index.html", template.replace("__USAGE_DATA__", payload))
    write_atomic(HERE / "status.txt", f"更新成功 {now.isoformat()}；{len(rows)} 条日/模型记录；读取错误 {len(errors)}；计数警告 {warnings}\n" + "\n".join(errors))
    print(f"更新完成：{len(rows)} 条日/模型记录")

if __name__ == "__main__":
    try:
        with collector_lock() as acquired:
            if acquired:
                main()
    except Exception:
        write_atomic(HERE / "status.txt", dt.datetime.now().isoformat() + "\n" + traceback.format_exc())
        sys.exit(1)
