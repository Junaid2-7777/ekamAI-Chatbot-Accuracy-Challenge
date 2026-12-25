"""Parse one PostgreSQL destination and pin a fresh, verified address for every socket."""

import asyncio
import re
import socket
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from urllib.parse import parse_qsl, unquote, urlsplit

import certifi
import psycopg

Address = IPv4Address | IPv6Address
_HOST = re.compile(
    r"(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*"
)
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_BLOCKS = tuple(
    map(
        ip_network,
        (
            "64:ff9b::/96",
            "64:ff9b:1::/48",
            "2001::/32",
            "2002::/16",
            "::/96",
            "fec0::/10",
            "168.63.129.16/32",
        ),
    )
)


class InvalidSource(ValueError):
    """Deliberately contains no caller-supplied material."""


def _reject_if(condition: object) -> None:
    if condition:
        raise InvalidSource()


def _part(raw: str | None) -> str:
    value = unquote(raw or "", errors="strict")
    _reject_if(not value or _CONTROL.search(value))
    return value


def public_address(value: str) -> Address:
    _reject_if("%" in value)
    addr = ip_address(value)
    _reject_if(isinstance(addr, IPv6Address) and addr.ipv4_mapped is not None)
    _reject_if(
        not addr.is_global
        or addr.is_multicast
        or addr.is_reserved
        or any(addr in net for net in _BLOCKS)
    )
    return addr


async def resolve(host: str, port: int) -> list[str]:
    async with asyncio.timeout(3):
        infos = await asyncio.get_running_loop().getaddrinfo(
            host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
        )
    return [addr[0] for *_, addr in infos]


@dataclass(frozen=True, slots=True, repr=False)
class Target:
    host: str
    port: int
    user: str
    password: str
    database: str
    channel_binding: str
    sslnegotiation: str


@dataclass(frozen=True, slots=True)
class Network:
    ports: frozenset[int] = field(default_factory=lambda: frozenset({5432, 6432, 6543}))
    hosts: frozenset[str] = frozenset()
    # Injected only by the local test harness. No request or environment variable sets this.
    fixture_port: int | None = None
    ca_bundle: str = field(default_factory=certifi.where)

    def parse(self, uri: str) -> Target:
        try:
            _reject_if(
                len(uri) > 4096
                or _CONTROL.search(uri)
                or uri.strip() != uri
                or "#" in uri
                or "\\" in uri
                or re.search(r"%(?![0-9a-fA-F]{2})", uri)
            )
            url = urlsplit(uri)
            _reject_if(url.scheme not in {"postgres", "postgresql"} or url.netloc.count("@") != 1)
            host = url.hostname or ""
            _reject_if(not host or "%" in host or url.netloc.endswith(":") or "," in host)
            if ":" in host:
                IPv6Address(host)
                _reject_if(
                    not re.fullmatch(r"\[[0-9a-f:.A-F]+\](?::[0-9]+)?", url.netloc.rsplit("@", 1)[1])
                )
            else:
                _reject_if(not _HOST.fullmatch(host) or "[" in url.netloc or "]" in url.netloc)
            port = url.port if url.port is not None else 5432
            if self.fixture_port is not None:
                _reject_if(host != "127.0.0.1" or port != self.fixture_port)
            else:
                _reject_if(port not in self.ports or (self.hosts and host not in self.hosts))
                try:
                    ip_address(host)
                except ValueError:
                    _reject_if(
                        "." not in host
                        or not re.search(r"[a-z]", host.rsplit(".", 1)[-1])
                        or host.endswith((".local", ".internal", ".localhost", ".home.arpa", ".invalid"))
                    )
                else:
                    public_address(host)
            _reject_if(url.path.count("/") != 1)
            db = _part(url.path[1:])
            _reject_if(any(x in db for x in ("/", "=", "\\", "://")))
            pairs = parse_qsl(
                url.query, keep_blank_values=True, strict_parsing=True, errors="strict", max_num_fields=6
            )
            opts = dict(pairs)
            _reject_if(
                len(pairs) != len(opts)
                or (
                    opts.keys()
                    - {
                        "sslmode",
                        "channel_binding",
                        "sslnegotiation",
                        "sslrootcert",
                        "connect_timeout",
                        "application_name",
                    }
                )
            )
            _reject_if(
                opts.get("sslmode", "require") not in {"require", "prefer", "verify-ca", "verify-full"}
            )
            _reject_if(opts.get("sslrootcert", "system") != "system")
            binding = opts.get("channel_binding", "prefer")
            negotiation = opts.get("sslnegotiation", "postgres")
            _reject_if(
                binding not in {"prefer", "require", "disable"}
                or negotiation not in {"direct", "postgres"}
            )
            _reject_if(not re.fullmatch(r"[0-9]{1,3}", opts.get("connect_timeout", "5")))
            _reject_if(not re.fullmatch(r"[\w .-]{1,64}", opts.get("application_name", "support")))
            return Target(host, port, _part(url.username), _part(url.password), db, binding, negotiation)
        except (ValueError, UnicodeError) as exc:
            raise InvalidSource() from exc

    async def dial(self, target: Target) -> psycopg.AsyncConnection:
        options = {
            "sslmode": "verify-full",
            "sslrootcert": self.ca_bundle,
            "sslcertmode": "disable",
            "sslnegotiation": target.sslnegotiation,
        }
        if self.fixture_port is not None:
            _reject_if(target.host != "127.0.0.1" or target.port != self.fixture_port)
            addresses = ["127.0.0.1"]
            options = {"sslmode": "disable"}
        else:
            _reject_if(target.port not in self.ports or (self.hosts and target.host not in self.hosts))
            addresses = list(
                dict.fromkeys(str(public_address(a)) for a in await resolve(target.host, target.port))
            )
            _reject_if(not addresses)
            addresses.sort(key=lambda a: ":" in a)
        for address in addresses[:2]:
            try:
                return await psycopg.AsyncConnection.connect(
                    host=target.host,
                    hostaddr=address,
                    port=target.port,
                    user=target.user,
                    password=target.password,
                    dbname=target.database,
                    autocommit=True,
                    prepare_threshold=None,
                    connect_timeout=5,
                    options="-c search_path=pg_catalog -c default_transaction_read_only=on",
                    gssencmode="disable",
                    channel_binding=target.channel_binding,
                    client_encoding="UTF8",
                    **options,
                )
            except psycopg.OperationalError as exc:
                if exc.sqlstate or address == addresses[:2][-1]:
                    raise
        raise InvalidSource()
