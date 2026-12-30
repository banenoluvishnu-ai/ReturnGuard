"""Start the local ReturnGuard demo with python run.py."""

import argparse
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
WEB = ROOT / "web"
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def call(args, cwd=ROOT):
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def prepare():
    path = ROOT / ".env"
    if not path.exists():
        path.write_text("RG_SECRET=" + secrets.token_hex(32) + "\n", encoding="utf8")
    if not PY.exists():
        call([sys.executable, "-m", "venv", VENV])
    npm = shutil.which("npm")
    if not npm or not shutil.which("node"):
        raise SystemExit(
            "Install Node.js 22 or 24 LTS with npm and reopen the terminal."
        )
    version = int(
        subprocess.check_output(["node", "-p", "process.versions.node.split('.')[0]"])
    )
    if version < 22:
        raise SystemExit("Please install Node.js 22 or 24 LTS.")

    def changed(inputs, marker, command):
        digest = hashlib.sha256(
            b"".join(p.read_bytes() for p in sorted(inputs))
        ).hexdigest()
        if not marker.is_file() or marker.read_text() != digest:
            command()
            marker.write_text(digest)

    changed(
        [ROOT / "requirements.txt"],
        VENV / "requirements.stamp",
        lambda: call([PY, "-m", "pip", "install", "-r", "requirements.txt"]),
    )
    changed(
        [WEB / "package-lock.json"],
        WEB / "node_modules" / "rg.stamp",
        lambda: call([npm, "ci"], WEB),
    )
    for line in path.read_text(encoding="utf8").splitlines():
        if line.startswith(("RG_SECRET=", "WEB_ORIGIN=", "API_BASE=", "WS_URL=")):
            k, v = line.split("=", 1)
            os.environ[k] = v.strip().strip('"')
    if len(os.environ.get("RG_SECRET", "")) < 32:
        raise SystemExit(
            "Missing RG_SECRET in .env. Use a random string of 32+ characters."
        )
    changed(
        [p for p in (WEB / "app").rglob("*") if p.is_file()]
        + [WEB / n for n in ["package-lock.json", "auth.js", "next.config.mjs"]],
        WEB / ".next" / "rg.stamp",
        lambda: call([npm, "run", "build"], WEB),
    )


def start():
    prepare()
    procs = []
    try:
        procs.append(
            subprocess.Popen(
                [
                    PY,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ]
            )
        )
        procs.append(
            subprocess.Popen(
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "start",
                    "-H",
                    "127.0.0.1",
                    "-p",
                    "3000",
                ],
                cwd=WEB,
            )
        )
        launched = False
        print(
            "Opening http://localhost:3000 when ready. Keep this terminal open. Press Ctrl+C to stop.",
            flush=True,
        )
        while all(p.poll() is None for p in procs):
            if not launched:
                try:
                    for url in [
                        "http://127.0.0.1:8000/health",
                        "http://localhost:3000",
                    ]:
                        with urlopen(url, timeout=3) as response:
                            if response.status != 200:
                                raise OSError()
                    launched = True
                    if not os.getenv("NO_BROWSER"):
                        webbrowser.open("http://localhost:3000")
                except OSError:
                    pass
            time.sleep(1)
        raise SystemExit(
            "A service stopped. Check the terminal output and make sure ports 3000 and 8000 are available."
        )
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stack", action="store_true", help="Start Docker Compose")
    parser.add_argument(
        "--stop", action="store_true", help="Stop Compose, keeping the data"
    )
    parser.add_argument(
        "--prepare-stack",
        action="store_true",
        help="Generate local Docker configuration only",
    )
    a = parser.parse_args()
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    if a.stack or a.stop or a.prepare_stack:
        from scripts.bootstrap import configure

        configure()
        if not a.prepare_stack:
            call(
                ["docker", "compose", "--env-file", ".stack.env"]
                + (["down"] if a.stop else ["up", "--build"])
            )
    else:
        start()
