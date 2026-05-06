#!/usr/bin/env python3
"""
NLQuery Local Setup Script (no Docker)

Sets up the database and starts the FastAPI backend.
Run: python setup_local.py --mysql-root-password YOUR_MYSQL_ROOT_PASSWORD
"""

import argparse
import os
import subprocess
import sys

MYSQL_BIN = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
SEED_FILE = r"backend\database\seed.sql"


def run_mysql(cmd: str, password: str, database: str = "") -> bool:
    """Run a MySQL command."""
    args = [MYSQL_BIN, "-u", "root", f"-p{password}"]
    if database:
        args += [database]
    result = subprocess.run(
        args,
        input=cmd.encode(),
        capture_output=True,
        timeout=60,
    )
    if result.returncode != 0:
        err = result.stderr.decode()
        if "Warning" not in err or result.returncode != 0:
            print(f"  ERROR: {err}")
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description="NLQuery Local Setup")
    parser.add_argument("--mysql-root-password", required=True, help="MySQL root password")
    args = parser.parse_args()

    root_pw = args.mysql_root_password
    print("🔧 NLQuery Local Setup")
    print("=" * 40)

    # Test connection
    print("\n1. Testing MySQL connection...")
    if not run_mysql("SELECT 1;", root_pw):
        print("  ❌ Cannot connect. Check your MySQL root password.")
        sys.exit(1)
    print("  ✅ Connected to MySQL")

    # Run seed SQL
    print("\n2. Creating database and seeding data...")
    with open(SEED_FILE, encoding="utf-8") as f:
        seed_sql = f.read()
    if not run_mysql(seed_sql, root_pw):
        print("  ⚠️  Seed may have already run (table already exists), continuing...")
    else:
        print("  ✅ Database seeded (500 customers, 100 products, 2000 orders)")

    # Update .env with localhost
    print("\n3. Checking .env configuration...")
    env_path = ".env"
    with open(env_path) as f:
        content = f.read()
    if "MYSQL_HOST=mysql" in content:
        content = content.replace("MYSQL_HOST=mysql", "MYSQL_HOST=localhost")
        with open(env_path, "w") as f:
            f.write(content)
        print("  ✅ Updated MYSQL_HOST to localhost")
    else:
        print("  ✅ MYSQL_HOST already set correctly")

    print("\n4. Starting FastAPI backend...")
    print("   (Press Ctrl+C to stop)\n")
    os.chdir("backend")

    # Add backend to Python path
    env = os.environ.copy()
    env["PYTHONPATH"] = "."

    subprocess.run(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"],
        env=env,
    )


if __name__ == "__main__":
    main()
