"""Settings and item fields added with the settings screen."""

import pytest

from bottega.core.store import _validate, empty_data

NEW = {"controls": "mac", "radius": "12", "cpu": "on", "mem": "on", "gpu": "on", "awake": "on",
       "agentMode": "manual", "agentModel": "default", "agentEffort": "default",
       "agentSound": "chime", "agentVolume": "60", "agentNotify": "on",
       "agentMarkdown": "off"}


def test_new_settings_have_defaults_and_closing_quits():
    settings = empty_data()["settings"]
    assert settings["onClose"] == "quit"
    assert {key: settings[key] for key in NEW} == NEW


def test_data_from_before_gets_the_new_close_behaviour_once():
    data = empty_data()
    data["settings"] = {"lang": "pt", "theme": "dark", "shell": "CMD", "size": "13", "onClose": "tray"}
    migrated = _validate(data)
    assert migrated["settings"] == {**data["settings"], **NEW, "onClose": "quit"}

    migrated["settings"]["onClose"] = "tray"  # chosen again, on the new screen
    assert _validate(migrated)["settings"]["onClose"] == "tray"


def test_a_value_outside_the_list_takes_the_default():
    data = empty_data()
    data["settings"].update(controls="linux", radius="99", cpu="maybe")
    settings = _validate(data)["settings"]
    assert (settings["controls"], settings["radius"], settings["cpu"]) == ("mac", "12", "on")


def project(command):
    return {"id": "p", "name": "p", "path": "C:\\p", "base": "", "folders": [], "requests": [],
            "commands": [{"id": "c", "name": "c", "cmd": "", "shell": "CMD", **command}]}


def test_description_and_terminal_are_optional_but_typed():
    data = empty_data()
    data["projects"] = [project({"desc": "text", "terminal": True})]
    assert _validate(data)["projects"][0]["commands"][0]["desc"] == "text"
    for wrong in ({"desc": 1}, {"terminal": "yes"}):
        data["projects"] = [project(wrong)]
        with pytest.raises(ValueError):
            _validate(data)
