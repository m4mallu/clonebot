"""Exercise real handler registration and callbacks without connecting to Telegram."""

import asyncio
import os
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, MagicMock, patch

from pyrogram import enums, types

import main
from presets import Presets as Msg


def test_protected_source_controls():
    asyncio.run(exercise_controls())


async def exercise_controls():
    user, bot = MagicMock(), MagicMock()
    user.me = Obj(id=123, is_bot=False)
    bot.me = Obj(username="test")
    handlers = {}

    def register(name):
        def decorator(fn):
            handlers[name] = fn
            return fn

        return decorator

    bot.on_message.side_effect = lambda *_: register("message")
    bot.on_callback_query.side_effect = lambda *_: register("callback")
    user.on_edited_message.side_effect = lambda: register("edit")
    bot.send_message = AsyncMock(return_value=Obj(id=501))
    panel = Obj(
        id=501,
        chat=Obj(id=123),
        delete=AsyncMock(),
        edit_text=AsyncMock(),
        edit_reply_markup=AsyncMock(),
    )
    protected = {-1001}

    async def chat(key):
        return types.Chat(
            id=key, type=enums.ChatType.CHANNEL, has_protected_content=key in protected
        )

    user.get_chat = AsyncMock(side_effect=chat)
    user.get_chat_member = AsyncMock(return_value=Obj(status=enums.ChatMemberStatus.OWNER))

    async def message(text, reply=None):
        await handlers["message"](
            bot, Obj(text=text, reply_to_message_id=reply, forward_origin=None)
        )

    async def tap(data):
        await handlers["callback"](bot, Obj(data=data, answer=AsyncMock(), message=panel))

    def last():
        return bot.send_message.await_args.args[1]

    async def scenario():
        await message("/start")
        assert Msg.HELP in last()
        protected.clear()
        for action, value in [
            ("source_change", "-1001"),
            ("input targets", "-1002"),
            ("input start", "5"),
            ("input end", "10"),
        ]:
            await tap(action)
            await message(value, 501)
        await tap("delay")
        await tap("delay_pick 5")
        await message("/set delay 43")
        await message("/run")
        await tap("show")
        assert "Delay · 5 s" in last()
        await tap("pad")
        for key in ("9", "erase", "7", "clear", "1", "8", "save"):
            await tap("digit " + key)
        await tap("show")
        assert "Delay · 18 s" in last()
        await tap("pad")
        await tap("digit 4")
        await tap("digit cancel")
        await tap("digit save")
        assert last() == Msg.EXPIRED
        await tap("input save")
        await message("My test", 501)
        await tap("delay_pick auto")
        await tap("input load")
        await message("My test", 501)
        await tap("show")
        assert "Delay · 18 s" in last()
        protected.add(-1001)
        await tap("preview")
        assert last() == Msg.PROTECTED_SOURCE
        keys = bot.send_message.await_args.kwargs["reply_markup"]
        actions = [b.callback_data for row in keys.inline_keyboard for b in row]
        assert actions == ["source_check -1001", "source_change", "source_home", "source_close"]
        await tap(actions[0])
        assert last() == Msg.PROTECTED_SOURCE
        protected.clear()
        await tap(actions[0])
        assert last() == Msg.SOURCE_CLEAR.format(source=-1001)
        protected.add(-1001)
        await tap("run")
        assert last() == Msg.ERR_EXPIRED_CONFIRMATION
        await tap("confirm")
        await tap(
            bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
        )
        assert last() == Msg.PROTECTED_SOURCE
        await tap(actions[1])
        assert isinstance(bot.send_message.await_args.kwargs["reply_markup"], types.ForceReply)
        await message("-1003", 500)
        assert last() == Msg.SOURCE_PROMPT
        await message("-1002", 501)
        assert last() == Msg.SOURCE_CONFLICT
        await message("-1003", 501)
        await tap("show")
        for field in (
            "Source · -1003",
            "Targets · -1002",
            "Delay · 18 s",
            "From ID · 5",
            "To ID · 10",
        ):
            assert field in last()
        await tap(actions[2])
        assert Msg.HELP in last()
        await tap(actions[3])
        panel.delete.assert_awaited_once()
        await tap("jobs")
        assert last() == Msg.NO_JOBS
        # An obsolete ALLOW_SEND=false must not block an owner-confirmed job.
        await tap("confirm")
        approve = (
            bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
        )
        await tap("show")
        await tap(approve)
        assert last() == Msg.ERR_EXPIRED_CONFIRMATION
        await tap("confirm")
        approve = (
            bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
        )
        await tap(approve)
        await tap("jobs")
        assert last() == Msg.JOB_LIST
        await tap(approve)
        assert last() == Msg.ERR_EXPIRED_CONFIRMATION

    with (
        patch.dict(os.environ, API_ID="1", API_HASH="test", BOT_TOKEN="test", OWNER_ID="123"),
        patch.object(main, "DB", "sqlite+aiosqlite:///:memory:"),
        patch.object(main, "account", return_value=user),
        patch.object(main, "remember", AsyncMock()),
        patch.object(main, "Client", return_value=bot),
        patch.object(main, "idle", scenario),
        patch.dict(os.environ, ALLOW_SEND="false"),
    ):
        await main.main()
