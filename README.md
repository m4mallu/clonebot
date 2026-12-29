<div align="center">

<img src="assets/clonebot.png" width="120" alt="CloneBot logo">

# CloneBot v2.0

**Copy Telegram posts and albums between chats you manage, directly from Telegram.**

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pyrofork](https://img.shields.io/badge/Pyrofork-2.3.69-269BD7?logo=telegram&logoColor=white)](https://pypi.org/project/pyrofork/2.3.69/)
[![TgCrypto](https://img.shields.io/badge/TgCrypto-1.2.8-086C5C)](https://pypi.org/project/tgcrypto-pyrofork/1.2.8/)
[![License](https://img.shields.io/badge/License-GPL%20v3-26855B)](LICENSE)

[**Download latest release**](https://github.com/m4mallu/clonebot/releases/latest) · [Installation](#installation-on-ubuntu) · [Docker](#docker) · [Report an issue](https://github.com/m4mallu/clonebot/issues)

</div>

Send **`/start`** in a private chat with your bot. Choose a source, select one or more destinations, then preview the posts before you copy them. Inline buttons handle the workflow, including custom delays, filters, saved profiles and job recovery.

> [!IMPORTANT]
> **Preview** scans without publishing to the destination. **Run → Confirm copy** starts a new copy job. Previously queued or interrupted jobs can resume on startup. [Read the upgrade notes](#upgrading) before reusing a database.

## What's new in v2.0

| Feature | What you can do |
| --- | --- |
| TgCrypto | Setup installs the native accelerator and checks that Pyrofork loaded it. |
| Button controls | Use one slash command, then tap buttons and reply to prompts. |
| Custom delay | Pick a preset or enter seconds using the built-in keypad. |
| Private chats | Use full signed IDs for private groups and channels your account can access. |
| Batch processing | Read up to 100 source message IDs at a time and skip gaps. |
| Media and captions | Keep eligible albums together, filter posts and customize captions. |
| Duplicate detection | Index target media and remember successfully copied source messages. |
| Recovery | Pause, resume, review uncertain deliveries, retry failures and export CSV reports. |
| Local storage | Start with SQLite or connect a dedicated PostgreSQL database. |

## Installation on Ubuntu

### 1. Clone the repository

```bash
git clone https://github.com/m4mallu/clonebot.git
cd clonebot
```

Already cloned the repository or downloaded the v2.0 ZIP? Open a terminal in the folder containing `setup.sh` and continue with step 2.

### 2. Create and edit your .env file

Copy the sample file [`.env.example`](.env.example) to `.env`. The first command preserves an existing configuration.

```bash
cp -n .env.example .env
chmod 600 .env
nano .env
```

### 3. Configure your Telegram credentials

Fill in the first three values. For a fresh installation, leave the owner ID and both session fields blank. In Nano, press **Ctrl+O**, then **Enter** to save and **Ctrl+X** to exit.

<table>
<thead>
<tr>
<th width="215">Variable</th>
<th width="145">&nbsp;First&nbsp;setup&nbsp;</th>
<th>Where to get it or what to enter</th>
</tr>
</thead>
<tbody>
<tr>
<td><code>API_ID</code></td>
<td align="center">Required</td>
<td>Numeric application ID from <a href="https://my.telegram.org/apps">Telegram API tools</a></td>
</tr>
<tr>
<td><code>API_HASH</code></td>
<td align="center">Required</td>
<td>API hash for the same Telegram application</td>
</tr>
<tr>
<td><code>BOT_TOKEN</code></td>
<td align="center">Required</td>
<td>Token from <a href="https://t.me/BotFather">@BotFather</a> for your bot</td>
</tr>
<tr>
<td><code>OWNER_ID</code></td>
<td align="center">Automatic</td>
<td>Setup saves your personal Telegram ID. An existing ID must match the account you sign in with.</td>
</tr>
<tr>
<td><code>SESSION_STRING</code></td>
<td align="center">Automatic</td>
<td>Personal account session</td>
</tr>
<tr>
<td><code>BOT_SESSION_STRING</code></td>
<td align="center">Automatic</td>
<td>Bot session</td>
</tr>
<tr>
<td><code>DATABASE_URL</code></td>
<td align="center">Optional</td>
<td>Defaults to <code>sqlite+aiosqlite:///data/clonebot.db</code></td>
</tr>
<tr>
<td><code>TIMEZONE</code></td>
<td align="center">Optional</td>
<td>Defaults to <code>America/Toronto</code></td>
</tr>
</tbody>
</table>

> [!CAUTION]
> Keep your `.env`, login codes, sessions and database private. Never commit them to GitHub.

### 4. Run the setup script

```bash
bash setup.sh
```

Run this as your normal Ubuntu user. Setup prepares Python 3.11 or 3.12, creates and activates the virtual environment, installs dependencies, verifies TgCrypto and starts CloneBot. Ubuntu may ask for your sudo password to install missing packages.

If you left any required credentials blank, enter them when prompted. The API hash and bot token stay hidden as you type.

### 5. Sign in to Telegram

CloneBot uses two accounts. The bot displays the controls, and your personal account reads and copies posts.

- **Bot sign-in** uses `BOT_TOKEN` from `.env` automatically.
- **Personal sign-in** requires your mobile number. At the `Enter phone number or bot token` prompt, enter **your phone number** with the country code. Use `+1` for the US or `+91` for India. Enter the login code from Telegram, then your two-step verification password if prompted.

When the terminal says the bot is ready, keep it open and send **`/start`** to your bot in a private chat from the same personal account.

Press **Ctrl+C** to stop CloneBot. Run `bash setup.sh` again to restart it. For offline development checks, run `bash setup.sh --check`.

## Your first copy

Use two test channels you control. Put a few text posts, photos and an album in the source.

1. Tap **Source** and reply with a username, full signed ID or Telegram link. Join a private source first.
2. Tap **Targets** and reply with the destination. Your account must be an owner or administrator with posting rights.
3. Choose **From ID → 1** and **To ID → 20** for a small test. Both ends are inclusive. A post link selects a chat. Set the range separately.
4. Choose **Delay → Custom Delay → 1 → 8 → Save** for an 18-second delay.
5. Tap **Preview**. Check the destination, eligible count, duplicates and sample. A preview saves local index information and may show content to the owner.
6. Tap **Run**, review the settings and select **Confirm copy**. Open **Jobs** to follow progress.

To check duplicate detection, preview the same range again after the job finishes. Previously mapped posts should now appear as duplicates.

## Copy modes

| Mode | First scan | After the scan |
| --- | --- | --- |
| **History** | Selected message range | Finishes at the captured endpoint |
| **Live** | Starts after the newest ID at job creation | Checks for new posts about every 10 seconds |
| **Hybrid** | Copies existing history | Continues checking for new posts |
| **Scheduled** | Runs immediately | Repeats after the selected interval, minimum 30 seconds |

Use **To ID → 0** for the latest message and all ongoing modes. Live previews often have zero eligible posts. Use History to inspect a sample.

One worker processes jobs sequentially. A long job can delay other checks. The **Delay** setting applies after an eligible post or album attempt. **Interval** controls scheduled scans. Telegram's required wait times apply even with a custom delay of zero.

## Customize a job

| Control | Options |
| --- | --- |
| **Targets** | Separate destinations with commas. Append `#45` to select forum topic 45. Each destination gets a job. |
| **Settings** | Select mode and toggle documents, videos, audio, photos, voice, text, animations, stickers and video notes. |
| **More settings** | Filter by extension, byte size, sender ID, date, keywords or regular expression. Dates use `YYYY-MM-DD`. |
| **Delay** | Auto, 1, 2, 3, 5, 10, 15, 30 or 60 seconds, plus a custom keypad. Auto adjusts to observed copy latency. |
| **Profiles** | Save and load named configurations, view the session or reset active settings. Existing jobs retain their settings. |
| **Jobs** | Refresh, pause, resume, stop, retry failures or download a CSV report. Stop leaves delivered posts in place. |

### Caption example

Open **Settings → More settings → Caption** and reply with a template.

```text
{filename}
{original_caption}

{date} • {filesize} bytes
```

Other placeholders include `{duration}` and `{username}`. Reply with `!` to remove media captions or `-` to restore the original. Custom captions use plain text. Enter one replacement per line in **Replace text**, such as `Old name=>New name`.

For bot messages and button labels, edit the `Presets` class in [presets.py](presets.py). Preserve template placeholders and dictionary keys, then restart the bot.

## Upgrading

1. Stop the old process. Back up the project, database and session privately. Extract v2.0 into a fresh folder.
2. **Coming from Beta 5 or the first v2.0 package?** Before running setup, transfer your private `.env` and `data/` directory if you want to keep your settings and jobs. Pause or stop unwanted jobs in the old installation before transferring its database.
3. **Coming from the original GitHub implementation?** Start with a fresh database and recreate your settings. Use the optional CSV importer below for a legacy target index. The old SQL settings and jobs are not migrated automatically.
4. Run one instance per database and user session. Check **Jobs** after startup. If you want a clean test, use a fresh database.

## Docker

Create `.env` from [.env.example](.env.example) and fill in your API credentials and token. Run the session helper interactively.

```bash
cp -n .env.example .env
nano .env
docker compose build
docker compose run --rm clonebot python session.py
```

The helper saves a missing owner ID in the named volume. Keep the two session fields blank in the host configuration. Compose stores generated values in `/app/data/.env` inside the volume. Start the container with the following commands.

```bash
docker compose up -d
docker compose logs -f
```

Stop with `docker compose down`. The named volume holds the local database and session. Keep the volume when upgrading. For PostgreSQL, use a dedicated database and an async URL such as `postgresql+asyncpg://user:password@host:5432/clonebot`.

## Reliability and limits

- **Protected content** is excluded. A protected source displays Recheck, Change Source, Home and Close. Recheck never starts a copy.
- **Interrupted jobs** can resume from saved progress. For an uncertain delivery, check the destination first. Choose **Already delivered** or **Retry delivery**, then **Resume**. Check partial albums manually.
- **Duplicates** are detected using media identifiers across the destination and a source message map. Separate text posts with identical wording are allowed. External deletions can leave stale records.
- **Albums** may split across live scans or when the selected range includes only some members. A single eligible item is copied individually.
- **Sync edits** handles incoming text and caption edits on mapped posts while connected. Offline edits, deletions and media replacements are not mirrored.
- **Pause and Stop** take effect at checkpoints. Active requests and server waits may finish first. Transfer sizes and time estimates are approximate.

Use CloneBot only for content you have permission to copy.

<details>
<summary><strong>Local maintenance and legacy CSV import</strong></summary>

Stop the bot first. Replace the example target ID with your own. Run only the operation you need.

| Operation | Command |
| --- | --- |
| Rebuild the media index and prepare a duplicate review | `.venv/bin/python maintenance.py -1002345678901` |
| Import a legacy CSV of unique media IDs | `.venv/bin/python maintenance.py -1002345678901 --import-csv ./old-index.csv` |
| Revoke the local Telegram session | `.venv/bin/python session.py --logout` |

Index rebuilding retains the source message map. Legacy entries are used for skipping only. Duplicate removal is manual and permanent. Back up the target and review the generated JSON before using `--purge`. The tool rescans, checks the proposed IDs and asks you to type a confirmation phrase. Normal cloning never deletes duplicates.

</details>

<details>
<summary><strong>Development and offline tests</strong></summary>

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
```

The tests use simulated Telegram responses and SQLite. Live Telegram, Docker, PostgreSQL and destructive maintenance need separate verification.

| File | Responsibility |
| --- | --- |
| [session_store.py](session_store.py) | Account checks and private session storage |
| [main.py](main.py) | Owner checks, Telegram handlers and job routing |
| [interface.py](interface.py) | Settings, keypad and job navigation |
| [presets.py](presets.py) | English messages and labels |
| [engine.py](engine.py) | Scanning, copy operations, retries and scheduling |
| [rules.py](rules.py) | Filters, chat parsing and captions |
| [storage.py](storage.py) | SQLite and PostgreSQL persistence |

</details>

## Disclaimer

> [!WARNING]
> **Use CloneBot at your own risk.** Using CloneBot to transfer files in violation of Telegram’s rules, including sending spam or flooding chats, can lead to account restrictions or a permanent ban.
>
> You are responsible for how you use CloneBot. To the extent permitted by law, the repository owner and contributors accept no responsibility for account restrictions, bans or other losses resulting from your use of the software.
>
> [Telegram Terms of Service](https://telegram.org/tos) · [Telegram API guidelines](https://core.telegram.org/api/obtaining_api_id)

---

Developed by [M4Mallu](https://github.com/m4mallu) · [Alien Projects](https://t.me/Alienprojectsofficial) · [GPL v3](LICENSE)
