"""Entry point: ``uv run python -m bottega``."""

import ctypes
import sys

from bottega.app import run

ADMIN_WARNING = (
    "Bottega does not run as administrator. Close it and open it as a normal user.\n\n"
    "Bottega non funziona come amministratore. Chiudilo e aprilo come utente normale.\n\n"
    "O Bottega não roda como administrador. Feche e abra como usuário comum."
)


def is_elevated() -> bool:
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def show_admin_warning() -> None:
    MB_ICONWARNING = 0x30
    ctypes.windll.user32.MessageBoxW(None, ADMIN_WARNING, "Bottega", MB_ICONWARNING)


def main() -> int:
    if is_elevated():
        show_admin_warning()
        return 1
    return run()


if __name__ == "__main__":
    sys.exit(main())
