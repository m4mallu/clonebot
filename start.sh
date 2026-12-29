#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -x .venv/bin/python ]; then echo 'Run bash setup.sh first.'; exit 1; fi
exec .venv/bin/python main.py
