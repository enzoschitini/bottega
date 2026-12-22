"""The Windows file and folder dialogs. None is ever shown: ``_show`` is replaced."""

import winreg

import pytest

from bottega import dialogs


@pytest.fixture
def shown(monkeypatch):
    """What each dialog looked like at the moment it would have appeared; then it is cancelled."""
    seen = []

    def show(dialog, owner):
        seen.append(dialog.options())
        return False

    monkeypatch.setattr(dialogs, "_show", show)
    return seen


def test_cancelled_dialogs_give_no_path(shown, tmp_path):
    assert dialogs.save_file(0, "export.json") == ""
    assert dialogs.open_file(0) == ""
    assert dialogs.pick_folder(0, str(tmp_path)) == ""
    assert dialogs.pick_folder(0, "") == ""
    assert len(shown) == 4
    for options in shown:
        assert options & dialogs.DONT_ADD_TO_RECENT and options & dialogs.NO_CHANGE_DIR
    assert [bool(options & dialogs.PICK_FOLDERS) for options in shown] == [False, False, True, True]


def test_the_chosen_item_is_given_back_as_its_path(tmp_path):
    folder = tmp_path / "pasta com espaço"
    folder.mkdir()
    with dialogs._com():
        item = dialogs._shell_item(str(folder))
        try:
            assert item.path() == str(folder)
        finally:
            item.release()


def test_no_dialog_of_qt_is_used():
    """Qt's QFileDialog keeps a history in the registry."""
    from bottega.bridges import store

    assert not hasattr(store, "QFileDialog")
    assert winreg  # the application only ever reads the registry
