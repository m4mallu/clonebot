"""CloneBot English message presets. Edit values, keep keys and {placeholders} intact.
Restart after saving. Telegram messages use plain text. Use {{ and }} for literal braces
in format templates. Button labels are independent of their callback data.
"""


class Presets:
    # Welcome and commands
    START_TEXT = "CloneBot v2.0\n{help_text}"
    HELP = (
        "Choose Source and Targets, then set the range and delay. "
        "Use Settings for filters, captions and scheduling. Preview before you run. "
        "Jobs shows saved and active jobs. Forward a channel post here to see its IDs."
    )
    # Profiles and jobs
    SESSION = "Account {id} • {name} • {timezone}"
    SETTINGS_SAVED = "Settings saved. Select Preview when ready."
    PROFILE_SAVED = "Saved {name}"
    SETTINGS_VIEW = "{profile}"
    CONFIRM_COPY = "Send using current settings? {targets}"
    PREPARING = "Preparing {target}"
    JOB_ROW = "{id} {state} {mode} → {target}"
    NO_JOBS = "No jobs"
    STATS = "{jobs} jobs • {copies} copies • {failures} failures • {size} bytes"
    FORWARDED = "Chat {chat} • ID {message}"
    HIDDEN = "hidden"
    ERROR = "{error} • Check Help and chat access."
    REPORT_COLUMNS = ["job", "source", "target", "copied", "duplicates", "filtered", "bytes"]
    FAILURE_COLUMNS = ["failed_id", "reason"]

    # Progress panel
    PREVIEW_TITLE = "Preview"
    COPY_TITLE = "CloneBot"
    ELIGIBLE = "Eligible"
    COPIED = "Copied"
    BAR_FILLED = "█"
    BAR_EMPTY = "░"
    ETA_UNKNOWN = "?"
    REVIEW = "Pending {pending} • Check delivery before choosing an action.\n"
    SAMPLE = "\nSample: {sample}"
    DASHBOARD = (
        "{title} • {id} • {state}\n{source} → {target} / {topic}\n"
        "{bar} {fraction:.0%} | ID {cursor}\n"
        "{label} {copied}  •  {size:.1f} MiB\n"
        "Duplicates {duplicates} | Filtered {filtered} | Failed {failed}\n"
        "{rate:.1f}/min • {elapsed}s • ETA ~{eta}s\n"
        "{now:%Y-%m-%d %H:%M %Z}\n{review}{error}{sample}"
    )
    SELECTED = "✓ "
    # Change the values on the right only.
    STATES = {
        "queued": "queued",
        "running": "running",
        "paused": "paused",
        "stopped": "stopped",
        "review": "review",
        "error": "error",
        "finished": "finished",
    }
    MODES = {"history": "history", "live": "live", "hybrid": "hybrid", "scheduled": "scheduled"}
    DELAYS = {
        "auto": "auto",
        "standard": "standard",
        "conservative": "conservative",
        "slow": "slow",
    }
    MEDIA = {
        "document": "document",
        "video": "video",
        "audio": "audio",
        "photo": "photo",
        "voice": "voice",
        "text": "text",
        "animation": "animation",
        "sticker": "sticker",
        "video_note": "video_note",
    }

    # Inline keyboards
    BTN_MAIN_PREVIEW = "🔍 Preview"
    BTN_RUN = "▶ Run"
    BTN_JOBS = "Jobs"
    BTN_SETTINGS = "Settings"
    BTN_STATISTICS = "Statistics"
    BTN_HELP = "Help"
    BTN_PREVIEW = "Preview"
    BTN_HOME = "Home"
    BTN_CONFIRM = "Confirm copy"
    BTN_CANCEL = "Cancel"
    BTN_PAUSE = "Pause"
    BTN_RESUME = "Resume"
    BTN_STOP = "Stop"
    BTN_REFRESH = "Refresh"
    BTN_RETRY = "Retry failed"
    BTN_CSV = "CSV"

    # Validation and access errors
    ERR_COPY_ENV_EXAMPLE_TO_ENV_AND_FILL_THE_FOUR_REQUIRED_FIELDS_FIRST = (
        "Copy .env.example to .env and fill the four required fields first."
    )
    ERR_ROUTE_WOULD_FORM_A_LOOP = "Route would form a loop"

    ERR_EXPIRED_CONFIRMATION = "Expired confirmation"
    ERR_CONFIGURE_NEW_FIRST = "Choose Source and Targets first."
    ERR_OWNER_ID_MUST_MATCH_THE_LOCAL_USER_ACCOUNT = "OWNER_ID must match the local user account."
    ERR_INVALID_FORUM_TOPIC = "Invalid forum topic"
    ERR_UNAVAILABLE_FOR_THIS_JOB_STATE_TRY_STATUS_ID = (
        "Unavailable for this job state. Refresh the job."
    )
    ERR_WAIT_FOR_THE_CURRENT_OPERATION = "Wait for the current operation"
    ERR_JOIN_THE_CHAT_WITH_THE_SESSION_ACCOUNT_FIRST = (
        "Join the chat with the session account first"
    )
    ERR_ONLY_JOINED_GROUPS_AND_CHANNELS_ARE_SUPPORTED = (
        "Only joined groups and channels are supported"
    )
    # Protected source notice and keyboard
    PROTECTED_SOURCE = (
        "🔒 Content Protection Enabled\n\n"
        "The selected source chat restricts forwarding and saving content. "
        "Cloning cannot proceed while this restriction is enabled.\n\n"
        "Please contact the source chat administrator or select another source chat."
    )
    BTN_RECHECK = "🔄 Recheck"
    BTN_CHANGE_SOURCE = "📥 Change Source"
    BTN_PROTECTION_HOME = "🏠 Home"
    BTN_CLOSE = "❌ Close"
    SOURCE_CLEAR = (
        "Content protection is off for {source}. Check your settings and preview before copying."
    )
    SOURCE_PROMPT = (
        "Reply to this message with a new source username, signed chat ID or Telegram link. "
        "This changes the active settings only. Check the message range before copying. "
        "Tap Home to cancel."
    )
    SOURCE_CANCELLED = "Source change cancelled."
    SOURCE_JOB = "Job {id} is on hold. Recheck access before selecting Resume in Jobs."
    SOURCE_CONFLICT = "Choose a source different from your destination."

    ERR_UNCONFIRMED_DELIVERY = "Unconfirmed delivery"
    ERR_TARGET_REQUIRES_OWNER_OR_ADMINISTRATOR = "Target requires owner or administrator"
    ERR_MISSING_CHANNEL_POSTING_RIGHTS = "Missing channel posting rights"
    ERR_HISTORY_DID_NOT_ADVANCE = "History did not advance"
    ERR_SAME_SOURCE_AND_TARGET = "Same source and target"
    ERR_CHAT_MISSING_FROM_THIS_ACCOUNT_S_DIALOGS = "Chat missing from this account's dialogs"
    ERR_UNKNOWN_PROFILE_FIELD = "Unknown profile field"
    ERR_CHECK_RANGE = "Check range"
    ERR_CHECK_MODE_OR_INTERVAL = "Check mode or interval"
    ERR_USE_END_0_FOR_ONGOING_JOBS = "Use end 0 for ongoing jobs"
    ERR_UNKNOWN_MEDIA_TYPE = "Unknown media type"
    ERR_REPLACE = "replace"
    ERR_USE_A_SIGNED_CHAT_ID_USERNAME_OR_T_ME_LINK = "Use a signed chat ID, username or t.me link"
    ERR_INVALID_CAPTION_FIELD = "Invalid caption field"
    ERR_USE_A_SEPARATE_DATABASE_FOR_THIS_TELEGRAM_ACCOUNT = (
        "Use a separate database for this Telegram account"
    )
    WRONG_TYPE = "{field} has the wrong JSON type"

    # Button-driven setup
    DELAY = "⏱ Delay"
    CUSTOM = "🔢 Custom Delay"
    AUTO = "Auto"
    SECONDS = "{n} s"
    DELAY_MENU = "⏱ Copy delay\nCurrent setting: {value}\nChoose a delay between posts or albums. Telegram may require longer waits."
    KEYPAD = "🔢 Custom Delay\n\n{value} seconds\n\nTap digits, then Save. Zero removes the extra delay. Telegram limits still apply."
    SAVE_DELAY = "✅ Save"
    CLEAR = "Clear"
    ERASE = "⌫"
    INVALID_DELAY = "Enter up to nine digits using the keypad."
    EXPIRED = "This keypad has expired. Open Delay again."
    ADVANCED = "More settings"
    LATEST = "Latest"
    ON = "On"
    OFF = "Off"
    EMPTY = "—"
    FIELD_LINE = "{field} · {value}"
    FIELDS = dict(
        source="Source",
        targets="Targets",
        start="From ID",
        end="To ID",
        types="Media types",
        extensions="Extensions",
        min_bytes="Min bytes",
        max_bytes="Max bytes",
        include="Include words",
        exclude="Exclude words",
        regex="Regex",
        sender="Sender ID",
        since="From date",
        until="To date",
        caption="Caption",
        replace="Replace text",
        remove_urls="Remove URLs",
        delay="Delay",
        mode="Mode",
        interval="Interval",
        edits="Sync edits",
        index="Index target",
        timezone="Time zone",
        save="Save profile",
        load="Load profile",
    )
    PROMPT = "{field}\n{hint}\nReply directly to this message or tap Home on the menu to cancel."
    GENERIC = "Reply with a value. A single dash restores the default."
    REPLACEMENT_HINT = "Enter one replacement per line, e.g. old=>new. A single dash clears all."
    HINTS = dict(
        targets="Enter a username, signed chat ID or link. Separate multiple targets with commas. Append #45 for topic 45.",
        start="Enter the first message ID (1 or higher).",
        end="Enter the last ID or 0 for latest. Ongoing modes require 0.",
        interval="Enter the interval in seconds (at least 30).",
        since="Use YYYY-MM-DD or a dash to clear.",
        until="Use YYYY-MM-DD or a dash to clear.",
        extensions="Enter extensions separated by commas or a dash to clear.",
        include="Enter keywords separated by commas or a dash to clear.",
        exclude="Enter keywords separated by commas or a dash to clear.",
        caption="Enter a caption or template, e.g. {filename}. Use ! to strip captions or - to restore originals.",
        replace=REPLACEMENT_HINT,
        timezone="Enter a time zone such as America/Toronto.",
        save="Enter a profile name. An existing name will be overwritten.",
        load="Enter the name of a saved profile.",
    )
    INVALID_INPUT = "Please check the value and try again."
    PROFILES = "Profiles"
    PROFILE_LIST = "Saved profiles\n{names}"
    RESET = "Reset settings"
    RESET_CONFIRM = (
        "Reset the active settings? Existing jobs and saved profiles will stay unchanged."
    )
    SESSION_BUTTON = "Session"
    REVIEW_SKIP = "Already delivered"
    REVIEW_RETRY = "Retry delivery"
    JOB_LIST = "Select a job to view its progress and controls."
    PREV = "◀"
    NEXT = "▶"
