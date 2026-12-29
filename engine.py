"""Single-account copier. All writes to Telegram pass through the job controller."""

import asyncio
import time
import uuid

from pyrogram import enums, types
from pyrogram.errors import FloodWait, PeerIdInvalid, RPCError

from presets import Presets as Msg
from rules import caption, eligible, kind, media, parse_chat, size, uid


def job(profile, preview=False):
    return dict(
        id=uuid.uuid4().hex[:10],
        p=profile,
        preview=preview,
        state="queued",
        cursor=profile["start"] - 1,
        copied=0,
        duplicates=0,
        filtered=0,
        failed={},
        seen=0,
        bytes=0,
        next=0,
        started=time.time(),
        pending=[],
        error="",
        sample="",
        retry=[],
        edits=[],
    )


async def request(call, *args, **kwargs):
    while True:
        try:
            return await call(*args, **kwargs)
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)


async def history(client, chat, limit=100, offset=0):
    async def page():
        return [m async for m in client.get_chat_history(chat, limit=limit, offset_id=offset)]

    try:
        return await request(page)
    except PeerIdInvalid:
        await resolve(client, chat)
        return await request(page)


class ProtectedSource(ValueError):
    def __init__(self, chat_id):
        super().__init__(Msg.PROTECTED_SOURCE)
        self.chat_id = chat_id


async def resolve(client, value, target=False):
    key = parse_chat(value)
    try:
        c = await request(client.get_chat, key)
    except PeerIdInvalid:
        if not isinstance(key, int):
            raise

        # A newly signed-in user session may not have cached the access hash yet.
        async def discover():
            async for dialog in client.get_dialogs():
                if dialog.chat.id == key:
                    return True
            return False

        if not await request(discover):
            raise ValueError(Msg.ERR_CHAT_MISSING_FROM_THIS_ACCOUNT_S_DIALOGS)
        c = await request(client.get_chat, key)
    if getattr(c, "id", None) is None:
        raise ValueError(Msg.ERR_JOIN_THE_CHAT_WITH_THE_SESSION_ACCOUNT_FIRST)
    if c.type not in (enums.ChatType.CHANNEL, enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        raise ValueError(Msg.ERR_ONLY_JOINED_GROUPS_AND_CHANNELS_ARE_SUPPORTED)
    if not target and c.has_protected_content:
        raise ProtectedSource(c.id)
    if target:
        member = await request(client.get_chat_member, c.id, "me")
        owner = member.status == enums.ChatMemberStatus.OWNER
        admin = member.status == enums.ChatMemberStatus.ADMINISTRATOR
        if not (owner or admin):
            raise ValueError(Msg.ERR_TARGET_REQUIRES_OWNER_OR_ADMINISTRATOR)
        if (
            c.type == enums.ChatType.CHANNEL
            and not owner
            and not getattr(member.privileges, "can_post_messages", False)
        ):
            raise ValueError(Msg.ERR_MISSING_CHANNEL_POSTING_RIGHTS)
    return c


async def index_target(client, db, target, progress, full=False):
    watermark = 0 if full else (await db.all("latest")).get(str(target), 0)
    offset = 0
    high = watermark
    while True:
        page = await history(client, target, 100, offset)
        if not page:
            break
        high = max(high, page[0].id)
        await db.index(target, [(m.id, uid(m)) for m in page if m.id > watermark and uid(m)])
        await progress()
        if page[-1].id <= watermark:
            break
        if offset and page[-1].id >= offset:
            raise RuntimeError(Msg.ERR_HISTORY_DID_NOT_ADVANCE)
        offset = page[-1].id
    await db.save("latest", str(target), high)


async def batches(client, src, first, last, retry):
    # Non-channel message IDs share an account-wide namespace. Check chat identity.
    ids = sorted(set(retry)) if retry else range(first, last + 1)
    group = []
    for pos in range(0, len(ids), 100):
        chunk = list(ids[pos : pos + 100])
        items = await request(client.get_messages, src, message_ids=chunk, replies=0)
        lookup = {m.id: m for m in items if m and not m.empty and m.chat and m.chat.id == src}
        for mid in chunk:
            m = lookup.get(mid)
            if not m:
                continue
            if group and group[0].media_group_id != m.media_group_id:
                yield group
                group = []
            if m.media_group_id:
                group.append(m)
            else:
                yield [m]
        if not group:
            yield []
    if group:
        yield group


async def send(client, p, group):
    args = dict(
        chat_id=p["target"], message_thread_id=p["topic"] or None, disable_notification=True
    )
    if len(group) == 1:
        m = group[0]
        result = [
            await request(
                m.copy,
                reply_markup=None,
                caption=caption(m, p),
                parse_mode=enums.ParseMode.DISABLED,
                **args,
            )
        ]
    else:
        files = []
        for m in group:
            cls = {
                "video": types.InputMediaVideo,
                "photo": types.InputMediaPhoto,
                "document": types.InputMediaDocument,
                "audio": types.InputMediaAudio,
            }[kind(m)]
            cap = caption(m, p)
            files.append(
                cls(
                    media(m).file_id,
                    caption=str(m.caption or "") if cap is None else cap,
                    caption_entities=m.caption_entities if cap is None else None,
                    parse_mode=enums.ParseMode.DISABLED,
                )
            )
        result = await request(client.send_media_group, media=files, **args)
    if len(result) != len(group) or any(not getattr(r, "id", None) for r in result):
        raise RuntimeError(Msg.ERR_UNCONFIRMED_DELIVERY)
    return result


class Halt(Exception):
    pass


class Engine:
    def __init__(self, client, db, notify):
        self.client, self.db, self.notify = client, db, notify
        self.jobs = {}
        self.lock = asyncio.Lock()
        self.active = None

    async def save(self, j):
        await self.db.save("job", j["id"], j)

    async def restore(self):
        self.jobs = await self.db.all("job")
        for j in self.jobs.values():
            if j["pending"]:
                j["state"] = "review"
            elif j["state"] == "running":
                j["state"] = "queued"
            await self.save(j)

    async def add(self, p, preview=False):
        j = job(p, preview)
        if p["mode"] == "live":
            latest = await history(self.client, p["source"], 1)
            j["cursor"] = max(j["cursor"], latest[0].id if latest else 0)
        await self.save(j)
        self.jobs[j["id"]] = j
        return j

    async def run(self, j):
        if j["state"] != "queued":
            return
        p = j["p"]
        j.pop("protected_source", None)
        self.active = j["id"]
        j["state"] = "running"
        tick = 0

        async def progress():
            nonlocal tick
            if j["state"] != "running":
                raise Halt
            if time.monotonic() - tick >= 5:
                tick = time.monotonic()
                await self.notify(j)
                if j["state"] != "running":
                    raise Halt

        try:
            await self.save(j)
            await self.scan(j, progress)
            if j["state"] == "running":
                if j["preview"] or p["mode"] == "history":
                    j["state"] = "finished"
                else:
                    j["state"] = "queued"
                    j["next"] = time.time() + (p["interval"] if p["mode"] == "scheduled" else 10)
        except ProtectedSource as exc:
            j.update(state="error", protected_source=exc.chat_id, error=Msg.PROTECTED_SOURCE)
        except Halt:
            pass
        except Exception as exc:
            j["error"] = type(exc).__name__ + (
                ": " + str(exc)[:120] if isinstance(exc, ValueError) else ""
            )
            j["state"] = "review" if j["pending"] else "error"
        finally:
            await self.save(j)
            self.active = None
            await self.notify(j, True)

    async def scan(self, j, progress):
        p = j["p"]
        src, t = p["source"], p["target"]
        if src == t:
            raise ValueError(Msg.ERR_SAME_SOURCE_AND_TARGET)
        last = await history(self.client, src, 1)
        end = last[0].id if last else 0
        if p["end"]:
            end = min(end, p["end"])
        if p["mode"] == "history":
            end = j.setdefault("snapshot", end)
        j["end"] = end
        retry = list(j["retry"])
        if end <= j["cursor"] and not retry and not j["edits"] and p["mode"] != "history":
            return
        await resolve(self.client, src)
        await resolve(self.client, t, True)
        if p["index"]:
            await index_target(self.client, self.db, t, progress)
        delay = {"standard": 3, "slow": 10, "conservative": 5, "auto": 3}.get(
            p["delay"], p["delay"]
        )
        seen = set()
        async for group in batches(self.client, src, j["cursor"] + 1, end, retry):
            await progress()
            if not group:
                continue
            accepted = []
            for m in group:
                if not eligible(m, p):
                    j["filtered"] += 1
                elif (uid(m) and uid(m) in seen) or await self.db.known(p, m.id, uid(m)):
                    j["duplicates"] += 1
                else:
                    accepted.append(m)
                    if uid(m):
                        seen.add(uid(m))
            if accepted:
                first = accepted[0]
                if not j["sample"]:
                    j["sample"] = str(
                        first.text
                        or (first.caption if caption(first, p) is None else caption(first, p))
                        or ""
                    )[:250]
                if j["preview"]:
                    j["copied"] += len(accepted)
                    j["bytes"] += sum(map(size, accepted))
                else:
                    await progress()
                    j["pending"] = [m.id for m in accepted]
                    await self.save(j)
                    if j["state"] != "running":
                        j["pending"] = []
                        raise Halt
                    started = time.monotonic()
                    try:
                        result = await send(self.client, p, accepted)
                    except RPCError as e:
                        if getattr(e, "CODE", 500) >= 500:
                            raise
                        for m in accepted:
                            j["failed"][str(m.id)] = type(e).__name__
                            seen.discard(uid(m))
                    else:
                        await self.db.commit(
                            p, [(m.id, d.id, uid(m)) for m, d in zip(accepted, result)]
                        )
                        for m in accepted:
                            j["failed"].pop(str(m.id), None)
                        j["copied"] += len(accepted)
                        j["bytes"] += sum(map(size, accepted))
                    j["pending"] = []
                    if p["delay"] == "auto":
                        delay = (
                            min(60, delay * 2)
                            if time.monotonic() - started > 5
                            else max(2, delay - 0.1)
                        )
            j["seen"] += len(group)
            if not retry:
                j["cursor"] = group[-1].id
            else:
                j["retry"] = [i for i in j["retry"] if i not in {m.id for m in group}]
            await self.save(j)
            if accepted and not j["preview"]:
                for _ in range(int(delay * 10)):
                    await asyncio.sleep(0.1)
                    if j["state"] != "running":
                        raise Halt
        if not retry:
            j["cursor"] = max(j["cursor"], end)
        j["retry"] = []
        if p["edits"] and not j["preview"]:
            for mid in j["edits"][:]:
                await progress()
                await self.sync_edit(p, mid)
                j["edits"].remove(mid)

    async def sync_edit(self, p, mid):
        rows = await self.db.run(
            "SELECT dest FROM copies WHERE src=:s AND mid=:m AND target=:t AND topic=:a",
            s=p["source"],
            m=mid,
            t=p["target"],
            a=p["topic"],
        )
        if not rows:
            return
        m = await request(self.client.get_messages, p["source"], mid, replies=0)
        if not m or m.empty or m.chat.id != p["source"] or not eligible(m, p):
            return
        from pyrogram.errors import MessageNotModified

        try:
            if m.text:
                await request(
                    self.client.edit_message_text,
                    p["target"],
                    rows[0][0],
                    str(m.text),
                    entities=m.entities,
                    parse_mode=enums.ParseMode.DISABLED,
                )
            elif kind(m) not in ("video_note", "sticker"):
                cap = caption(m, p)
                await request(
                    self.client.edit_message_caption,
                    p["target"],
                    rows[0][0],
                    caption=str(m.caption or "") if cap is None else cap,
                    caption_entities=m.caption_entities if cap is None else None,
                    parse_mode=enums.ParseMode.DISABLED,
                )
        except MessageNotModified:
            pass

    async def worker(self):
        while True:
            for j in list(self.jobs.values()):
                if j["state"] == "queued" and time.time() >= j["next"]:
                    async with self.lock:
                        await self.run(j)
            await asyncio.sleep(1)
