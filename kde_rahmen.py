#!/usr/bin/env python3
"""Stellt nach einem KDE-Theme-Wechsel die i3-Fensterrahmen wieder her.

    ./kde_rahmen.py       Titelleisten ausblenden, aktives Fenster farbig umranden
    ./kde_rahmen.py -n    nur anzeigen, was passieren würde (dry-run)

Ein globales Theme bringt oft eine eigene Fensterdekoration mit Titelleiste und
Knöpfen mit. Dieses Script schaltet nur die Dekoration zurück, Farben, Symbole und
Leisten des Themes bleiben. Rahmenfarben: BORDER_ACTIVE / BORDER_INACTIVE in setup_kde.py.
"""
import json
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import setup_kde as kde


# Einzelne Fenster können "ohne Rahmen" markiert sein, das übersteht jeden Theme-Wechsel
RESET_NO_BORDER = """
for (const w of workspace.windowList())
    if (w.normalWindow && w.noBorder) w.noBorder = false;
"""


def reset_open_windows():
    if kde.DRY:
        return
    with tempfile.NamedTemporaryFile("w", suffix=".js") as script:
        script.write(RESET_NO_BORDER)
        script.flush()
        name = json.dumps("kde-rahmen")
        kde.dbus(kde.SCRIPTING, "loadScript", json.dumps(script.name), name)
        kde.dbus(kde.SCRIPTING, "start")
        time.sleep(0.5)
        kde.dbus(kde.SCRIPTING, "unloadScript", name)


def main():
    args = sys.argv[1:]
    if args == ["-n"]:
        kde.DRY = True
    elif args:
        print(__doc__.strip())
        sys.exit(0 if args[0] in ("-h", "--help") else 1)

    kde.check_environment()
    kde.backup()
    kde.step("Fensterrahmen wiederherstellen")
    changed = []
    for filename, groups in kde.BORDERS.items():
        changed += kde.write_config(filename, groups)
    # Krohnkite darf den Rahmen gekachelter Fenster nicht entfernen
    changed += kde.write_config("kwinrc", {"Script-krohnkite": {"noTileBorder": "false"}})
    changed += kde.write_window_rule()
    print(f"    {len(changed)} Einstellungen geändert")
    kde.reconfigure_kwin()
    reset_open_windows()
    kde.step("Dry-Run, nichts geändert" if kde.DRY else "Fertig")


if __name__ == "__main__":
    main()
