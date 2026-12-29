# v2.0

CloneBot saves authenticated personal and bot sessions separately in a private .env file. Existing local user sessions can be imported on launch. Never publish the configured .env or data directory.

Set up a copy job from Telegram with a single command, `/start`. Select the source and destinations, check a preview and confirm when you are ready to post.

- Run `bash setup.sh` on Ubuntu to prepare Python, configure the account and launch the bot in one step.
- Install the native TgCrypto accelerator automatically and see the active backend at startup.
- Choose a preset delay or enter an exact number of seconds on the keypad ([#87](https://github.com/m4mallu/clonebot/issues/87)).
- Use full signed chat IDs and retry lookup through the account’s dialogs for private groups ([#144](https://github.com/m4mallu/clonebot/issues/144)).
- Copy a range, follow new posts, combine both modes or run at intervals.
- Save profiles, filter media, customize captions and export job reports.
- Resume interrupted jobs and review uncertain deliveries before retrying.

**Upgrade notice** · Sending is always enabled. Existing `ALLOW_SEND=false` settings are ignored. Preview leaves the destination untouched. New copy jobs use Run → Confirm copy. Stop unwanted jobs before reusing a local beta database because queued jobs may resume on startup.

Back up the previous installation and follow the README upgrade instructions. Users of the original GitHub version should start with a new database. Legacy target CSV indexes can be imported separately.
