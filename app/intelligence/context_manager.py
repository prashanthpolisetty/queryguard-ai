import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from app.config import settings


@dataclass
class Session:
    filters: dict = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    touched: float = field(default_factory=time.monotonic)
    users: int = 0


class Sessions:
    def __init__(self):
        self.items = {}

    @asynccontextmanager
    async def acquire(self, key):
        now = time.monotonic()
        for k, v in list(self.items.items()):
            if not v.users and now - v.touched > settings.session_ttl_seconds:
                del self.items[k]
        if key not in self.items and len(self.items) >= 5000:
            raise ValueError
        session = self.items.setdefault(key, Session())
        session.users += 1
        try:
            async with session.lock:
                yield session
        finally:
            session.users -= 1
            session.touched = time.monotonic()


sessions = Sessions()
