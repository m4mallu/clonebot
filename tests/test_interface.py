import pytest

import interface as ui
from main import menu, settings
from rules import DEFAULT


def test_delay_choices():
    keys = ui.delays(5).inline_keyboard
    assert keys[1][1].text == "✓ 5 s"
    assert keys[3][0].callback_data == "pad"
    assert ui.label("conservative") == "5 s"
    assert ui.label("auto") == "Auto"


def test_keypad():
    assert ui.next_digits("0", "8") == "8"
    assert ui.next_digits("10", "erase") == "1"
    assert ui.next_digits("", "erase") == ""
    assert ui.next_digits("99", "clear") == ""
    for key in ("-1", ".", "10", "a", ""):
        with pytest.raises(ValueError):
            ui.next_digits("", key)


def test_button_data_limits():
    for keyboard in (
        menu(),
        settings(DEFAULT),
        ui.delays("auto"),
        ui.keypad(),
        ui.advanced(DEFAULT),
    ):
        assert all(
            0 < len(b.callback_data.encode()) <= 64 for row in keyboard.inline_keyboard for b in row
        )


def test_form_values():
    assert ui.parse_value("targets", "@one, @two#42") == ["@one", "@two#42"]
    assert ui.parse_value("caption", "!") == ""
    assert ui.parse_value("caption", "-") == "{original_caption}"
    assert ui.parse_value("replace", "x=>y\nremove=>") == {"x": "y", "remove": ""}
