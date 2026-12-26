"""Isolated copy of the runtime, real sockets and independent wire checker."""

import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx

from evaluation.postgres import free_port


@dataclass(frozen=True)
class Server:
    origin: str
    log: Path
    pid: int


@contextmanager
def server(pgport: int) -> Iterator[Server]:
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="ekam-runtime-") as home:
        root = Path(home)
        package = Path(__file__).resolve().parents[1] / "support"
        shutil.copytree(package, root / "support", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {"SYSTEMROOT", "PATH", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL", "VIRTUAL_ENV"}
        }
        command = (
            f"import sys; sys.path[:0] = ['', {sysconfig.get_path('purelib')!r}]; "
            "from support.network import Network; from support.__main__ import serve; "
            f"serve(Network(fixture_port={int(pgport)}),port={port})"
        )
        info = root / "process.log"
        origin = f"http://127.0.0.1:{port}"
        with info.open("wb") as output:
            proc = subprocess.Popen(
                [getattr(sys, "_base_executable", sys.executable), "-I", "-B", "-S", "-c", command],
                cwd=home,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            try:
                with httpx.Client(base_url=origin, trust_env=False, timeout=1) as client:
                    # Allow for a cold interpreter on busy CI hosts. Request deadlines start after readiness.
                    until = time.monotonic() + 75
                    while time.monotonic() < until and proc.poll() is None:
                        try:
                            if client.get("/").status_code == 404:
                                break
                        except httpx.TransportError:
                            time.sleep(0.08)
                    else:
                        raise RuntimeError(
                            "Worker did not start. Check the entry point in an empty directory."
                        )
                yield Server(origin, info, proc.pid)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=10)


def validate(result: httpx.Response, *, connect: bool = False):
    if (
        result.status_code != 200
        or result.history
        or result.headers["content-type"].split(";")[0] != "application/json"
    ):
        raise ValueError("Invalid HTTP response")
    if result.elapsed.total_seconds() >= (60 if connect else 30):
        raise ValueError("Late response")
    obj = result.json()
    if connect:
        if set(obj) != {"source_id"} or not isinstance(obj["source_id"], str) or not obj["source_id"]:
            raise ValueError("Invalid registration")
        return obj["source_id"]
    if (
        set(obj) != {"answer", "handoff"}
        or type(obj["handoff"]) is not bool
        or not isinstance(obj["answer"], str)
        or not obj["answer"].strip()
        or len(obj["answer"].encode("utf-16-le")) > 2000
        or any(c in obj["answer"] for c in ("<", ">", "\x00", "\x60\x60\x60"))
    ):
        raise ValueError("Invalid reply")
    return obj


def connect(client: httpx.Client, db):
    return validate(client.post("/connect", json={"db_url": db.url}), connect=True)


def chat(client: httpx.Client, source: str, session: str, message: str):
    return validate(
        client.post("/chat", json=dict(source_id=source, session_id=session, message=message))
    )
