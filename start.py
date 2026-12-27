"""Run the whole project with one command:  python start.py

The first run installs everything into this folder and adds the sample documents.
Needs Python 3.12 or newer and Node 22 or newer. Everything else is automatic.
"""

import getpass
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PORT = os.getenv("PORT", "8000")


def run(*command, cwd: Path) -> None:
    if subprocess.run([str(c) for c in command], cwd=cwd).returncode:
        sys.exit("\nThat step failed. The message above says why.")


def when_changed(name: str, files: list[Path], action, force: bool = False) -> None:
    """Run the action only if one of the files is different from the last successful run."""
    digest = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(files))).hexdigest()
    stamp = VENV / f"{name}.stamp"
    if force or not stamp.exists() or stamp.read_text() != digest:
        action()
        stamp.write_text(digest)


def create_settings() -> None:
    key = ""
    if sys.stdin.isatty():
        print("Hashia needs a free Gemini key for real answers: https://aistudio.google.com")
        print("It is saved in the .env file on this computer, which Git ignores.")
        key = getpass.getpass("Paste the key (hidden), or press Enter for offline mode: ").strip()
    password = secrets.token_urlsafe(12)
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    text = text.replace("GEMINI_API_KEY=", f"GEMINI_API_KEY={key}", 1)
    text = text.replace("ADMIN_TOKEN=", f"ADMIN_TOKEN={password}", 1)
    (ROOT / ".env").write_text(text, encoding="utf-8")
    print("Created .env. It also holds the password for adding documents on the website.")


def install_python_packages() -> None:
    print("Installing Python packages...")
    pip = [PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    run(*pip, "-r", "requirements-local.txt", cwd=BACKEND)


def build_website() -> None:
    print("Building the website...")
    npm = shutil.which("npm")
    run(npm, "ci", "--no-fund", "--no-audit", "--loglevel=error", cwd=FRONTEND)
    run(npm, "run", "build", "--silent", "--", "--logLevel=warn", cwd=FRONTEND)


def open_browser() -> None:
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=2)
            webbrowser.open(f"http://localhost:{PORT}")
            return
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)


def main() -> None:
    if sys.version_info < (3, 12):  # noqa: UP036
        sys.exit("This needs Python 3.12 or newer: https://www.python.org/downloads/")
    if not shutil.which("npm"):
        sys.exit("This needs Node.js 22 or newer: https://nodejs.org")

    if not (ROOT / ".env").exists():
        create_settings()

    if not PYTHON.exists():
        print("Creating a Python environment...")
        run(sys.executable, "-m", "venv", VENV, cwd=BACKEND)
    when_changed("python", list(BACKEND.glob("requirements*.txt")), install_python_packages)

    website = [f for f in (FRONTEND / "src").rglob("*") if f.is_file()]
    website += [FRONTEND / "index.html", FRONTEND / "package-lock.json"]
    when_changed("website", website, build_website, force=not (FRONTEND / "dist").is_dir())

    print("Adding the sample documents...")
    ingest = [str(PYTHON), "-m", "app.ingest", str(ROOT / "samples")]
    if subprocess.run(ingest, cwd=BACKEND).returncode:
        print("Not every document could be added. Run this again to retry.")

    print(f"\nOpen http://localhost:{PORT}   (press Ctrl+C to stop)\n")
    threading.Thread(target=open_browser, daemon=True).start()
    try:
        command = [PYTHON, "-m", "uvicorn", "app.main:app", "--port", PORT]
        sys.exit(subprocess.run([str(c) for c in command], cwd=BACKEND).returncode)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
