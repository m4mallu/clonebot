import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from presets import Presets as Msg

TYPES = "document video audio photo voice text animation sticker video_note".split()
DEFAULT = dict(
    source="",
    targets=[],
    start=1,
    end=0,
    types=TYPES,
    extensions=[],
    min_bytes=0,
    max_bytes=0,
    include=[],
    exclude=[],
    regex="",
    sender=0,
    since="",
    until="",
    caption="{original_caption}",
    replace={},
    remove_urls=False,
    delay=3,
    mode="history",
    interval=3600,
    edits=False,
    index=True,
    timezone="UTC",
)


def validate(p):
    if set(p) != set(DEFAULT):
        raise ValueError(Msg.ERR_UNKNOWN_PROFILE_FIELD)
    for k, v in DEFAULT.items():
        if k == "source" and type(p[k]) in (int, str):
            continue
        if k == "delay" and p[k] in ("auto", "standard", "slow", "conservative"):
            continue
        if type(p[k]) is not type(v):
            raise ValueError(Msg.WRONG_TYPE.format(field=k))
        if type(v) is int and p[k] < 0 and k != "sender":
            raise ValueError(k)
    if not p["start"] or p["end"] and p["end"] < p["start"]:
        raise ValueError(Msg.ERR_CHECK_RANGE)
    if p["mode"] not in ("history", "hybrid", "live", "scheduled") or p["interval"] < 30:
        raise ValueError(Msg.ERR_CHECK_MODE_OR_INTERVAL)
    if p["mode"] != "history" and p["end"]:
        raise ValueError(Msg.ERR_USE_END_0_FOR_ONGOING_JOBS)
    if not set(p["types"]) <= set(TYPES):
        raise ValueError(Msg.ERR_UNKNOWN_MEDIA_TYPE)
    for k in ["types", "extensions", "include", "exclude"]:
        if any(type(x) is not str for x in p[k]):
            raise ValueError(k)
    for k in ["since", "until"]:
        if p[k]:
            date.fromisoformat(p[k])
    ZoneInfo(p["timezone"])
    re.compile(p["regex"])
    if any(not isinstance(v, str) for v in p["replace"].values()):
        raise ValueError(Msg.ERR_REPLACE)
    import string

    for _, key, spec, conv in string.Formatter().parse(p["caption"]):
        if key is not None and (
            key not in "filename filesize duration date original_caption username".split()
            or spec
            or conv
        ):
            raise ValueError(Msg.ERR_INVALID_CAPTION_FIELD)
    return p


def parse_chat(value):
    v = str(value).strip()
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if v.startswith(("https://t.me/", "http://t.me/", "t.me/")):
        a = urlparse(v if "://" in v else "https://" + v).path.strip("/").split("/")
        if a[0].startswith("+") or a[0] == "joinchat":
            return "https://t.me/" + "/".join(a)
        if a[0] == "c" and len(a) > 1 and a[1].isdigit():
            return int("-100" + a[1])
        v = a[0]
    if not re.fullmatch(r"@?[a-zA-Z][a-zA-Z0-9_]*", v):
        raise ValueError(Msg.ERR_USE_A_SIGNED_CHAT_ID_USERNAME_OR_T_ME_LINK)
    return v


def kind(m):
    return next((k for k in TYPES if getattr(m, k, None) is not None), "")


def media(m):
    return getattr(m, kind(m), None)


def uid(m):
    return getattr(media(m), "file_unique_id", None)


def size(m):
    return getattr(media(m), "file_size", 0) or 0


def filename(m):
    return getattr(media(m), "file_name", "") or ""


def day(m, p):
    return (
        (m.date or datetime.now(timezone.utc))
        .astimezone(ZoneInfo(p["timezone"]))
        .date()
        .isoformat()
    )


def eligible(m, p):
    if m.empty or m.has_protected_content or kind(m) not in p["types"]:
        return False
    if size(m) < p["min_bytes"] or p["max_bytes"] and size(m) > p["max_bytes"]:
        return False
    if p["extensions"] and Path(filename(m)).suffix.lower().lstrip(".") not in [
        e.lower().lstrip(".") for e in p["extensions"]
    ]:
        return False
    if p["sender"] and getattr(m.from_user or m.sender_chat, "id", None) != p["sender"]:
        return False
    if p["since"] and day(m, p) < p["since"] or p["until"] and day(m, p) > p["until"]:
        return False
    s = str(m.text or m.caption or "") + " " + filename(m)
    return (
        (not p["include"] or any(k.casefold() in s.casefold() for k in p["include"]))
        and not any(k.casefold() in s.casefold() for k in p["exclude"])
        and bool(re.search(p["regex"], s, re.I))
    )


def caption(m, p):
    if kind(m) in ("text", "video_note", "sticker"):
        return None
    if p["caption"] == DEFAULT["caption"] and not p["replace"] and not p["remove_urls"]:
        return None
    s = p["caption"].format(
        filename=filename(m),
        filesize=size(m),
        duration=getattr(media(m), "duration", 0) or 0,
        date=day(m, p),
        original_caption=str(m.caption or ""),
        username=getattr(m.from_user or m.sender_chat, "username", None) or "",
    )
    for a, b in p["replace"].items():
        s = s.replace(a, b)
    if p["remove_urls"]:
        s = re.sub(r"(?:https?://|www\.|t\.me/)\S+", "", s, flags=re.I)
    return s.encode("utf-16-le")[:2048].decode("utf-16-le", "ignore")
