import inspect
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, patch

from pyrogram import Client, enums, types
from pyrogram.errors import ChatWriteForbidden, FloodWait

from engine import Engine, index_target, request, resolve
from main import controls, dashboard, guard, menu
from maintenance import candidates, noop
from rules import DEFAULT, caption, eligible, parse_chat, validate
from storage import Store


def msg(i, chat=-1001, file=None, album=None):
    m = types.Message(
        id=i,
        chat=types.Chat(id=chat, type=enums.ChatType.CHANNEL),
        text="hello" if not file else None,
        media_group_id=album,
    )
    if file:
        m.photo = Obj(file_id="photo", file_unique_id=file, file_size=123)
    return m


class Fake:
    def __init__(self):
        self.data = {-1001: [msg(1), msg(3, file="p")], -1002: []}
        self.sent = []

    async def get_chat(self, i):
        return types.Chat(id=i, type=enums.ChatType.CHANNEL)

    async def get_chat_member(self, *args):
        return Obj(status=enums.ChatMemberStatus.OWNER)

    async def get_messages(self, src, message_ids, replies):
        from functools import partial

        for m in self.data[src]:
            m.copy = partial(self.copy_message, message_id=m.id, from_chat_id=src)
        return [m for m in self.data[src] if m.id in message_ids]

    async def get_chat_history(self, chat, limit, offset_id):
        for m in [m for m in reversed(self.data[chat]) if not offset_id or m.id < offset_id][
            :limit
        ]:
            yield m

    async def copy_message(self, **kw):
        inspect.signature(Client.copy_message).bind(None, **kw)
        self.sent.append(kw["message_id"])
        return msg(100 + kw["message_id"], -1002)

    async def send_media_group(self, **kw):
        inspect.signature(Client.send_media_group).bind(None, **kw)
        self.sent.append(len(kw["media"]))
        return [msg(i + 1, -1002) for i in range(len(kw["media"]))]


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Store("sqlite+aiosqlite:///:memory:")
        await self.db.init()
        self.client = Fake()
        self.p = dict(DEFAULT, source=-1001, target=-1002, topic=0, delay=0)
        self.engine = Engine(self.client, self.db, AsyncMock())

    async def asyncTearDown(self):
        await self.db.close()

    async def execute(self, preview=False):
        j = await self.engine.add(self.p, preview)
        await self.engine.run(j)
        return j

    async def test_copy_and_replay(self):
        j = await self.execute()
        self.assertEqual(j["copied"], 2, j)
        self.assertEqual(self.client.sent, [1, 3])
        self.assertEqual((await self.execute())["duplicates"], 2)

    async def test_preview(self):
        j = await self.execute(True)
        self.assertEqual(j["copied"], 2)
        self.assertFalse(self.client.sent)
        self.assertIn("Preview", dashboard(j))
        self.assertTrue(controls(j) and menu())
        self.assertEqual((await self.execute())["copied"], 2)
        self.assertEqual(self.client.sent, [1, 3])

    async def test_album(self):
        self.client.data[-1001] = [msg(100, file="a", album=9), msg(101, file="b", album=9)]
        self.assertEqual((await self.execute())["copied"], 2)
        self.assertEqual(self.client.sent, [2])

    async def test_protected(self):
        self.client.data[-1001][0].has_protected_content = True
        self.assertEqual((await self.execute())["filtered"], 1)
        self.assertEqual(self.client.sent, [3])

    async def test_foreign_chat(self):
        self.client.data[-1001][0].chat.id = -777
        await self.execute()
        self.assertEqual(self.client.sent, [3])

    async def test_flood(self):
        with patch("engine.asyncio.sleep", new_callable=AsyncMock) as wait:
            f = AsyncMock(side_effect=[FloodWait(4), 123])
            self.assertEqual(await request(f), 123)
            wait.assert_awaited_once_with(5)

    async def test_rejected(self):
        self.client.copy_message = AsyncMock(side_effect=ChatWriteForbidden())
        j = await self.execute()
        self.assertEqual(len(j["failed"]), 2, j)
        self.assertFalse(await self.db.known(self.p, 3, "p"))

    async def test_uncertain(self):
        self.client.copy_message = AsyncMock(side_effect=TimeoutError())
        j = await self.execute()
        await self.engine.restore()
        self.assertEqual(self.engine.jobs[j["id"]]["state"], "review")
        self.assertEqual(j["copied"], 0)

    async def test_index(self):
        self.client.data[-1002] = [
            msg(i, -1002, "a" if i in (10, 13) else None) for i in (10, 12, 13)
        ]
        for _ in range(2):
            await index_target(self.client, self.db, -1002, noop)
        self.assertEqual([tuple(r) for r in await candidates(self.db, -1002)], [("a", 13, 10)])

    async def test_live(self):
        self.p["mode"] = "live"
        j = await self.execute()
        self.client.data[-1001].append(msg(5))
        await self.engine.run(j)
        self.assertEqual(self.client.sent, [5])

    async def test_restart(self):
        j = await self.engine.add(self.p)
        j["state"] = "running"
        j["cursor"] = 1
        await self.engine.save(j)
        await self.engine.restore()
        await self.engine.run(self.engine.jobs[j["id"]])
        self.assertEqual(self.client.sent, [3])

    async def test_group(self):
        self.client.get_chat = AsyncMock(return_value=types.Chat(id=-45, type=enums.ChatType.GROUP))
        self.assertEqual((await resolve(self.client, -45, True)).id, -45)

    def test_rules(self):
        m = msg(2, file="x")
        m.caption = "News https://example.org"
        p = dict(self.p, include=["news"], remove_urls=True, replace={"News": "Update"})
        self.assertTrue(eligible(m, p))
        self.assertEqual(caption(m, p).strip(), "Update")
        self.assertFalse(eligible(m, dict(p, min_bytes=200)))

    def test_id(self):
        self.assertEqual(parse_chat("-432"), -432)
        self.assertEqual(parse_chat("https://t.me/c/123/4"), -100123)
        self.assertEqual(parse_chat("https://t.me/name/55"), "name")

    def test_route(self):
        with self.assertRaises(ValueError):
            guard({1: [2], 2: [3]}, 3, 1)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            validate(dict(DEFAULT, caption="{filename.__class__}"))

    async def test_real_bound_text_copy(self):
        from engine import send

        m = msg(5)
        m._client = AsyncMock()
        m._client.send_message.return_value = msg(101, -1002)
        self.assertEqual((await send(m._client, self.p, [m]))[0].id, 101)
        m._client.send_message.assert_awaited_once()
        self.assertFalse(m._client.get_messages.called)

    async def test_schedule(self):
        self.p.update(mode="scheduled", interval=90)
        j = await self.execute()
        self.assertEqual(j["state"], "queued")
        self.assertGreaterEqual(j["next"], j["started"] + 90)
        self.client.data[-1001].append(msg(4))
        await self.engine.run(j)
        self.assertEqual(self.client.sent, [1, 3, 4])

    async def test_pause(self):
        j = await self.engine.add(self.p)

        async def pause(j, *args):
            j["state"] = "paused"

        self.engine.notify = pause
        await self.engine.run(j)
        self.assertEqual(j["state"], "paused")
        self.assertFalse(self.client.sent)

    async def test_edit(self):
        await self.execute()
        self.client.get_messages = AsyncMock(return_value=msg(1))
        self.client.edit_message_text = AsyncMock()
        await self.engine.sync_edit(self.p, 1)
        self.assertEqual(self.client.edit_message_text.await_args.args[:2], (-1002, 101))

    async def test_target_rights(self):
        self.client.get_chat_member = AsyncMock(
            return_value=Obj(status=enums.ChatMemberStatus.MEMBER)
        )
        with self.assertRaises(ValueError):
            await resolve(self.client, -1002, True)

    async def test_mapped_media_excluded_from_purge(self):
        await self.db.index(-1002, [(2, "a")])
        await self.db.commit(self.p, [(7, 14, "a")])
        self.assertFalse(await candidates(self.db, -1002))

    async def test_account_isolation(self):
        await self.db.bind_owner(42)
        with self.assertRaises(ValueError):
            await self.db.bind_owner(43)

    def test_settings(self):
        from main import settings

        for row in settings(DEFAULT).inline_keyboard:
            self.assertTrue(all(len(b.callback_data.encode()) <= 64 for b in row))

    async def test_fresh_private_session(self):
        from pyrogram.errors import PeerIdInvalid

        chat = types.Chat(id=-1001, type=enums.ChatType.SUPERGROUP)
        self.client.get_chat = AsyncMock(side_effect=[PeerIdInvalid(), chat])

        async def dialogs():
            yield Obj(chat=chat)

        self.client.get_dialogs = dialogs
        self.assertEqual((await resolve(self.client, -1001)).id, -1001)

    async def test_protection_after_queue(self):
        j = await self.engine.add(self.p)
        self.client.get_chat = AsyncMock(
            return_value=types.Chat(
                id=-1001, type=enums.ChatType.CHANNEL, has_protected_content=True
            )
        )
        await self.engine.run(j)
        self.assertEqual(j["state"], "error")
        self.assertEqual(j["protected_source"], -1001)
        self.assertFalse(self.client.sent)
        self.assertEqual(j["p"]["source"], -1001)
