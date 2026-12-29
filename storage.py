"""One local process. Persist settings, job snapshots, mappings and target media."""

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from presets import Presets as Msg


class Store:
    def __init__(self, url):
        self.engine = create_async_engine(url, pool_pre_ping=True)

    async def init(self):
        for sql in [
            "CREATE TABLE IF NOT EXISTS records (kind TEXT, name TEXT, body TEXT NOT NULL, PRIMARY KEY(kind,name))",
            "CREATE TABLE IF NOT EXISTS media (target BIGINT, mid BIGINT, uid TEXT NOT NULL, PRIMARY KEY(target,mid))",
            "CREATE INDEX IF NOT EXISTS media_lookup ON media(target,uid)",
            "CREATE TABLE IF NOT EXISTS copies (src BIGINT, mid BIGINT, target BIGINT, topic BIGINT, dest BIGINT, PRIMARY KEY(src,mid,target,topic))",
            "CREATE INDEX IF NOT EXISTS dest_lookup ON copies(target,dest)",
        ]:
            await self.run(sql)

    async def bind_owner(self, owner):
        identity = (await self.all("identity")).get("owner")
        if identity is not None and identity != owner:
            raise ValueError(Msg.ERR_USE_A_SEPARATE_DATABASE_FOR_THIS_TELEGRAM_ACCOUNT)
        await self.save("identity", "owner", owner)

    async def run(self, sql, **params):
        async with self.engine.begin() as conn:
            r = await conn.execute(text(sql), params)
            return r.fetchall() if r.returns_rows else []

    async def save(self, kind, name, value):
        await self.run(
            "INSERT INTO records VALUES (:k,:n,:v) ON CONFLICT(kind,name) DO UPDATE SET body=excluded.body",
            k=kind,
            n=name,
            v=json.dumps(value),
        )

    async def all(self, kind):
        return {
            n: json.loads(b)
            for n, b in await self.run("SELECT name,body FROM records WHERE kind=:k", k=kind)
        }

    async def index(self, target, rows):
        if rows:
            async with self.engine.begin() as c:
                await c.execute(
                    text(
                        "INSERT INTO media VALUES (:t,:m,:u) ON CONFLICT(target,mid) DO UPDATE SET uid=excluded.uid"
                    ),
                    [dict(t=target, m=m, u=u) for m, u in rows],
                )

    async def known(self, p, mid, uid):
        rows = await self.run(
            "SELECT dest FROM copies WHERE src=:s AND mid=:m AND target=:t AND topic=:a",
            s=p["source"],
            m=mid,
            t=p["target"],
            a=p["topic"],
        )
        if rows:
            return True
        return bool(
            uid
            and await self.run(
                "SELECT 1 FROM media WHERE target=:t AND uid=:u LIMIT 1", t=p["target"], u=uid
            )
        )

    async def commit(self, p, rows):
        async with self.engine.begin() as c:
            for m, d, u in rows:
                await c.execute(
                    text("INSERT INTO copies VALUES (:s,:m,:t,:a,:d) ON CONFLICT DO NOTHING"),
                    dict(s=p["source"], m=m, t=p["target"], a=p["topic"], d=d),
                )
                if u:
                    await c.execute(
                        text("INSERT INTO media VALUES (:t,:d,:u) ON CONFLICT DO NOTHING"),
                        dict(t=p["target"], d=d, u=u),
                    )

    async def close(self):
        await self.engine.dispose()
