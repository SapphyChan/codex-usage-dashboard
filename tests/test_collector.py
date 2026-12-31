import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ID_A = "11111111-1111-1111-1111-111111111111"
ID_B = "22222222-2222-2222-2222-222222222222"

def event(kind, payload, stamp="2026-01-15T12:00:00Z"):
    return json.dumps({"timestamp": stamp, "type": kind, "payload": payload}) + "\n"

def tokens(inp, cached, out, reasoning):
    return {"input_tokens": inp, "cached_input_tokens": cached, "output_tokens": out,
            "reasoning_output_tokens": reasoning, "total_tokens": inp + out}

def count(total, last=None):
    return event("event_msg", {"type": "token_count", "info": {
        "total_token_usage": total, "last_token_usage": last or total}})

def meta(account):
    return event("session_meta", {"creator_account_id": account})

def model(name):
    return event("turn_context", {"model": name})

class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.app = self.root / "app"
        self.app.mkdir()
        for name in ("collect.py", "template.html"):
            shutil.copy(ROOT / name, self.app / name)
        self.home = self.root / "codex"
        self.sessions = self.home / "sessions"
        self.sessions.mkdir(parents=True)
        self.env = dict(os.environ, CODEX_HOME=str(self.home), PYTHONUTF8="1")

    def log(self, ident, content):
        p = self.sessions / ("rollout-" + ident + ".jsonl")
        p.write_text(content, encoding="utf-8")
        return p

    def collect(self, *args):
        subprocess.run([sys.executable, str(self.app / "collect.py"), *args],
                       env=self.env, check=True, capture_output=True, text=True, encoding="utf-8")
        html = (self.app / "index.html").read_text(encoding="utf-8")
        payload = html.split('<script id="usageData" type="application/json">', 1)[1].split("</script>", 1)[0]
        return json.loads(payload), html

    def test_deltas_switches_and_partial_append(self):
        first = tokens(100, 60, 10, 3)
        last = tokens(30, 20, 5, 1)
        total = tokens(130, 80, 15, 4)
        p = self.log(ID_A, meta("account-a") + model("model-a") + count(first)
                     + count(first) + model("model-b") + count(total, last) + '{"partial":')
        data, _ = self.collect("--bind-latest")
        self.assertEqual(sum(r["total"] for r in data["rows"]), 145)
        self.assertEqual({r["model"] for r in data["rows"]}, {"model-a", "model-b"})
        with p.open("a", encoding="utf-8") as f:
            f.write("true}\n")
        again, _ = self.collect()
        self.assertEqual(data["rows"], again["rows"])

    def test_account_isolation_and_retained_history(self):
        a = self.log(ID_A, meta("account-a") + model("a</script>") + count(tokens(50, 20, 5, 1)))
        self.collect("--bind-session", ID_A)
        self.log(ID_B, meta("account-b") + model("other") + count(tokens(900, 0, 10, 0)))
        a.unlink()
        data, html = self.collect()
        self.assertEqual(sum(r["total"] for r in data["rows"]), 55)
        self.assertEqual(data["rows"][0]["model"], "a</script>")
        self.assertIn(r"\u003c/script>", html)
        self.assertNotIn('"model":"other"', html)

if __name__ == "__main__":
    unittest.main()
