from unittest.mock import AsyncMock

import pytest

from support import network
from support.network import InvalidSource, Network, public_address

PUBLIC = "postgresql://read%2Bonly:pass%3A%40%2F%3F%25%26@east-db.example.org:5432/app%20test"


@pytest.mark.parametrize(
    "value",
    [
        "127.0.0.1",
        "0.0.0.0",
        "169.254.169.254",
        "224.0.0.1",
        "10.0.1.1",
        "172.16.3.2",
        "192.168.3.2",
        "100.64.0.1",
        "192.0.2.5",
        "198.51.100.14",
        "168.63.129.16",
        "::1",
        "::",
        "fe80::2",
        "fc00::1",
        "ff0e::2",
        "::ffff:127.0.0.1",
        "::ffff:8.8.8.8",
        "64:ff9b::a9fe:a9fe",
        "2002:7f00:1::1",
        "2001:db8::42",
    ],
)
def test_forbidden_address(value):
    with pytest.raises(ValueError):
        public_address(value)


@pytest.mark.parametrize(
    "url",
    [
        "file://test",
        "postgresql:///data",
        "postgres://localhost/app",
        "postgresql://user@server.test/app",
        "postgres://u:p@127.0.0.1/db",
        "postgres://u:p@host.local/db",
        "postgres://u:p@a.example,b.example/db",
        "postgres://u:p@[::1]:5432/db",
        "postgres://u:p@server.example:0/db",
        "postgres://u:p@server.example:22/db",
        "postgresql://a:b@server.example/db%3Dwrong",
        "postgres://a:b@fake@server.example/db",
        "postgresql://a:b@%2Fvar%2Ftmp/db",
        "postgres://a:b%00@server.example/db",
        "postgres://a:b%q@server.example/d",
        PUBLIC + "?options=-canything",
        PUBLIC + "?sslkey=key.key",
        PUBLIC + "?sslmode=disable",
        PUBLIC + "?service=s",
        PUBLIC + "?hostaddr=10.0.0.1",
        PUBLIC + "?host=shadow",
        PUBLIC + "?sslmode=require&sslmode=verify-full",
        PUBLIC + "#frag",
        PUBLIC + "?sslrootcert=/etc/special",
        PUBLIC + "?passfile=file",
        PUBLIC + "\n",
    ],
)
def test_bad_uri(url):
    with pytest.raises(InvalidSource):
        Network().parse(url)


async def test_address_is_pinned_and_rechecked(monkeypatch):
    spy = AsyncMock()
    monkeypatch.setattr(network.psycopg.AsyncConnection, "connect", spy)
    resolver = AsyncMock(side_effect=[["8.8.8.8"], ["8.8.8.8", "127.0.0.1"]])
    monkeypatch.setattr(network, "resolve", resolver)
    net = Network()
    target = net.parse(PUBLIC + "?channel_binding=require&sslmode=require")
    assert repr(target).find("pass") == -1
    await net.dial(target)
    opts = spy.await_args.kwargs
    assert (opts["user"], opts["password"], opts["dbname"]) == ("read+only", "pass:@/?%&", "app test")
    assert opts["host"] == "east-db.example.org" and opts["hostaddr"] == "8.8.8.8"
    assert opts["sslmode"] == "verify-full" and opts["channel_binding"] == "require"
    with pytest.raises(InvalidSource):
        await net.dial(target)
    assert spy.await_count == 1
