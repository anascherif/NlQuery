#!/usr/bin/env python3
"""
NLQuery local setup (no Docker).

Creates the database, loads the sample data, creates the application and
read-only MySQL users from the values in .env, applies grants, then starts
the FastAPI backend.

Usage:
    python setup_local.py                 # prompts for the MySQL root password
    python setup_local.py --reload        # start the API with hot reload
    python setup_local.py --no-start      # set up the database only

The root password is read from MYSQL_ROOT_PASSWORD (environment or .env)
or prompted for. It is passed to the mysql client through the MYSQL_PWD
environment variable, never on the command line.
"""

from __future__ import annotations

import argparse
import getpass
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
SEED_FILE = BACKEND_DIR / "database" / "seed.sql"
GRANTS_FILE = BACKEND_DIR / "database" / "grants.sql"
ENV_FILE = ROOT_DIR / ".env"
ENV_EXAMPLE = ROOT_DIR / ".env.example"

WINDOWS_MYSQL_GLOBS = [
    r"C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe",
    r"C:\Program Files (x86)\MySQL\MySQL Server *\bin\mysql.exe",
]

_IDENTIFIER = re.compile(r"^[A-Za-z0-9_]{1,32}$")
_PLACEHOLDER = re.compile(r"^change-me", re.IGNORECASE)


# ── Output helpers (plain ASCII so legacy Windows consoles don't choke) ──

def step(n: int, msg: str) -> None:
    print(f"\n[{n}] {msg}")


def ok(msg: str) -> None:
    print(f"    OK    {msg}")


def warn(msg: str) -> None:
    print(f"    WARN  {msg}")


def fail(msg: str) -> NoReturn:
    print(f"    ERROR {msg}")
    sys.exit(1)


# ── .env handling ────────────────────────────────────────────

def read_env_file(path: Path) -> dict[str, str]:
    """Minimal KEY=VALUE parser (no dependencies needed before pip install)."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def point_env_at_localhost(path: Path) -> bool:
    """Replace a line that is exactly MYSQL_HOST=mysql. Touch nothing else."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    changed = False
    for i, line in enumerate(lines):
        if line.rstrip("\r\n") == "MYSQL_HOST=mysql":
            ending = line[len(line.rstrip("\r\n")):]
            lines[i] = "MYSQL_HOST=localhost" + ending
            changed = True
    if changed:
        path.write_text("".join(lines), encoding="utf-8")
    return changed


# ── MySQL client ─────────────────────────────────────────────

def find_mysql_client(explicit: str | None) -> str:
    if explicit:
        if Path(explicit).is_file() or shutil.which(explicit):
            return shutil.which(explicit) or explicit
        fail(f"mysql client not found at {explicit}")
    found = shutil.which("mysql")
    if found:
        return found
    if os.name == "nt":
        candidates = sorted(
            (p for pattern in WINDOWS_MYSQL_GLOBS for p in glob.glob(pattern)),
            reverse=True,
        )
        if candidates:
            return candidates[0]
    fail("mysql client not found. Install MySQL 8 or pass --mysql-bin /path/to/mysql")


class MySQL:
    def __init__(self, binary: str, host: str, port: int, root_password: str):
        self.binary = binary
        self.host = host
        self.port = port
        self.root_password = root_password

    def run(self, sql: str, database: str = "") -> tuple[bool, str]:
        args = [
            self.binary,
            "--protocol=TCP",
            "-h", self.host,
            "-P", str(self.port),
            "-u", "root",
            "--default-character-set=utf8mb4",
        ]
        if database:
            args.append(database)
        env = os.environ.copy()
        env["MYSQL_PWD"] = self.root_password
        try:
            result = subprocess.run(
                args,
                input=sql.encode("utf-8"),
                check=False,
                capture_output=True,
                timeout=300,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return False, "mysql client timed out"
        stderr = result.stderr.decode(errors="replace")
        # Drop the client's own "using a password" style warnings.
        stderr = "\n".join(
            line for line in stderr.splitlines() if not line.startswith("mysql: [Warning]")
        ).strip()
        return result.returncode == 0, stderr


def sql_string(value: str) -> str:
    """Quote a value as a MySQL single-quoted string literal."""
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def require_identifier(name: str, label: str) -> str:
    if not _IDENTIFIER.match(name):
        fail(f"{label} must be 1-32 letters, digits or underscores (got {name!r})")
    return name


def require_secret(values: dict[str, str], key: str) -> str:
    value = values.get(key, "")
    if not value or _PLACEHOLDER.match(value):
        fail(f"{key} is empty or still a change-me placeholder in .env")
    return value


# ── Main ─────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="NLQuery local setup (no Docker)")
    parser.add_argument("--mysql-bin", help="Path to the mysql client (auto-detected by default)")
    parser.add_argument("--host", default="127.0.0.1", help="MySQL host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, help="MySQL port (default: MYSQL_PORT from .env or 3306)")
    parser.add_argument(
        "--mysql-root-password",
        help=argparse.SUPPRESS,  # deprecated: visible in the process list
    )
    parser.add_argument("--skip-seed", action="store_true", help="Do not reload seed.sql")
    parser.add_argument("--no-start", action="store_true", help="Set up the database and exit")
    parser.add_argument("--reload", action="store_true", help="Start uvicorn with --reload")
    parser.add_argument("--api-host", default="127.0.0.1", help="Address the API binds to")
    parser.add_argument("--api-port", type=int, default=8000, help="Port the API listens on")
    args = parser.parse_args()

    print("NLQuery local setup")
    print("=" * 40)

    # 1. Configuration
    step(1, "Reading configuration...")
    if not ENV_FILE.exists():
        if ENV_EXAMPLE.exists():
            shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
            print(f"    Created {ENV_FILE.name} from {ENV_EXAMPLE.name}.")
        fail("Fill in the change-me values in .env, then run this script again.")
    env_values = read_env_file(ENV_FILE)

    database = require_identifier(env_values.get("MYSQL_DATABASE", "nlquery"), "MYSQL_DATABASE")
    app_user = require_identifier(env_values.get("MYSQL_USER", "nlquery_app"), "MYSQL_USER")
    ro_user = require_identifier(
        env_values.get("MYSQL_READONLY_USER", "nlquery_readonly"), "MYSQL_READONLY_USER"
    )
    if ro_user == app_user:
        fail("MYSQL_READONLY_USER must be different from MYSQL_USER")
    app_password = require_secret(env_values, "MYSQL_PASSWORD")
    ro_password = require_secret(env_values, "MYSQL_READONLY_PASSWORD")
    port = args.port or int(env_values.get("MYSQL_PORT", "3306") or 3306)

    if args.mysql_root_password:
        warn("--mysql-root-password is visible to other local users; prefer the prompt or .env")
    root_password = (
        os.environ.get("MYSQL_ROOT_PASSWORD")
        or (
            env_values.get("MYSQL_ROOT_PASSWORD", "")
            if not _PLACEHOLDER.match(env_values.get("MYSQL_ROOT_PASSWORD", ""))
            else ""
        )
        or args.mysql_root_password
        or getpass.getpass("    MySQL root password: ")
    )
    ok(f"database={database} app_user={app_user} readonly_user={ro_user}")

    mysql = MySQL(find_mysql_client(args.mysql_bin), args.host, port, root_password)
    ok(f"mysql client: {mysql.binary}")

    # 2. Connectivity
    step(2, f"Connecting to MySQL at {args.host}:{port}...")
    success, err = mysql.run("SELECT 1;")
    if not success:
        fail(f"Cannot connect as root: {err or 'unknown error'}")
    ok("connected")

    # 3. Schema and sample data
    if args.skip_seed:
        step(3, "Skipping seed data (--skip-seed)")
    else:
        step(3, "Creating database and loading sample data...")
        if not SEED_FILE.exists():
            fail(f"seed file not found: {SEED_FILE}")
        success, err = mysql.run(SEED_FILE.read_text(encoding="utf-8"))
        if not success:
            fail(f"seed failed: {err}")
        ok("sample data loaded")

    # 4. Users
    step(4, "Creating MySQL users...")
    users_sql = f"""
CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '{app_user}'@'%' IDENTIFIED BY {sql_string(app_password)};
ALTER USER '{app_user}'@'%' IDENTIFIED BY {sql_string(app_password)};
GRANT ALL PRIVILEGES ON `{database}`.* TO '{app_user}'@'%';
CREATE USER IF NOT EXISTS '{ro_user}'@'%' IDENTIFIED BY {sql_string(ro_password)};
ALTER USER '{ro_user}'@'%' IDENTIFIED BY {sql_string(ro_password)};
CREATE ROLE IF NOT EXISTS 'nlquery_reader';
GRANT 'nlquery_reader' TO '{ro_user}'@'%';
SET DEFAULT ROLE 'nlquery_reader' TO '{ro_user}'@'%';
"""
    success, err = mysql.run(users_sql)
    if not success:
        fail(f"could not create users: {err}")
    ok(f"'{app_user}' (full access to {database}) and '{ro_user}' are ready")

    # 5. Read-only grants
    step(5, "Applying read-only grants...")
    if GRANTS_FILE.exists():
        success, err = mysql.run(GRANTS_FILE.read_text(encoding="utf-8"))
        if not success:
            fail(f"grants failed: {err}")
        ok(f"applied {GRANTS_FILE.relative_to(ROOT_DIR)}")
    else:
        fail(f"{GRANTS_FILE} not found; refusing to grant broad SELECT access")

    # 6. .env host
    step(6, "Checking .env...")
    if point_env_at_localhost(ENV_FILE):
        ok("MYSQL_HOST=mysql changed to MYSQL_HOST=localhost")
    else:
        ok("MYSQL_HOST left unchanged")
    if not env_values.get("ENCRYPTION_KEY"):
        warn("ENCRYPTION_KEY is empty. Generate one with `make keygen` and add it to .env")

    if args.no_start:
        print("\nSetup complete.")
        return

    # 7. API
    step(7, f"Starting FastAPI on http://{args.api_host}:{args.api_port} (Ctrl+C to stop)")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env.pop("MYSQL_ROOT_PASSWORD", None)  # the API never needs root
    command = [
        sys.executable, "-m", "uvicorn", "main:app",
        "--host", args.api_host,
        "--port", str(args.api_port),
    ]
    if args.reload:
        command.append("--reload")
    try:
        subprocess.run(command, cwd=BACKEND_DIR, env=env, check=False)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
