import asyncio
import ipaddress
import socket
import ssl
import uuid
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlsplit

import asyncpg
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config import settings

from .schema_discovery import Schema, discover


class HostTLS(ssl.SSLContext):
    """Connect to a checked IP while retaining hostname validation and SNI."""

    def wrap_bio(self, *args, **kwargs):
        kwargs["server_hostname"] = self.hostname
        return super().wrap_bio(*args, **kwargs)


async def options(url):
    u = urlsplit(url)
    host = u.hostname
    if (
        u.scheme not in ("postgres", "postgresql")
        or not host
        or not u.username
        or not u.path.strip("/")
        or u.fragment
        or "%" in host
    ):
        raise ValueError
    q = parse_qs(u.query)
    if q.get("channel_binding", ["prefer"])[0] == "require":
        raise ValueError
    if set(q) - {
        "sslmode",
        "ssl",
        "application_name",
        "channel_binding",
        "connect_timeout",
    }:
        raise ValueError
    port = u.port or 5432
    trusted = urlsplit(settings.practice_database_url.get_secret_value())
    local = (
        settings.local
        and host in ("127.0.0.1", "localhost", "::1")
        and port == (trusted.port or 5432)
    )
    if port != 5432 and not local:
        raise ValueError
    addrs = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    ips = [ipaddress.ip_address(a[4][0]) for a in addrs]
    for ip in ips:
        if local and ip.is_loopback:
            continue
        if (
            not ip.is_global
            or str(ip) == "168.63.129.16"
            or ip.is_multicast
            or ip.is_reserved
            or (
                ip.version == 6
                and (
                    ip.sixtofour
                    or ip.teredo
                    or ip.ipv4_mapped
                    or ip in ipaddress.ip_network("64:ff9b::/96")
                )
            )
        ):
            raise ValueError
    mode = q.get("sslmode", q.get("ssl", ["disable" if local else "prefer"]))[0]
    if mode in ("verify-full", "verify-ca"):
        mode_ssl = HostTLS(ssl.PROTOCOL_TLS_CLIENT)
        mode_ssl.hostname = host
        mode_ssl.load_default_certs()
        mode_ssl.check_hostname = mode == "verify-full"
    elif mode in ("require", "true", "prefer", "disable", "allow"):
        mode_ssl = "require" if mode == "true" else mode
    else:
        raise ValueError
    return dict(
        host=str(next((ip for ip in ips if ip.version == 4), ips[0])),
        port=port,
        user=unquote(u.username),
        password=unquote(u.password or ""),
        database=unquote(u.path[1:]),
        ssl=mode_ssl,
        server_settings={
            "search_path": "pg_catalog",
            "default_transaction_read_only": "on",
            "statement_timeout": str(int(settings.sql_timeout_seconds * 1000)),
        },
        timeout=10,
    )


@dataclass
class Source:
    engine: AsyncEngine
    schema: Schema


class Registry:
    def __init__(self):
        self.sources = {}
        self.pending = 0

    async def connect(self, url):
        if len(self.sources) + self.pending >= 32:
            raise ValueError
        self.pending += 1
        engine = None
        try:
            async with asyncio.timeout(settings.connect_timeout_seconds):
                config = await options(url)
                engine = create_async_engine(
                    "postgresql+asyncpg://",
                    async_creator=lambda: asyncpg.connect(**config),
                    pool_size=4,
                    max_overflow=0,
                    pool_timeout=5,
                    pool_pre_ping=True,
                    hide_parameters=True,
                )
                async with engine.begin() as conn:
                    await conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                    schema = await discover(conn)
                uid = uuid.uuid4().hex
                self.sources[uid] = Source(engine, schema)
                return uid
        except BaseException:
            if engine:
                await engine.dispose()
            raise
        finally:
            self.pending -= 1

    async def close(self):
        await asyncio.gather(*(s.engine.dispose() for s in self.sources.values()))
        self.sources.clear()


registry = Registry()
