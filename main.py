"""CloneBot v2.0. Start with python main.py."""

import asyncio
import csv
import io
import json
import logging
import os
import secrets
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pyrogram import Client, enums, filters, idle
from pyrogram.crypto import aes
from pyrogram.errors import MessageNotModified
from pyrogram.types import ForceReply
from pyrogram.types import InlineKeyboardButton as Button
from pyrogram.types import InlineKeyboardMarkup as Keys

import interface as ui
from engine import Engine, ProtectedSource, resolve
from presets import Presets as Msg
from rules import DEFAULT, validate
from session_store import BOT_KEY, USER_KEY, load_sessions, remember
from storage import Store

load_sessions()
DB = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/clonebot.db")
TZ = os.getenv("TIMEZONE", "America/Toronto")


def crypto_status():
    """Report the backend actually selected by the installed Pyrofork client."""
    if getattr(aes, "tgcrypto", None) is not None:
        return "TgCrypto active"
    return "Python fallback (run bash setup.sh to install TgCrypto)"


def protection_keys(chat_id):
    return Keys(
        [
            [
                Button(Msg.BTN_RECHECK, callback_data=f"source_check {chat_id}"),
                Button(Msg.BTN_CHANGE_SOURCE, callback_data="source_change"),
            ],
            [
                Button(Msg.BTN_PROTECTION_HOME, callback_data="source_home"),
                Button(Msg.BTN_CLOSE, callback_data="source_close"),
            ],
        ]
    )


def menu():
    return Keys(
        [
            [
                Button(Msg.BTN_MAIN_PREVIEW, callback_data="preview"),
                Button(Msg.BTN_RUN, callback_data="confirm"),
            ],
            [
                ui.button(Msg.FIELDS["source"], "source_change"),
                ui.button(Msg.FIELDS["targets"], "input targets"),
            ],
            [
                ui.button(Msg.FIELDS["start"], "input start"),
                ui.button(Msg.FIELDS["end"], "input end"),
            ],
            [ui.button(Msg.DELAY, "delay"), ui.button(Msg.PROFILES, "profiles")],
            [
                Button(Msg.BTN_JOBS, callback_data="jobs"),
                Button(Msg.BTN_SETTINGS, callback_data="show"),
            ],
            [
                Button(Msg.BTN_STATISTICS, callback_data="stats"),
                Button(Msg.BTN_HELP, callback_data="help"),
                ui.home(),
            ],
        ]
    )


def settings(p):
    rows = [
        [
            Button(Msg.MODES[mode], callback_data='set mode "' + mode + '"')
            for mode in ("history", "live", "hybrid", "scheduled")
        ],
        [
            ui.button(Msg.DELAY + " · " + ui.label(p["delay"]), "delay"),
            ui.button(Msg.ADVANCED, "advanced"),
        ],
        [
            ui.button(Msg.FIELDS["source"], "source_change"),
            ui.button(Msg.FIELDS["targets"], "input targets"),
        ],
        [ui.button(Msg.FIELDS["start"], "input start"), ui.button(Msg.FIELDS["end"], "input end")],
    ]
    types = DEFAULT["types"]
    for i in range(0, len(types), 3):
        rows.append(
            [
                Button(
                    (Msg.SELECTED if k in p["types"] else "") + Msg.MEDIA[k],
                    callback_data="toggle " + k,
                )
                for k in types[i : i + 3]
            ]
        )
    rows.append(
        [
            Button(Msg.BTN_PREVIEW, callback_data="preview"),
            Button(Msg.BTN_HOME, callback_data="start"),
        ]
    )
    return Keys(rows)


def controls(j):
    if j.get("state") == "review":
        return Keys(
            [
                [
                    ui.button(Msg.REVIEW_SKIP, "review " + j["id"] + " skip"),
                    ui.button(Msg.REVIEW_RETRY, "review " + j["id"] + " retry"),
                ],
                [ui.home()],
            ]
        )
    result = Keys(
        [
            [Button(a, callback_data=c + " " + j["id"]) for a, c in row]
            for row in [
                [
                    (Msg.BTN_PAUSE, "pause"),
                    (Msg.BTN_RESUME, "resume"),
                    (Msg.BTN_STOP, "stop"),
                ],
                [
                    (Msg.BTN_REFRESH, "status"),
                    (Msg.BTN_RETRY, "retry"),
                    (Msg.BTN_CSV, "report"),
                ],
            ]
        ]
    )

    result.inline_keyboard.append([ui.home()])
    return result


def dashboard(j):
    p = j["p"]
    elapsed = max(1, time.time() - j["started"])
    rate = j["seen"] * 60 / elapsed
    span = max(1, j.get("end", 0) - p["start"] + 1)
    fraction = min(1, max(0, (j["cursor"] - p["start"] + 1) / span))
    est = int(elapsed * (1 - fraction) / fraction) if fraction else Msg.ETA_UNKNOWN
    filled = int(fraction * 10)
    return Msg.DASHBOARD.format(
        title=Msg.PREVIEW_TITLE if j["preview"] else Msg.COPY_TITLE,
        id=j["id"],
        state=Msg.STATES.get(j["state"], j["state"]),
        source=p["source"],
        target=p["target"],
        topic=p["topic"],
        bar=Msg.BAR_FILLED * filled + Msg.BAR_EMPTY * (10 - filled),
        fraction=fraction,
        cursor=j["cursor"],
        label=Msg.ELIGIBLE if j["preview"] else Msg.COPIED,
        copied=j["copied"],
        size=j["bytes"] / 1048576,
        duplicates=j["duplicates"],
        filtered=j["filtered"],
        failed=len(j["failed"]),
        rate=rate,
        elapsed=int(elapsed),
        eta=est,
        now=datetime.now(ZoneInfo(p["timezone"])),
        review=Msg.REVIEW.format(pending=j["pending"], id=j["id"])
        if j["state"] == "review"
        else "",
        error=j["error"],
        sample=Msg.SAMPLE.format(sample=j["sample"]) if j["preview"] else "",
    )


def account():
    Path("data").mkdir(exist_ok=True)
    saved = os.getenv(USER_KEY, "").strip()
    return Client(
        "local_user",
        api_id=int(os.environ["API_ID"]),
        api_hash=os.environ["API_HASH"],
        workdir="data",
        session_string=saved or None,
        in_memory=bool(saved) or not Path("data/local_user.session").is_file(),
        parse_mode=enums.ParseMode.DISABLED,
        sleep_threshold=0,
    )


def controller():
    saved = os.getenv(BOT_KEY, "").strip()
    return Client(
        "controller",
        api_id=int(os.environ["API_ID"]),
        api_hash=os.environ["API_HASH"],
        bot_token=None if saved else os.environ["BOT_TOKEN"],
        session_string=saved or None,
        in_memory=True,
        parse_mode=enums.ParseMode.DISABLED,
    )


def guard(routes, s, t):
    stack = [t]
    visited = set()
    while stack:
        node = stack.pop()
        if node == s:
            raise ValueError(Msg.ERR_ROUTE_WOULD_FORM_A_LOOP)
        if node not in visited:
            visited.add(node)
            stack.extend(routes.get(node, []))
    routes.setdefault(s, []).append(t)


async def main():
    if any(not os.getenv(k) for k in ("API_ID", "API_HASH", "BOT_TOKEN", "OWNER_ID")):
        raise SystemExit(Msg.ERR_COPY_ENV_EXAMPLE_TO_ENV_AND_FILL_THE_FOUR_REQUIRED_FIELDS_FIRST)
    owner = int(os.environ["OWNER_ID"])
    user = account()
    bot = controller()
    db = Store(DB)
    await db.init()
    await db.bind_owner(owner)
    profile = (await db.all("settings")).get("active", dict(DEFAULT, timezone=TZ))
    validate(profile)

    async def say(s, keys=None):
        return await bot.send_message(owner, s, reply_markup=keys, disable_web_page_preview=True)

    async def notify(j, final=False):
        if not j.get("panel"):
            return
        if j.get("shown") == [j["cursor"], j["state"], j["seen"], len(j["failed"])] and final:
            return
        try:
            await bot.edit_message_text(
                owner,
                j["panel"],
                (Msg.PROTECTED_SOURCE + "\n\n" + Msg.SOURCE_JOB.format(id=j["id"]))
                if j.get("protected_source")
                else dashboard(j),
                reply_markup=protection_keys(j["protected_source"])
                if j.get("protected_source")
                else controls(j),
                disable_web_page_preview=True,
            )
            j["shown"] = [j["cursor"], j["state"], j["seen"], len(j["failed"])]
        except MessageNotModified:
            pass
        except Exception as e:
            logging.warning("Dashboard %s", type(e).__name__)

    eng = Engine(user, db, notify)
    await eng.restore()
    commands = asyncio.Lock()

    async def change(p, stay=False):
        nonlocal confirmation, profile
        confirmation = None
        validate(p)
        await db.save("settings", "active", p)
        profile = p
        if stay:
            return await say(ui.summary(p), settings(p))
        await say(Msg.SETTINGS_SAVED + "\n" + Msg.DELAY + " · " + ui.label(p["delay"]), menu())

    confirmation = None
    source_prompt = None
    pad_id = None
    digits = ""

    async def dispatch(line):
        nonlocal confirmation
        cmd, *args = line.lstrip("/").split()
        cmd = cmd.split("@")[0].lower()
        if cmd in ("start", "help"):
            return await say(
                Msg.START_TEXT.format(help_text=Msg.HELP),
                menu(),
            )
        if cmd == "session":
            return await say(
                Msg.SESSION.format(id=user.me.id, name=user.me.first_name, timezone=TZ), menu()
            )
        if cmd == "profiles":
            names = sorted(await db.all("profile"))
            return await say(
                Msg.PROFILE_LIST.format(names=", ".join(names)[:3600] or Msg.EMPTY),
                Keys(
                    [
                        [
                            ui.button(Msg.FIELDS["save"], "input save"),
                            ui.button(Msg.FIELDS["load"], "input load"),
                        ],
                        [
                            ui.button(Msg.SESSION_BUTTON, "session"),
                            ui.button(Msg.RESET, "reset_prompt"),
                        ],
                        [ui.home()],
                    ]
                ),
            )
        if cmd == "reset_prompt":
            return await say(
                Msg.RESET_CONFIRM,
                Keys([[ui.button(Msg.RESET, "reset"), ui.button(Msg.BTN_CANCEL, "start")]]),
            )
        if cmd == "advanced":
            return await say(ui.summary(profile), ui.advanced(profile))
        if cmd == "flip":
            k = args[0]
            if type(DEFAULT[k]) is bool:
                return await change(dict(profile, **{k: not profile[k]}), True)
        if cmd == "delay":
            return await say(
                Msg.DELAY_MENU.format(value=ui.label(profile["delay"])), ui.delays(profile["delay"])
            )
        if cmd == "delay_pick":
            d = args[0]
            if d in ("auto", "1", "2", "3", "5", "10", "15", "30", "60"):
                return await change(dict(profile, delay=d if d == "auto" else int(d)))
            raise ValueError(Msg.INVALID_DELAY)
        if cmd == "reset":
            return await change(dict(DEFAULT, timezone=TZ))
        if cmd == "toggle":
            choices = list(profile["types"])
            if args[0] in choices:
                choices.remove(args[0])
            else:
                choices.append(args[0])
            return await change(dict(profile, types=choices), True)
        if cmd == "set":
            if args[0] == "mode":
                return await change(dict(profile, mode=json.loads(args[1])), True)
            raise ValueError(Msg.INVALID_INPUT)
        if cmd == "show":
            return await say(
                Msg.SETTINGS_VIEW.format(profile=ui.summary(profile))[:3900],
                settings(profile),
            )
        if cmd == "run":
            raise ValueError(Msg.ERR_EXPIRED_CONFIRMATION)
        if cmd == "approve":
            if not confirmation or confirmation != (args[0], json.dumps(profile)):
                raise ValueError(Msg.ERR_EXPIRED_CONFIRMATION)
            confirmation = None
            cmd = "run"
        if cmd == "confirm":
            confirmation = (secrets.token_hex(6), json.dumps(profile))
            return await say(
                Msg.CONFIRM_COPY.format(targets=profile["targets"])
                + "\n"
                + ui.summary(profile)[:3200],
                Keys(
                    [
                        [
                            Button(Msg.BTN_CONFIRM, callback_data="approve " + confirmation[0]),
                            Button(Msg.BTN_CANCEL, callback_data="show"),
                        ]
                    ]
                ),
            )
        if cmd in ("preview", "run"):
            if not profile["source"] or not profile["targets"]:
                raise ValueError(Msg.ERR_CONFIGURE_NEW_FIRST)
            src = await resolve(user, profile["source"])
            plans = []
            routes = {}
            for j in eng.jobs.values():
                if not j["preview"] and j["state"] not in ("finished", "stopped"):
                    guard(routes, j["p"]["source"], j["p"]["target"])
            for item in profile["targets"]:
                dest, _, topic = str(item).partition("#")
                t = await resolve(user, dest, True)
                if topic and (
                    not topic.isdigit()
                    or int(topic) < 1
                    or not await user.get_forum_topics_by_id(t.id, int(topic))
                ):
                    raise ValueError(Msg.ERR_INVALID_FORUM_TOPIC)
                guard(routes, src.id, t.id)
                plans.append(dict(profile, source=src.id, target=t.id, topic=int(topic or 0)))
            for p in plans:
                panel = await say(Msg.PREPARING.format(target=p["target"]))
                j = await eng.add(p, cmd == "preview")
                j["panel"] = panel.id
                await eng.save(j)
            return
        if cmd == "jobs":
            items = sorted(eng.jobs.values(), key=lambda x: x["started"], reverse=True)
            page = int(args[0]) if args else 0
            return await say(Msg.JOB_LIST if items else Msg.NO_JOBS, ui.pages(items, page))
        if cmd == "stats":
            items = [j for j in eng.jobs.values() if not j["preview"]]
            return await say(
                Msg.STATS.format(
                    jobs=len(items),
                    copies=sum(j["copied"] for j in items),
                    failures=sum(len(j["failed"]) for j in items),
                    size=sum(j["bytes"] for j in items),
                ),
                menu(),
            )
        j = eng.jobs[args[0]]
        if cmd == "report":
            f = io.StringIO()
            w = csv.writer(f)
            w.writerow(Msg.REPORT_COLUMNS)
            w.writerow(
                [
                    j["id"],
                    j["p"]["source"],
                    j["p"]["target"],
                    j["copied"],
                    j["duplicates"],
                    j["filtered"],
                    j["bytes"],
                ]
            )
            w.writerow(Msg.FAILURE_COLUMNS)
            w.writerows(j["failed"].items())
            data = io.BytesIO(f.getvalue().encode())
            data.name = "clone-" + j["id"] + ".csv"
            return await bot.send_document(owner, data)
        if cmd == "status":
            return await say(dashboard(j), controls(j))
        if cmd in ("pause", "stop") and j["state"] in ("queued", "running", "paused", "error"):
            j["state"] = "paused" if cmd == "pause" else "stopped"
        elif cmd == "review" and j["state"] == "review" and args[1] in ("retry", "skip"):
            if args[1] == "skip":
                j["cursor"] = max(j["cursor"], max(j["pending"]))
                j["retry"] = [x for x in j["retry"] if x not in j["pending"]]
                for x in j["pending"]:
                    j["failed"].pop(str(x), None)
            j["pending"] = []
            j["state"] = "paused"
        elif (cmd == "resume" and j["state"] in ("paused", "error")) or (
            cmd == "retry" and j["failed"] and j["state"] in ("finished", "paused", "queued")
        ):
            if j["pending"] or eng.active == j["id"]:
                raise ValueError(Msg.ERR_WAIT_FOR_THE_CURRENT_OPERATION)
            if cmd == "retry":
                j["retry"] = list(map(int, j["failed"]))
            j.update(state="queued", next=0, error="")
        else:
            raise ValueError(Msg.ERR_UNAVAILABLE_FOR_THIS_JOB_STATE_TRY_STATUS_ID)
        await eng.save(j)
        await say(dashboard(j), controls(j))

    async def handle(line, *, panel=None, reply_id=None):
        nonlocal source_prompt, confirmation, pad_id, digits
        async with commands:
            try:
                if reply_id is not None:
                    if not source_prompt or source_prompt[0] != reply_id:
                        return
                    field = source_prompt[1]
                    value = ui.parse_value(field, line)
                    if field == "source":
                        src = await resolve(user, value)
                        for item in profile["targets"]:
                            dest = await resolve(user, str(item).partition("#")[0], True)
                            if src.id == dest.id:
                                raise ValueError(Msg.SOURCE_CONFLICT)
                        value = src.id
                    if field == "targets":
                        if not value:
                            raise ValueError(Msg.INVALID_INPUT)
                        for item in value:
                            dest, _, topic = item.partition("#")
                            target = await resolve(user, dest, True)
                            if target.id == profile["source"]:
                                raise ValueError(Msg.SOURCE_CONFLICT)
                            if topic and (not topic.isdigit() or int(topic) < 1):
                                raise ValueError(Msg.ERR_INVALID_FORUM_TOPIC)
                    if field == "save":
                        await db.save("profile", value, profile)
                        await say(Msg.PROFILE_SAVED.format(name=value), menu())
                    elif field == "load":
                        await change((await db.all("profile"))[value])
                    else:
                        await change(dict(profile, **{field: value}))
                    source_prompt = None
                    return
                if panel is not None and line.startswith("digit "):
                    if pad_id is None or panel.id != pad_id:
                        raise ValueError(Msg.EXPIRED)
                    action = line.split()[1]
                    if action == "cancel":
                        pad_id = None
                        return await panel.edit_text(
                            Msg.DELAY_MENU.format(value=ui.label(profile["delay"])),
                            reply_markup=ui.delays(profile["delay"]),
                        )
                    if action == "save":
                        if not digits:
                            raise ValueError(Msg.INVALID_DELAY)
                        pad_id = None
                        await change(dict(profile, delay=int(digits)))
                        try:
                            await panel.edit_reply_markup(reply_markup=None)
                        except Exception as exc:
                            logging.warning("Keypad %s", type(exc).__name__)
                        return
                    new = ui.next_digits(digits, action)
                    if new != digits:
                        await panel.edit_text(
                            Msg.KEYPAD.format(value=new or Msg.EMPTY), reply_markup=ui.keypad()
                        )
                        digits = new
                    return
                if not line.startswith("approve "):
                    confirmation = None
                source_prompt = pad_id = None
                if line == "pad":
                    digits = ""
                    pad_id = (await say(Msg.KEYPAD.format(value=Msg.EMPTY), ui.keypad())).id
                    return
                if line == "source_change" or line.startswith("input "):
                    k = "source" if line == "source_change" else line.split()[1]
                    prompt = Msg.SOURCE_PROMPT if k == "source" else ui.inputs(k)
                    source_prompt = ((await say(prompt, ForceReply())).id, k)
                    return
                if line == "source_close":
                    return await panel.delete()
                if line == "source_home":
                    return await dispatch("start")
                if line.startswith("source_check "):
                    src = await resolve(user, int(line.split()[1]))
                    return await say(Msg.SOURCE_CLEAR.format(source=src.id), menu())
                await dispatch(line.strip())
            except ProtectedSource as exc:
                confirmation = source_prompt = None
                await say(Msg.PROTECTED_SOURCE, protection_keys(exc.chat_id))
            except Exception as e:
                await say(
                    str(e)[:180]
                    if isinstance(e, ValueError)
                    else Msg.ERROR.format(error=type(e).__name__),
                    menu(),
                )

    @bot.on_message(filters.private & filters.user(owner))
    async def message(_, m):
        if m.forward_origin:
            obj = m.forward_origin
            chat = getattr(obj, "chat", None) or getattr(obj, "sender_chat", None)
            return await say(
                Msg.FORWARDED.format(
                    chat=getattr(chat, "id", Msg.HIDDEN),
                    message=getattr(obj, "message_id", Msg.HIDDEN),
                )
            )
        if m.text and str(m.text).split("@", 1)[0].strip() == "/start":
            await handle("start")
        elif m.text and str(m.text).startswith("/") and not m.reply_to_message_id:
            await say(Msg.HELP, menu())
        elif m.text and m.reply_to_message_id:
            await handle(str(m.text), reply_id=m.reply_to_message_id)

    @bot.on_callback_query(filters.user(owner))
    async def callback(_, cb):
        await cb.answer()
        if cb.message and cb.message.chat.id == owner:
            await handle(cb.data, panel=cb.message)

    @user.on_edited_message()
    async def edited(_, m):
        for j in list(eng.jobs.values()):
            p = j["p"]
            if (
                p["edits"]
                and p["source"] == m.chat.id
                and not j["preview"]
                and p["mode"] != "history"
                and j["state"] in ("running", "queued", "paused")
                and m.id not in j["edits"]
            ):
                j["edits"].append(m.id)
                await eng.save(j)

    try:
        async with user:
            if user.me.is_bot or user.me.id != owner:
                raise SystemExit(Msg.ERR_OWNER_ID_MUST_MATCH_THE_LOCAL_USER_ACCOUNT)
            await remember(user)
            async with bot:
                await remember(bot, bot=True)
                print(
                    f"@{bot.me.username} ready. CloneBot v2.0 • {crypto_status()} • Send /start.",
                    flush=True,
                )
                worker = asyncio.create_task(eng.worker())
                stop = asyncio.create_task(idle())
                done, pending = await asyncio.wait(
                    [worker, stop], return_when=asyncio.FIRST_COMPLETED
                )
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                for task in done:
                    task.result()
    finally:
        await db.close()


if __name__ == "__main__":
    # Keep Pyrofork and both clients on the same event loop.
    asyncio.get_event_loop().run_until_complete(main())
