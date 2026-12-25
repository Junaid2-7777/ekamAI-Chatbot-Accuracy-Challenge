"""Disposable loopback-only cluster for integration tests. Never accepts an external DSN."""

import os
import secrets
import shutil
import socket
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import psycopg
from psycopg import sql


def binaries() -> Path:
    if value := os.environ.get("PGBIN"):
        return Path(value).absolute()
    if found := shutil.which("initdb"):
        return Path(found).parent
    root = Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    for path in sorted(root.glob("*/bin/initdb.exe"), reverse=True):
        return path.parent
    if tool := shutil.which("pg_config"):
        return Path(subprocess.check_output([tool, "--bindir"], text=True).strip())
    raise RuntimeError(
        "Set PGBIN to the PostgreSQL bin directory including initdb, pg_ctl and postgres."
    )


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@dataclass(frozen=True)
class Database:
    port: int
    name: str
    admin: str = field(repr=False)
    password: str = field(repr=False)

    @property
    def role(self) -> str:
        return f"viewer_{self.name}"

    @property
    def url(self) -> str:
        return (
            f"postgresql://{self.role}:{quote(self.password, safe='')}@127.0.0.1:{self.port}/{self.name}"
        )

    def owner(self) -> psycopg.Connection:
        return psycopg.connect(
            dbname=self.name,
            user="fixture",
            password=self.admin,
            host="127.0.0.1",
            port=self.port,
            sslmode="disable",
            connect_timeout=4,
        )

    def grant(self, *schemas: str) -> None:
        role = sql.Identifier(self.role)
        with self.owner() as conn:
            for name in schemas or ("public",):
                ns = sql.Identifier(name)
                conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(ns, role))
                conn.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(ns, role))


@dataclass(frozen=True)
class Cluster:
    port: int
    admin: str = field(repr=False)

    def database(self) -> Database:
        db = Database(
            self.port, "db_" + secrets.token_hex(5), self.admin, secrets.token_hex(17) + "/:@%+?&="
        )
        with psycopg.connect(
            user="fixture",
            password=self.admin,
            dbname="postgres",
            host="127.0.0.1",
            port=self.port,
            autocommit=True,
            sslmode="disable",
        ) as conn:
            role, name = sql.Identifier(db.role), sql.Identifier(db.name)
            conn.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(db.password))
            )
            conn.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(role))
            conn.execute(sql.SQL("CREATE DATABASE {}").format(name))
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(name))
            conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(name, role))
        with db.owner() as conn:
            conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        return db


@contextmanager
def cluster() -> Iterator[Cluster]:
    """Create a fresh, SCRAM-only test instance, destroy just its temporary files on exit."""
    bin_dir = binaries()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "ADAPTION_"))}
    with tempfile.TemporaryDirectory(prefix="ekam-fixture-") as home:
        root = Path(home)
        data, pw, log = root / "pgdata", root / "init.pw", root / "pg.log"
        instance = Cluster(free_port(), secrets.token_urlsafe(30))
        pw.write_text(instance.admin + "\n", encoding="ascii")
        pw.chmod(0o600)

        def invoke(binary, *args):
            return subprocess.run(
                [str(bin_dir / binary), "-D", str(data), *args],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                check=True,
                timeout=45,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        invoke(
            "initdb",
            "-U",
            "fixture",
            "-A",
            "scram-sha-256",
            "--pwfile",
            str(pw),
            "--no-sync",
            "--locale=C",
            "-E",
            "UTF8",
        )
        pw.unlink()
        with (data / "postgresql.conf").open("a", encoding="utf8") as f:
            f.write(f"""
listen_addresses = '127.0.0.1'
port = {instance.port}
unix_socket_directories = ''
shared_buffers = '24MB'
timezone = 'UTC'
log_min_error_statement = panic
log_statement = 'none'
log_parameter_max_length_on_error = 0
log_connections = off
log_disconnections = off
fsync = off
synchronous_commit = off
full_page_writes = off
""")
        invoke("pg_ctl", "-w", "-l", str(log), "start")
        try:
            yield instance
        finally:
            invoke("pg_ctl", "-w", "-m", "fast", "stop")
