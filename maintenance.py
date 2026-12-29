"""Local-only duplicate inspection, explicit purge and old CSV import."""

import argparse
import asyncio
import csv
import json
import os
from pathlib import Path

from engine import index_target, request, resolve
from main import DB, account
from rules import uid
from session_store import remember
from storage import Store


async def noop():
    pass


async def candidates(db, target):
    return await db.run(
        """SELECT m.uid, m.mid, k.keep FROM media m JOIN
        (SELECT uid, MIN(mid) AS keep FROM media WHERE target=:t AND mid>0 GROUP BY uid HAVING count(*)>1) k
        ON m.uid=k.uid WHERE m.target=:t AND m.mid>k.keep
        AND NOT EXISTS (SELECT 1 FROM copies c WHERE c.target=m.target AND c.dest=m.mid)
        ORDER BY m.mid""",
        t=target,
    )


async def main():
    parser = argparse.ArgumentParser(
        description="Stop CloneBot first. Use the full signed target ID."
    )
    parser.add_argument("target", type=int)
    parser.add_argument("--import-csv", type=Path)
    parser.add_argument("--purge", type=Path, help="Review JSON from a prior scan")
    a = parser.parse_args()
    client = account()
    db = Store(DB)
    t = a.target
    await db.init()
    try:
        async with client:
            if client.me.id != int(os.environ["OWNER_ID"]):
                raise SystemExit("Wrong account")
            await remember(client)
            await db.bind_owner(client.me.id)
            await resolve(client, t, True)
            if a.import_csv:
                with a.import_csv.open(encoding="utf-8-sig", newline="") as f:
                    values = {x.strip() for row in csv.reader(f) for x in row if x.strip()}
                await db.run("DELETE FROM media WHERE target=:t AND mid<0", t=t)
                await db.index(t, [(-i, u) for i, u in enumerate(sorted(values), 1)])
                print(len(values), "legacy IDs imported. Use an empty CSV to clear.")
                return
            await db.run("DELETE FROM media WHERE target=:t AND mid>0", t=t)
            await db.save("latest", str(t), 0)
            await index_target(client, db, t, noop, True)
            rows = [list(r) for r in await candidates(db, t)]
            if not a.purge:
                path = Path("data") / f"review-{t}.json"
                path.write_text(json.dumps(dict(target=t, rows=rows), indent=2), encoding="utf8")
                print(len(rows), "candidates [file ID, delete ID, keep ID] in", path)
                return
            data = json.loads(a.purge.read_text(encoding="utf8"))
            if data["target"] != t or not data["rows"] or any(x not in rows for x in data["rows"]):
                raise SystemExit("Mismatched, empty or stale preview")
            phrase = f"DELETE {len(data['rows'])} FROM {t}"
            if input(f"Permanent removal for everyone. Type {phrase} to proceed: ") != phrase:
                return
            for u, mid, keep in data["rows"]:
                pair = await request(client.get_messages, t, [mid, keep], replies=0)
                if {
                    m.id
                    for m in pair
                    if m
                    and not m.empty
                    and m.chat.id == t
                    and uid(m) == u
                    and not m.media_group_id
                    and not m.has_protected_content
                    and not m.caption
                    and not m.reply_to_message_id
                    and not getattr(m, "message_thread_id", None)
                } != {mid, keep}:
                    print("Skipped", mid)
                    continue
                if await request(client.delete_messages, t, mid):
                    await db.run("DELETE FROM media WHERE target=:t AND mid=:m", t=t, m=mid)
                    print("Deleted", mid)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(main())
