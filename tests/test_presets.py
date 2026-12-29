from engine import job
from main import controls, dashboard, menu, settings
from presets import Presets
from rules import DEFAULT, validate


def test_button_rename_preserves_callback(monkeypatch):
    monkeypatch.setattr(Presets, "BTN_RUN", "Start copy")
    button = menu().inline_keyboard[0][1]
    assert (button.text, button.callback_data) == ("Start copy", "confirm")
    monkeypatch.setattr(Presets, "BTN_PAUSE", "Hold")
    button = controls({"id": "123"}).inline_keyboard[0][0]
    assert (button.text, button.callback_data) == ("Hold", "pause 123")


def test_mode_label_preserves_value(monkeypatch):
    monkeypatch.setitem(Presets.MODES, "history", "History only")
    button = settings(DEFAULT).inline_keyboard[0][0]
    assert (button.text, button.callback_data) == ("History only", 'set mode "history"')


def test_dashboard_template(monkeypatch):
    j = job(dict(DEFAULT, source=-10, target=-20, topic=0))
    monkeypatch.setattr(Presets, "DASHBOARD", "{source} to {target} | {copied}")
    assert dashboard(j) == "-10 to -20 | 0"


def test_message_is_independent_of_profile_key(monkeypatch):
    monkeypatch.setattr(Presets, "ERR_REPLACE", "Invalid replacement rules")
    assert validate(dict(DEFAULT, replace={"old": "new"}))["replace"] == {"old": "new"}
