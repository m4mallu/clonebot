"""Inline controls. Callback identifiers stay separate from translated display text."""

from pyrogram.types import InlineKeyboardButton as Button
from pyrogram.types import InlineKeyboardMarkup as Keys

from presets import Presets as M
from rules import DEFAULT


def button(text, data):
    return Button(text, callback_data=data)


def home():
    return button(M.BTN_HOME, "start")


def label(delay):
    delay = {"standard": 3, "conservative": 5, "slow": 10}.get(delay, delay)
    return M.AUTO if delay == "auto" else M.SECONDS.format(n=delay)


def delays(current):
    rows = []
    for group in (("auto", 1, 2), (3, 5, 10), (15, 30, 60)):
        rows.append(
            [
                button(
                    (M.SELECTED if label(current) == label(n) else "") + label(n), f"delay_pick {n}"
                )
                for n in group
            ]
        )
    return Keys(rows + [[button(M.CUSTOM, "pad")], [button(M.BTN_SETTINGS, "show"), home()]])


def keypad():
    rows = [[button(str(n), f"digit {n}") for n in range(i, i + 3)] for i in (1, 4, 7)]
    return Keys(
        rows
        + [
            [
                button(M.CLEAR, "digit clear"),
                button("0", "digit 0"),
                button(M.ERASE, "digit erase"),
            ],
            [button(M.SAVE_DELAY, "digit save"), button(M.BTN_CANCEL, "digit cancel")],
        ]
    )


def next_digits(value, action):
    if action == "clear":
        return ""
    if action == "erase":
        return value[:-1]
    if len(action) != 1 or action not in "0123456789":
        raise ValueError(M.INVALID_DELAY)
    new = (value + action).lstrip("0") or "0"
    if len(new) > 9:
        raise ValueError(M.INVALID_DELAY)
    return new


def summary(p):
    return "\n".join(
        M.FIELD_LINE.format(field=M.FIELDS[k], value=display(k, v)) for k, v in p.items()
    )[:3900]


def display(k, v):
    if k == "delay":
        return label(v)
    if k == "mode":
        return M.MODES[v]
    if k == "end" and not v:
        return M.LATEST
    if isinstance(v, bool):
        return M.ON if v else M.OFF
    if k == "types":
        return ", ".join(M.MEDIA[x] for x in v) or M.EMPTY
    if isinstance(v, list):
        return ", ".join(map(str, v)) or M.EMPTY
    return M.EMPTY if v in ("", {}) else str(v)


def advanced(p):
    keys = [
        "caption",
        "replace",
        "remove_urls",
        "index",
        "edits",
        "interval",
        "extensions",
        "sender",
        "min_bytes",
        "max_bytes",
        "since",
        "until",
        "include",
        "exclude",
        "regex",
        "timezone",
    ]
    buttons = [
        button(
            M.FIELDS[k] + (" · " + display(k, p[k]) if isinstance(p[k], bool) else ""),
            ("flip " if isinstance(p[k], bool) else "input ") + k,
        )
        for k in keys
    ]
    return Keys(
        [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
        + [[button(M.BTN_SETTINGS, "show"), home()]]
    )


def parse_value(k, text):
    text = text.strip()
    if k in ("save", "load"):
        if not text:
            raise ValueError(M.INVALID_INPUT)
        return text
    default = DEFAULT[k]
    if text == "-" and k not in ("source", "targets"):
        return default
    if type(default) is int:
        return int(text)
    if isinstance(default, list):
        return [x.strip() for x in text.split(",") if x.strip()]
    if k == "replace":
        result = {}
        for line in text.splitlines():
            old, sep, new = line.partition("=>")
            if not sep or not old:
                raise ValueError(M.REPLACEMENT_HINT)
            result[old] = new
        return result
    if k == "caption" and text == "!":
        return ""
    return text


def inputs(k):
    hint = M.HINTS.get(k, M.GENERIC)
    return M.PROMPT.format(field=M.FIELDS[k], hint=hint)


def pages(items, page):
    rows = [
        [
            button(
                M.JOB_ROW.format(
                    id=j["id"],
                    state=M.STATES.get(j["state"], j["state"]),
                    mode=M.MODES[j["p"]["mode"]],
                    target=j["p"]["target"],
                ),
                "status " + j["id"],
            )
        ]
        for j in items[page * 8 : page * 8 + 8]
    ]
    nav = []
    if page:
        nav.append(button(M.PREV, f"jobs {page - 1}"))
    if len(items) > (page + 1) * 8:
        nav.append(button(M.NEXT, f"jobs {page + 1}"))
    return Keys(rows + [nav + [home()]])
