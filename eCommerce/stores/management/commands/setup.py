"""One time interactive project bootstrap utility.

Writes initial ``.env`` values, validates DB connectivity, runs migrations
and can optionally create an admin plus init auth groups. Supports MySQL
or SQLite. Designed for first run convenience only.
"""

from __future__ import annotations
import os
import sys
import shutil
import getpass
import subprocess
from pathlib import Path
from typing import Dict, Optional
from django.core.management.base import BaseCommand


# env helpers
def read_env(path: Path) -> Dict[str, str]:
    data: Dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            data[k.strip()] = v
    return data


def write_env(path: Path, mapping: Dict[str, str]) -> None:
    existing = read_env(path)
    existing.update({k: v for k, v in mapping.items() if v is not None})
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for k in sorted(existing.keys()):
            f.write(f"{k}={existing[k]}\n")
    shutil.move(tmp, path)


def run_manage(
    args: list[str],
    project_root: Path,
    extra_env: Optional[Dict[str, str]] = None,
) -> None:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    cmd = [sys.executable, str(project_root / "manage.py"), *args]
    proc = subprocess.run(cmd, cwd=str(project_root), env=env)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def prompt(
    msg: str, default: Optional[str] = None, secret: bool = False
) -> str:
    label = f"{msg}{f' [{default}]' if default else ''}: "
    if secret:
        import getpass as gp

        val = gp.getpass(label)
    else:
        val = input(label).strip()
    return val or (default or "")


# ---------- DB test (MySQL/MariaDB only) ----------
def test_mysql(
    host: str, port: str, name: str, user: str, password: str
) -> None:
    try:
        try:
            import pymysql as mysql

            conn = mysql.connect(
                host=host,
                port=int(port),
                db=name,
                user=user,
                passwd=password,
                connect_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("SELECT 1;")
            cur.fetchone()
            cur.close()
            conn.close()
            return
        except ImportError:
            import MySQLdb  # type: ignore

            conn = MySQLdb.connect(
                host=host,
                port=int(port),
                db=name,
                user=user,
                passwd=password,
                connect_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("SELECT 1;")
            cur.fetchone()
            cur.close()
            conn.close()
            return
    except Exception as e:
        raise RuntimeError(f"MySQL/MariaDB connection failed: {e}")


def _csv(s: str) -> str:
    # normalize comma/whitespace separated input to "a,b,c" (no spaces)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    return ",".join(parts)


class Command(BaseCommand):
    help = (
        "Interactive first run setup: write .env, test DB, migrate, "
        "optionally create admin then run init_groups."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--non-interactive",
            action="store_true",
            help="No prompts; use flags/defaults.",
        )
        parser.add_argument(
            "--db", choices=["mysql", "sqlite"], help="Database engine."
        )
        # MySQL flags
        parser.add_argument("--db-host")
        parser.add_argument("--db-port")
        parser.add_argument("--db-name")
        parser.add_argument("--db-user")
        parser.add_argument("--db-password")
        # SQLite
        parser.add_argument("--sqlite-path")
        # Secrets
        parser.add_argument("--secret-key")
        parser.add_argument("--no-generate-secret", action="store_true")
        # X defaults
        parser.add_argument("--x-consumer-key")
        parser.add_argument("--x-consumer-secret")
        # Admin
        parser.add_argument("--create-admin", action="store_true")
        parser.add_argument("--admin-username")
        parser.add_argument("--admin-email")
        parser.add_argument("--admin-password")
        # --- Production hardening ---
        parser.add_argument(
            "--prod",
            action="store_true",
            help="Enable production prompts and defaults.",
        )
        parser.add_argument(
            "--allowed-hosts",
            help="Comma-separated hostnames, e.g. 'example.com,www.example.com'",
        )
        parser.add_argument(
            "--csrf-trusted-origins",
            help="Comma-separated origins with scheme, e.g. 'https://example.com,https://www.example.com'",
        )
        parser.add_argument(
            "--site-url", help="Canonical site URL, e.g. 'https://example.com'"
        )
        parser.add_argument("--ssl-redirect", choices=["1", "0"])
        parser.add_argument("--hsts-seconds", type=int)
        parser.add_argument("--hsts-include-subdomains", choices=["1", "0"])
        parser.add_argument("--hsts-preload", choices=["1", "0"])
        parser.add_argument(
            "--proxy-ssl-header",
            help="Header tuple as 'HTTP_X_FORWARDED_PROTO,https' if behind proxy.",
        )
        parser.add_argument("--session-cookie-secure", choices=["1", "0"])
        parser.add_argument("--csrf-cookie-secure", choices=["1", "0"])

    def handle(self, *args, **opts):
        project_root = Path(__file__).resolve().parents[3]
        env_file = project_root / ".env"

        self.stdout.write(
            self.style.MIGRATE_HEADING("=== Setup (first run) ===")
        )
        nonint = bool(opts.get("non_interactive"))
        is_prod = bool(opts.get("prod"))

        # --- DB selection ---
        db_choice = (opts.get("db") or "").lower()
        if db_choice not in {"mysql", "sqlite"}:
            if nonint:
                db_choice = "sqlite"
            else:
                self.stdout.write(
                    "Choose database engine:\n  1) MySQL/MariaDB\n  2) SQLite (dev only)"
                )
                db_choice = (
                    "mysql" if prompt("Select [1/2]", "1") == "1" else "sqlite"
                )

        env_updates: Dict[str, str] = {}

        if db_choice == "mysql":
            host = opts.get("db_host") or (
                prompt("DB host", "127.0.0.1") if not nonint else "127.0.0.1"
            )
            port = opts.get("db_port") or (
                prompt("DB port", "3306") if not nonint else "3306"
            )
            name = opts.get("db_name") or (
                prompt("DB name", "ecommerce") if not nonint else "ecommerce"
            )
            user = opts.get("db_user") or (
                prompt("DB user", "root") if not nonint else "root"
            )
            pwd = opts.get("db_password") or (
                prompt("DB password", secret=True) if not nonint else ""
            )

            self.stdout.write("Testing MySQL/MariaDB connection…")
            try:
                test_mysql(host, port, name, user, pwd)
            except RuntimeError as e:
                self.stderr.write(self.style.ERROR(str(e)))
                self.stderr.write(
                    "Hint: install `PyMySQL` (easier) or `mysqlclient`"
                )
                raise SystemExit(1)
            self.stdout.write(self.style.SUCCESS("✓ MySQL/MariaDB OK"))
            env_updates.update(
                {
                    "DB_ENGINE": "django.db.backends.mysql",
                    "DB_HOST": host,
                    "DB_PORT": port,
                    "DB_NAME": name,
                    "DB_USER": user,
                    "DB_PASSWORD": pwd,
                }
            )
        else:
            sqlite_path = opts.get("sqlite_path") or (
                prompt("SQLite path", str(project_root / "db.sqlite3"))
                if not nonint
                else str(project_root / "db.sqlite3")
            )
            env_updates.update(
                {
                    "DB_ENGINE": "django.db.backends.sqlite3",
                    "DB_NAME": sqlite_path,
                }
            )
            self.stdout.write(
                self.style.SUCCESS(f"✓ Using SQLite at {sqlite_path}")
            )

        # Backup & write DB settings
        env_file.parent.mkdir(parents=True, exist_ok=True)
        if env_file.exists():
            shutil.copy2(env_file, env_file.with_suffix(".env.bak"))
            self.stdout.write(
                self.style.NOTICE(
                    f"Backed up .env > {env_file.with_suffix('.env.bak').name}"
                )
            )
        write_env(env_file, env_updates)
        self.stdout.write(
            self.style.SUCCESS(f"Wrote DB settings to {env_file.name}")
        )

        # --- SECRET_KEY (create-once; never overwrite) ---
        old_env = read_env(env_file)
        existing_key = old_env.get("DJANGO_SECRET_KEY", "")

        if existing_key:
            # Do nothing: keep the current key forever unless user manually changes .env
            self.stdout.write(
                self.style.NOTICE(
                    "SECRET_KEY already present in .env; leaving unchanged."
                )
            )
        else:
            # No key yet > set it once
            secret_key = opts.get("secret_key")

            if not secret_key:
                if opts.get("no_generate_secret"):
                    # user forbids generation > interactive ask (or fail in non-interactive)
                    if nonint:
                        self.stderr.write(
                            self.style.ERROR(
                                "SECRET_KEY is missing and --no-generate-secret was given in non-interactive mode."
                            )
                        )
                        raise SystemExit(2)
                    manual = prompt(
                        "Enter SECRET_KEY (recommended: long random string)",
                        "",
                    )
                    if not manual:
                        self.stderr.write(
                            self.style.ERROR("SECRET_KEY required; aborting.")
                        )
                        raise SystemExit(2)
                    secret_key = manual
                else:
                    # generate once
                    try:
                        from django.core.management.utils import (
                            get_random_secret_key,
                        )

                        secret_key = get_random_secret_key()
                    except Exception:
                        import secrets

                        secret_key = secrets.token_urlsafe(64)
                    self.stdout.write(
                        self.style.SUCCESS("✓ Generated SECRET_KEY")
                    )

            write_env(env_file, {"DJANGO_SECRET_KEY": secret_key})
            self.stdout.write(self.style.SUCCESS("Saved SECRET_KEY to .env"))

        # --- X defaults (optional) ---
        x_key = opts.get("x_consumer_key")
        x_sec = opts.get("x_consumer_secret")
        if not nonint and (x_key is None and x_sec is None):
            self.stdout.write("\nX (Twitter) API defaults (optional)")
            x_key = prompt("X CONSUMER KEY (optional)", "")
            x_sec = prompt("X CONSUMER SECRET (optional)", "", secret=True)
        x_updates = {}
        if x_key:
            x_updates["X_CONSUMER_KEY"] = x_key
        if x_sec:
            x_updates["X_CONSUMER_SECRET"] = x_sec
        if x_updates:
            write_env(env_file, x_updates)
            self.stdout.write(
                self.style.SUCCESS("Saved X API defaults to .env")
            )

        # --- Production hardening block ---
        if is_prod:
            self.stdout.write(
                self.style.MIGRATE_HEADING("\n=== Production settings ===")
            )
            if not nonint:
                self.stdout.write(
                    "We'll disable DEBUG, require allowed hosts and enable common security flags."
                )

            # ALLOWED_HOSTS (required)
            ah = opts.get("allowed_hosts")
            if not ah and not nonint:
                ah = prompt(
                    "ALLOWED_HOSTS (comma-separated, no spaces)",
                    "example.com,www.example.com",
                )
            ah_csv = _csv(ah or "")
            if not ah_csv:
                # Fail safe: in non-interactive prod, require explicit hosts
                if nonint:
                    self.stderr.write(
                        self.style.ERROR(
                            "--prod requires --allowed-hosts in non-interactive mode."
                        )
                    )
                    raise SystemExit(2)
                else:
                    self.stderr.write(
                        self.style.ERROR(
                            "ALLOWED_HOSTS is required in production."
                        )
                    )
                    raise SystemExit(2)

            # CSRF_TRUSTED_ORIGINS (schemed)
            cto = opts.get("csrf_trusted_origins")
            if not cto and not nonint:
                cto = prompt(
                    "CSRF_TRUSTED_ORIGINS (comma, include scheme)",
                    f"https://{ah_csv.split(',')[0]}",
                )
            cto_csv = _csv(cto or "")

            site_url = opts.get("site_url")
            if not site_url and not nonint:
                site_url = prompt(
                    "Site URL (used in emails/links)",
                    f"https://{ah_csv.split(',')[0]}",
                )

            ssl_redirect = opts.get("ssl_redirect") or (
                "1" if not nonint else "1"
            )
            hsts_seconds = (
                opts.get("hsts_seconds")
                if opts.get("hsts_seconds") is not None
                else (31536000 if not nonint else 31536000)
            )
            hsts_sub = opts.get("hsts_include_subdomains") or (
                "1" if not nonint else "1"
            )
            hsts_pre = opts.get("hsts_preload") or ("0" if not nonint else "0")
            ses_secure = opts.get("session_cookie_secure") or (
                "1" if not nonint else "1"
            )
            csrf_secure = opts.get("csrf_cookie_secure") or (
                "1" if not nonint else "1"
            )
            proxy_hdr = opts.get("proxy_ssl_header")
            if proxy_hdr is None and not nonint:
                behind_proxy = (
                    prompt("Behind reverse proxy terminating TLS? [y/N]", "y")
                    .lower()
                    .startswith("y")
                )
                proxy_hdr = (
                    "HTTP_X_FORWARDED_PROTO,https" if behind_proxy else ""
                )

            prod_env = {
                "DEBUG": "0",
                "ALLOWED_HOSTS": ah_csv,
                "CSRF_TRUSTED_ORIGINS": cto_csv,
                "SITE_URL": site_url or "",
                "SECURE_SSL_REDIRECT": ssl_redirect,
                "SECURE_HSTS_SECONDS": str(hsts_seconds),
                "SECURE_HSTS_INCLUDE_SUBDOMAINS": hsts_sub,
                "SECURE_HSTS_PRELOAD": hsts_pre,
                "SESSION_COOKIE_SECURE": ses_secure,
                "CSRF_COOKIE_SECURE": csrf_secure,
            }
            if proxy_hdr:
                prod_env["SECURE_PROXY_SSL_HEADER"] = (
                    proxy_hdr  # "HEADER_NAME,value"
                )
                prod_env["USE_X_FORWARDED_HOST"] = "1"
            write_env(env_file, prod_env)
            self.stdout.write(
                self.style.SUCCESS(
                    "✓ Wrote production security settings to .env"
                )
            )
        else:
            # default dev
            write_env(env_file, {"DEBUG": "1"})

        # --- makemigrations & migrate ---
        self.stdout.write(
            self.style.MIGRATE_LABEL("\nRunning makemigrations…")
        )
        run_manage(["makemigrations"], project_root)
        self.stdout.write(self.style.SUCCESS("✓ makemigrations complete"))

        self.stdout.write(self.style.MIGRATE_LABEL("Running migrate…"))
        run_manage(["migrate"], project_root)
        self.stdout.write(self.style.SUCCESS("✓ migrate complete"))

        # --- optional superuser ---
        if opts.get("create_admin") or (
            not nonint
            and prompt("Create admin user now? [y/N]", "n")
            .lower()
            .startswith("y")
        ):
            username = opts.get("admin_username") or (
                prompt("Admin username", "admin") if not nonint else "admin"
            )
            email = opts.get("admin_email") or (
                prompt("Admin email", "admin@example.com")
                if not nonint
                else "admin@example.com"
            )
            password = opts.get("admin_password") or (
                getpass.getpass("Admin password: ") if not nonint else ""
            )
            if not password:
                self.stderr.write(
                    self.style.WARNING(
                        "No admin password provided; skipping superuser creation."
                    )
                )
            else:
                env = {
                    "DJANGO_SUPERUSER_USERNAME": username,
                    "DJANGO_SUPERUSER_EMAIL": email,
                    "DJANGO_SUPERUSER_PASSWORD": password,
                }
                self.stdout.write(
                    self.style.MIGRATE_LABEL("Creating superuser…")
                )
                run_manage(
                    ["createsuperuser", "--noinput"],
                    project_root,
                    extra_env=env,
                )
                self.stdout.write(self.style.SUCCESS("✓ Superuser created"))

        # --- init groups/permissions ---
        self.stdout.write(
            self.style.MIGRATE_LABEL("\nInitializing groups/permissions…")
        )
        run_manage(["init_groups"], project_root)
        self.stdout.write(self.style.SUCCESS("✓ init_groups done"))
        self.stdout.write(self.style.SUCCESS("\nAll set ✅"))
