"""Build steps for the Django backend on Vercel."""

import os
import subprocess
import sys


def run_manage(command, *args, env):
    subprocess.run([sys.executable, "manage.py", command, *args], check=True, env=env)


def main():
    env = os.environ.copy()
    migration_url = env.get("DATABASE_URL_UNPOOLED") or env.get("DATABASE_URL")
    if migration_url:
        env["DATABASE_URL"] = migration_url

    run_manage("migrate", "--no-input", env=env)
    run_manage("collectstatic", "--no-input", env=env)
    run_manage("create_admin_from_env", env=env)


if __name__ == "__main__":
    main()
