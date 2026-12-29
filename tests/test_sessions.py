"""Offline session lifecycle. All identities and session values are synthetic."""

import asyncio
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dotenv import dotenv_values

import main
import session
import session_store as store


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / ".env"
    path.write_text(
        "# keep this\nAPI_ID=123\nAPI_HASH=demo\nBOT_TOKEN=456:fake\nOWNER_ID=\nSESSION_STRING=\nTIMEZONE=UTC\n"
    )
    monkeypatch.setattr(store, "ENV_FILE", Path(".env"))
    with patch.dict(os.environ, {}, clear=True):
        store.load_sessions()
        yield path


def fake(bot=False):
    c = MagicMock()
    c.me = SimpleNamespace(id=456 if bot else 987, is_bot=bot)
    c.export_session_string = AsyncMock(
        return_value="sample-controller" if bot else "sample-personal"
    )
    c.start = AsyncMock()
    c.stop = AsyncMock()
    c.log_out = AsyncMock(return_value=True)
    return c


def test_signin_and_reuse(local, capsys):
    user, bot = fake(), fake(True)
    asyncio.run(store.remember(user))
    asyncio.run(store.remember(bot, bot=True))
    values = dotenv_values(local)
    assert values["OWNER_ID"] == "987"
    assert values["SESSION_STRING"] == "sample-personal"
    assert values["BOT_SESSION_STRING"] == "sample-controller"
    assert values["TIMEZONE"] == "UTC" and "# keep this" in local.read_text()
    assert local.stat().st_mode & 0o777 == 0o600
    os.environ.clear()
    store.load_sessions()
    with patch.object(main, "Client") as constructor:
        main.account()
        assert constructor.call_args.kwargs["session_string"] == "sample-personal"
        main.controller()
        assert constructor.call_args.kwargs["session_string"] == "sample-controller"
        assert constructor.call_args.kwargs["bot_token"] is None
    asyncio.run(store.remember(user))
    asyncio.run(store.remember(bot, bot=True))
    user.export_session_string.assert_awaited_once()
    bot.export_session_string.assert_awaited_once()
    output = capsys.readouterr()
    assert "sample-" not in output.out + output.err


def test_existing_file_and_token(local):
    Path("data").mkdir()
    Path("data/local_user.session").touch()
    with patch.object(main, "Client") as constructor:
        main.account()
        assert not constructor.call_args.kwargs["in_memory"]
        main.controller()
        assert constructor.call_args.kwargs["bot_token"] == "456:fake"


@pytest.mark.parametrize("is_bot,slot", [(True, False), (False, True)])
def test_wrong_type_never_saved(local, is_bot, slot):
    c = fake(is_bot)
    original = local.read_bytes()
    with pytest.raises(SystemExit):
        asyncio.run(store.remember(c, bot=slot))
    assert original == local.read_bytes()
    c.export_session_string.assert_not_awaited()


@pytest.mark.parametrize("bot", [True, False])
def test_wrong_identity(local, bot):
    os.environ["OWNER_ID"] = "111"
    os.environ["BOT_TOKEN"] = "222:demo"
    c = fake(bot)
    with pytest.raises(SystemExit):
        asyncio.run(store.remember(c, bot=bot))
    c.export_session_string.assert_not_awaited()


def test_compose_restore(local):
    with patch.object(store, "ENV_FILE", Path("data/.env")):
        asyncio.run(store.remember(fake()))
        os.environ["OWNER_ID"] = os.environ["SESSION_STRING"] = ""
        store.load_sessions()
        assert os.environ["SESSION_STRING"] == "sample-personal"
        assert os.environ["OWNER_ID"] == "987"
        assert not dotenv_values(local)["SESSION_STRING"]


@pytest.mark.parametrize("bot", [False, True])
def test_logout_only_selected_session(local, bot):
    asyncio.run(store.remember(fake()))
    asyncio.run(store.remember(fake(True), bot=True))
    args = ["session.py", "--logout"] + (["--bot"] if bot else [])
    client = fake(bot)
    with (
        patch.object(session, "controller" if bot else "account", return_value=client),
        patch("sys.argv", args),
        patch("builtins.input", return_value="LOGOUT"),
    ):
        asyncio.run(session.run())
    client.log_out.assert_awaited_once()
    v = dotenv_values(local)
    assert not v[store.BOT_KEY if bot else store.USER_KEY]
    assert v[store.USER_KEY if bot else store.BOT_KEY]
