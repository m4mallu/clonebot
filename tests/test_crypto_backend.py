"""Confirm the native accelerator is wired to the Telegram client."""

import tgcrypto
from pyrogram.crypto import aes

from main import crypto_status


def test_native_backend():
    assert aes.tgcrypto is tgcrypto
    assert crypto_status() == "TgCrypto active"


def test_status_when_accelerator_missing(monkeypatch):
    monkeypatch.delattr(aes, "tgcrypto")
    assert "fallback" in crypto_status()
