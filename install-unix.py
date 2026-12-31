"""Install or remove an hourly user-level schedule on macOS or Linux."""
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
TAG = hashlib.sha256(str(ROOT).encode()).hexdigest()[:12]
LABEL = "local.codex-usage." + TAG

def run(*args, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, **kwargs)

def macos(remove):
    directory = Path.home() / "Library" / "LaunchAgents"
    path = directory / (LABEL + ".plist")
    target = f"gui/{os.getuid()}"
    if path.exists():
        run("launchctl", "bootout", target, str(path))
    if remove:
        if path.exists():
            path.unlink()
        return
    directory.mkdir(parents=True, exist_ok=True)
    data = {"Label": LABEL, "ProgramArguments": [sys.executable, str(ROOT / "collect.py")],
            "WorkingDirectory": str(ROOT), "RunAtLoad": True, "StartInterval": 3600,
            "StandardOutPath": os.devnull, "StandardErrorPath": os.devnull}
    with path.open("wb") as f:
        plistlib.dump(data, f)
    result = run("launchctl", "bootstrap", target, str(path))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "launchctl bootstrap failed")

def linux(remove):
    result = run("crontab", "-l")
    if result.returncode and "no crontab" not in result.stderr.lower():
        raise RuntimeError(result.stderr.strip() or "Cannot read crontab")
    lines = result.stdout.splitlines()
    start, end = "# BEGIN " + LABEL, "# END " + LABEL
    cleaned, inside = [], False
    for line in lines:
        if line == start:
            inside = True
        elif line == end and inside:
            inside = False
        elif not inside:
            cleaned.append(line)
    if inside:
        raise RuntimeError("Incomplete managed crontab block; edit it manually first.")
    if not remove:
        command = " ".join(shlex.quote(x) for x in (sys.executable, str(ROOT / "collect.py")))
        command = command.replace("%", "\\%")
        cleaned += [start, "@hourly " + command + " >/dev/null 2>&1", end]
    result = run("crontab", "-", input="\n".join(cleaned) + "\n")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Cannot install crontab")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    if not args.remove and not (ROOT / "settings.json").exists():
        raise RuntimeError("Run collect.py --bind-latest before installing.")
    if sys.platform == "darwin":
        macos(args.remove)
    elif sys.platform.startswith("linux"):
        linux(args.remove)
    else:
        raise RuntimeError("Use setup.ps1 on Windows.")
    print(("Removed " if args.remove else "Installed ") + LABEL)

if __name__ == "__main__":
    main()
