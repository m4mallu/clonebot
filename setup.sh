#!/usr/bin/env bash
# CloneBot v2.0 | Ubuntu bootstrap and launcher
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
case "${1:-}" in
  ""|--check) ;;
  *) echo 'Usage: bash setup.sh [--check]' >&2; exit 2 ;;
esac
if (( EUID == 0 )); then
  echo 'Run bash setup.sh as your normal Ubuntu user. Only package installation uses sudo.' >&2
  exit 1
fi
[[ -f main.py && -f requirements.txt && -f .env.example ]] || {
  echo 'Place setup.sh in the extracted CloneBot folder next to main.py.' >&2
  exit 1
}
unset PYTHONHOME PYTHONPATH
export PYTHONNOUSERSITE=1 PIP_DISABLE_PIP_VERSION_CHECK=1

supported() {
  "$1" -c 'import sys; sys.exit(sys.version_info[:2] not in ((3,11),(3,12)))' 2>/dev/null
}
usable() {
  [[ -x .venv/bin/python && -f .venv/bin/activate ]] &&
    supported .venv/bin/python &&
    .venv/bin/python -c 'import sys,pathlib,pip;sys.exit(pathlib.Path(sys.prefix).resolve()!=pathlib.Path(".venv").resolve())' >/dev/null 2>&1
}
install_system() {
  echo "Installing Ubuntu packages: $*"
  sudo apt-get update && sudo apt-get install -y "$@"
}
create_env() {
  local py version
  for py in python3.12 python3.11 python3; do
    if command -v "$py" >/dev/null && supported "$py"; then
      version=$("$py" -c 'import sys;print("%d.%d"%sys.version_info[:2])')
      if ! "$py" -c 'import venv, ensurepip' 2>/dev/null; then
        install_system "python${version}-venv" || continue
      fi
      if "$py" -m venv .venv && usable; then return 0; fi
      echo 'Retrying with an isolated Python installation.'
      break
    fi
  done
  echo 'Preparing Python 3.12 for CloneBot without changing the system Python.'
  local -a runner
  if command -v uv >/dev/null; then
    runner=(uv)
  else
    if ! command -v pipx >/dev/null; then
      install_system python3-venv pipx
    fi
    runner=(pipx run uv)
  fi
  if [[ -e .venv ]]; then
    mv -- .venv "$(mktemp -d .venv-incomplete.XXXXXXXX)/"
  fi
  "${runner[@]}" venv --python 3.12 --seed .venv
}
if ! usable; then
  if [[ -e .venv || -L .venv ]]; then
    backup=$(mktemp -d .venv-backup.XXXXXXXX)
    mv -- .venv "$backup/"
    echo "Previous incompatible environment saved in $backup"
  fi
  create_env
fi
usable || { echo 'Could not prepare Python 3.11/3.12 with pip.' >&2; exit 1; }
source .venv/bin/activate
# Prefer this folder even if the project has been moved since installation.
export VIRTUAL_ENV="$PWD/.venv"
export PATH="$VIRTUAL_ENV/bin:$PATH"
py="$VIRTUAL_ENV/bin/python"
"$py" --version
stamp=.venv/.clonebot-dependencies
digest=$(sha256sum requirements.txt)
if [[ ! -f $stamp || $(cat "$stamp") != "$digest" ]] ||
   ! "$py" -c 'import pyrogram, tgcrypto, dotenv, sqlalchemy, asyncpg, aiosqlite, tzdata' >/dev/null 2>&1 ||
   ! "$py" -m pip check >/dev/null 2>&1; then
  echo 'Installing CloneBot dependencies...'
  "$py" -m pip install -r requirements.txt
  "$py" -m pip check
  printf '%s\n' "$digest" > "$stamp"
fi
"$py" -c 'import tgcrypto; from pyrogram.crypto import aes; assert aes.tgcrypto is tgcrypto; print("TgCrypto active")'
if [[ ${1:-} == --check ]]; then
  "$py" -m pip install -q -r requirements-dev.txt
  "$py" -m ruff check .
  exec "$py" -m pytest -q
fi
if [[ ! -e .env ]]; then cp -n .env.example .env; fi
chmod 600 .env
# Use -c to keep the terminal available for the interactive Telegram sign-in.
"$py" -c "$(cat <<'PY'
import os, sys, asyncio
from getpass import getpass
from dotenv import load_dotenv, set_key
load_dotenv(".env")
for k in ("API_ID", "API_HASH", "BOT_TOKEN"):
    while not os.getenv(k, "").strip():
        if not sys.stdin.isatty():
            raise SystemExit("Missing "+k+". Run setup.sh in a terminal or fill .env.")
        value=(input("Telegram API_ID: ") if k=="API_ID" else getpass(k+" (hidden): ")).strip()
        if not value or (k=="API_ID" and not value.isdecimal()):
            print("Enter a valid "+k+".")
            continue
        set_key(".env",k,value)
        os.environ[k]=value
if not os.environ["API_ID"].isdecimal():
    raise SystemExit("Check API_ID in .env. A numeric application ID is required.")
if not os.getenv("OWNER_ID","").strip():
    loop=asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    from main import account
    from session_store import remember
    async def identify():
        async with account() as user:
            if user.me.is_bot:
                raise SystemExit("Sign in with a personal Telegram account.")
            await remember(user)
            return str(user.me.id)
    try:
        owner=loop.run_until_complete(identify())
    finally:
        loop.close()
    print("Saved the signed-in account ID as OWNER_ID.")
elif not os.environ["OWNER_ID"].isdecimal():
    raise SystemExit("Check OWNER_ID in .env. A numeric personal user ID is required.")
PY
)"
echo 'Starting CloneBot v2.0...'
exec "$py" main.py
