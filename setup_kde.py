#!/usr/bin/env python3
"""Richtet KDE Plasma 6 mit Krohnkite so ein, dass es sich wie die i3-Config bedient.

    ./setup_kde.py       installieren und einrichten (beliebig oft wiederholbar)
    ./setup_kde.py -n    nur anzeigen, was passieren würde (dry-run)

Muss als normaler User in einer laufenden Plasma-Sitzung gestartet werden.
Krohnkite landet in ~/.local/share/kwin/scripts. Fehlende Pakete werden auf Arch und
CachyOS mit pacman nachinstalliert, nur dafür wird sudo gebraucht.
Vorher werden kwinrc, kglobalshortcutsrc, breezerc, kwinrulesrc, kdeglobals und die Leisten nach
~/.local/state/kde-i3-setup/<zeit>/ gesichert.
"""
import ast
import ctypes
import ctypes.util
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

# Für ein Update Version und Prüfsumme zusammen ändern.
KROHNKITE_VERSION = "0.9.11.1"
KROHNKITE_SHA256 = "161930160cd071f79f2825af647092fcddfe1845dea85e66588e2a5946fa64f3"
KROHNKITE_URL = (
    "https://codeberg.org/anametologin/Krohnkite/releases/download/"
    f"{KROHNKITE_VERSION}/krohnkite.kwinscript"
)

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state")

# Name -> Taste (X11-Keycode wie bei bindcode: 10 = "1" ... 19 = "0", 20 = rechts daneben)
WORKSPACES = {
    "1": 10, "2": 11, "3": 12, "4": 13, "0": 19, "11": 20,
}
# Diese liegen auf dem zweiten Monitor, alle anderen auf dem ersten.
# Ist nur ein Monitor angeschlossen, liegen alle dort.
SECOND_SCREEN = ["0", "11"]
# Früher angelegte Workspaces, die wieder gelöscht werden (Fenster rücken auf den Nachbarn)
REMOVED_WORKSPACES = ["5", "6", "7", "8", "9"]

# Pakete (Arch, CachyOS), ohne die es nicht geht
PACKAGES = [
    "kwin", "plasma-workspace", "libplasma", "kirigami", "breeze", "powerdevil",
    "kglobalacceld",
    "kpackage",      # kpackagetool6
    "kconfig",       # kreadconfig6, kwriteconfig6
    "kservice",      # kbuildsycoca6
    "glib2",         # gdbus
    "libxkbcommon",  # Zeichen der Zahlenreihe
]
# Nur für Meta+P, falls es das Audio-Script gibt: pactl, wpctl, jq, notify-send
AUDIO_SCRIPT = CONFIG / "i3/scripts/audio-device-switch"
AUDIO_PACKAGES = ["libpulse", "wireplumber", "jq", "libnotify"]

# Das erste installierte Programm gewinnt.
TERMINALS = [
    ("wezterm", "org.wezfurlong.wezterm.desktop"),
    ("kitty", "kitty.desktop"),
    ("alacritty", "Alacritty.desktop"),
    ("konsole", "org.kde.konsole.desktop"),
]
BROWSERS = [
    ("brave", "brave-browser.desktop"),
    ("firefox", "firefox.desktop"),
]

# for_window [...] floating enable
FLOATING = [
    "yad", "galculator", "blueberry.py", "xsane", "pavucontrol",
    "org.pulseaudio.pavucontrol", "qt5ct", "qt6ct", "bluetooth-sendto",
    "pamac-manager",
]

KWINRC = {
    "Plugins": {
        "krohnkiteEnabled": "true",
        "i3splitEnabled": "true",
        "slideEnabled": "false",
    },
    "Windows": {
        "FocusPolicy": "FocusFollowsMouse",
        "DelayFocusInterval": "0",
        "RollOverDesktops": "true",
        # Jeder Monitor hat seinen eigenen Workspace (ab KWin 6.7)
        "PerOutputVirtualDesktops": "true",
        # KDEs eigenes Kanten-Tiling würde Krohnkite in die Quere kommen
        "ElectricBorderMaximize": "false",
        "ElectricBorderTiling": "false",
    },
    "Effect-overview": {
        "BorderActivate": "9",  # keine Übersicht durch die Maus oben links
    },
    "Script-krohnkite": {
        # Layouts: Baum (split, neues Fenster teilt das fokussierte) und
        # Monocle (tabbed/stacking)
        "binaryTreeLayoutEnabled": "true",
        "binaryTreeLayoutOrder": "1",
        "monocleLayoutEnabled": "true",
        "monocleLayoutOrder": "2",
        "monocleMaximize": "false",
        **{
            f"{name}LayoutEnabled": "false"
            for name in ("tile", "threeColumn", "spiral", "quarter", "stacked",
                         "columns", "spread", "floating", "stair", "cascade")
        },
        # gaps inner 6 + gaps outer 3 -> Rand 9, dazwischen 6
        "screenGapLeft": "9",
        "screenGapRight": "9",
        "screenGapTop": "9",
        "screenGapBottom": "9",
        "screenGapBetween": "6",
        "noTileBorder": "false",  # sonst fehlt der Rahmen, siehe BORDERS
        # Fokus wandert über Monitore, aber nicht auf andere Workspaces
        "focusMoveScreensNormal": "true",
        "focusMoveVDesktopsNormal": "false",
        "floatRandomEnable": "false",
        "floatConfig": "\n".join(f"{c}:auto=1" for c in FLOATING),
    },
}

# Farbiger Rahmen statt Titelleiste, gezeichnet von KDEs Breeze-Dekoration
BORDER_ACTIVE = "82,148,226"   # $lightblue #5294e2
BORDER_INACTIVE = "56,60,74"   # $darkgrey  #383c4a
BORDERS = {
    "kwinrc": {
        "org.kde.kdecoration2": {
            "library": "org.kde.breeze",
            "theme": "Breeze",
            "BorderSizeAuto": "false",
            "BorderSize": "Tiny",
        },
    },
    "breezerc": {
        "Common": {"OutlineEnabled": "false"},
        "Windeco Exception 0": {
            "Enabled": "true",
            "ExceptionType": "0",
            "ExceptionPattern": ".*",
            "HideTitleBar": "true",
            "Mask": "0",
        },
    },
}
# Die Farben kommen aus einem eigenen Schema, das eine KWin-Regel nur den Rahmen
# zuweist. Das Farbschema der Programme bleibt dadurch unberührt.
BORDER_SCHEME = f"""[General]
ColorScheme=I3Border
Name=i3 Border

[WM]
activeBackground={BORDER_ACTIVE}
activeForeground=255,255,255
frame={BORDER_ACTIVE}
inactiveBackground={BORDER_INACTIVE}
inactiveForeground=176,181,189
inactiveFrame={BORDER_INACTIVE}
"""
WINDOW_RULE_ID = "6b1f0c52-3d0e-4c8e-9a57-1a3b0e9d1f33"
WINDOW_RULE = {
    "Description": "i3-Verhalten",
    "decocolor": "I3Border",
    "decocolorrule": "2",  # erzwingen
    # Maximierte Fenster kachelt Krohnkite nicht, sie verdecken alle anderen.
    # i3 kennt kein Maximieren, Vollbild (Meta+F) geht weiterhin.
    "maximizehoriz": "false",
    "maximizehorizrule": "2",
    "maximizevert": "false",
    "maximizevertrule": "2",
    "wmclassmatch": "0",   # gilt für alle Fenster
}
# Manche Programme (z.B. ChatGPT) verlangen, dass KWin keinen Rahmen zeichnet. Diese
# Regel zeichnet ihn trotzdem, auch bei künftig installierten Programmen. Ab KWin 6.8,
# ältere Versionen ignorieren sie.
FRAME_RULE_ID = "c2d7a9e4-58b1-4f36-8c0d-7e94b15f2a60"
FRAME_RULE = {
    "Description": "i3-Rahmen für alle Programme",
    "decorationpolicy": "server",
    "decorationpolicyrule": "2",  # erzwingen
    "types": "1",          # nur normale Fenster, keine Menüs, Dialoge, Splash-Screens
    "wmclassmatch": "0",
}

# Zwei Dinge, die Krohnkite und KWin fehlen: feste Zuordnung von Workspaces zu
# Monitoren ("workspace X output Y") und "split h" / "split v". Letzteres legt fest, ob neue Fenster neben
# oder unter dem fokussierten aufgehen. Krohnkite entscheidet das sonst selbst
# nach der Fensterform, hier wird die Teilung danach bei Bedarf gedreht.
I3SPLIT_METADATA = """{
    "KPackageStructure": "KWin/Script",
    "KPlugin": {
        "Id": "i3split",
        "Name": "i3 split",
        "Description": "Workspaces pro Monitor und split h / split v",
        "License": "MIT",
        "Version": "1.0"
    },
    "X-Plasma-API": "javascript",
    "X-Plasma-MainScript": "code/main.js"
}
"""
I3SPLIT_CODE = """\
let vertical = false; // wie in i3: am Anfang nebeneinander
let last = null;      // zuletzt fokussiertes normales Fenster
let previous = null;  // das davor

function choose(value) {
    vertical = value;
    callDBus("org.kde.plasmashell", "/org/kde/osdService", "org.kde.osdService", "showText",
             value ? "view-split-top-bottom" : "view-split-left-right",
             value ? "Neue Fenster: darunter" : "Neue Fenster: daneben");
}

registerShortcut("I3SplitHorizontal", "i3: Neue Fenster daneben", "", () => choose(false));
registerShortcut("I3SplitVertical", "i3: Neue Fenster darunter", "", () => choose(true));

function remember(window) {
    if (!window || !window.normalWindow || window === last) return;
    previous = last;
    last = window;
}

// Teilen sich beide Fenster eine Fläche neben- oder untereinander?
// null = nein, z.B. noch nicht einsortiert oder schwebend
function isVertical(a, b) {
    const p = a.frameGeometry, q = b.frameGeometry;
    const same = (x, y) => Math.abs(x - y) <= 2;
    if (same(p.y, q.y) && same(p.height, q.height)
            && (p.x + p.width <= q.x || q.x + q.width <= p.x)) return false;
    if (same(p.x, q.x) && same(p.width, q.width)
            && (p.y + p.height <= q.y || q.y + q.height <= p.y)) return true;
    return null;
}

// Dreht die Teilung, bis sie stimmt. "matches" zählt, wie oft sie schon stimmte:
// erst wenn sie zweimal in Folge passt, ist Krohnkite mit dem Einsortieren fertig.
function check(anchor, window, wanted, tries, matches) {
    if (tries === 0 || anchor.deleted || window.deleted) return;
    const now = isVertical(anchor, window);
    if (now === wanted) {
        if (matches === 0) later(() => check(anchor, window, wanted, tries - 1, 1));
        return;
    }
    if (now !== null) {
        workspace.activeWindow = window;
        callDBus("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component",
                 "invokeShortcut", "KrohnkiteRotatePart");
    }
    later(() => check(anchor, window, wanted, tries - 1, 0));
}

function later(action) {
    const timer = new QTimer();
    timer.interval = 100;
    timer.singleShot = true;
    timer.timeout.connect(action);
    timer.start();
}

workspace.windowActivated.connect(remember);
workspace.windowAdded.connect((window) => {
    // Ein neues Fenster kann den Fokus schon haben, bevor es hier ankommt
    const anchor = last === window ? previous : last;
    const wanted = vertical;
    if (!window.normalWindow || window.transient || !anchor || anchor === window) return;
    later(() => {
        if (anchor.deleted || window.deleted || anchor.output !== window.output) return;
        if (!anchor.desktops.some((d) => window.desktops.includes(d))) return;
        check(anchor, window, wanted, 10, 0);
    });
});
remember(workspace.activeWindow);

// --- Workspaces fest auf Monitoren -----------------------------------------

const secondScreen = @SECOND_SCREEN@;

// Vor KWin 6.7 zeigen alle Monitore denselben Workspace, dann gibt es keine Zuordnung
const perScreen = typeof workspace.currentDesktopForScreen === "function";

function homeOf(desktop) {
    const screens = workspace.screenOrder;
    return secondScreen.includes(desktop.name) && screens.length > 1 ? screens[1] : screens[0];
}

function shownOn(screen) {
    return workspace.currentDesktopForScreen(screen);
}

function focusScreen(screen, desktop) {
    for (let i = 0; i < workspace.screens.length && workspace.activeScreen !== screen; i++) {
        workspace.slotSwitchToNextScreen();
    }
    const windows = workspace.stackingOrder.filter((w) => w.normalWindow && !w.minimized
        && w.output === screen && (w.onAllDesktops || w.desktops.includes(desktop)));
    if (windows.length && !windows.includes(workspace.activeWindow)) {
        workspace.activeWindow = windows[windows.length - 1];
    }
}

function show(desktop) {
    if (!perScreen) {
        workspace.currentDesktop = desktop;
        return;
    }
    const screen = homeOf(desktop);
    workspace.setCurrentDesktopForScreen(desktop, screen);
    focusScreen(screen, desktop);
}

// Der Monitorwechsel dauert einen Moment. Erst wenn das Fenster dort ist, bekommt
// es den Workspace, sonst kachelt Krohnkite es wieder auf den alten Monitor.
function moveTo(window, desktop, done, tries = 24) {
    if (!window || window.deleted || !window.normalWindow) return;
    if (!perScreen) {
        window.desktops = [desktop];
        return;
    }
    const screen = homeOf(desktop);
    const there = window.output === screen;
    if (tries === 0 && window.onAllDesktops) window.desktops = [shownOn(window.output)];
    if (tries === 0 || (there && window.desktops.length === 1 && window.desktops[0] === desktop)) {
        if (done) done();
        return;
    }
    if (there) {
        window.desktops = [desktop];
    } else if (!window.onAllDesktops) {
        // Unsichtbare Fenster führen den Wechsel nicht aus, darum gehört es
        // während des Umzugs kurz zu allen Workspaces.
        window.desktops = [];
    } else if (tries % 4 === 3) {
        // Krohnkite sortiert zwischendurch neu, darum nicht bei jedem Durchlauf
        workspace.sendClientToScreen(window, screen);
    }
    later(() => moveTo(window, desktop, done, tries - 1));
}

// Nächster/voriger Workspace auf dem aktiven Monitor
function cycle(step) {
    if (!perScreen) {
        if (step > 0) workspace.slotSwitchDesktopNext();
        else workspace.slotSwitchDesktopPrevious();
        return;
    }
    const screen = workspace.activeScreen;
    const own = workspace.desktops.filter((d) => homeOf(d) === screen);
    if (!own.length) return;
    const index = own.indexOf(shownOn(screen));
    show(own[(index + step + own.length) % own.length]);
}

for (const name of @WORKSPACES@) {
    const find = () => workspace.desktops.find((d) => d.name === name);
    registerShortcut("I3Workspace " + name, "i3: Workspace " + name, "", () => {
        const desktop = find();
        if (desktop) show(desktop);
    });
    registerShortcut("I3Move " + name, "i3: Fenster auf Workspace " + name, "", () => {
        const desktop = find();
        const window = workspace.activeWindow;
        if (!desktop || !window) return;
        // Wie in i3: das Fenster geht, der Fokus bleibt auf diesem Workspace
        const origin = window.output;
        moveTo(window, desktop, () => {
            if (perScreen && !window.desktops.includes(shownOn(origin))) {
                focusScreen(origin, shownOn(origin));
            }
        });
    });
}
registerShortcut("I3WorkspaceNext", "i3: Nächster Workspace", "", () => cycle(1));
registerShortcut("I3WorkspacePrev", "i3: Voriger Workspace", "", () => cycle(-1));

// Bringt Monitore und Fenster in Ordnung, die nicht zur Zuordnung passen
function arrange() {
    for (const window of workspace.windowList()) {
        if (!window.normalWindow || window.onAllDesktops) continue;
        const fitting = window.desktops.filter((d) => homeOf(d) === window.output);
        if (fitting.length !== window.desktops.length || fitting.length > 1) {
            moveTo(window, fitting[0] ?? window.desktops[0]);
        }
    }
    for (const screen of workspace.screens) {
        if (homeOf(shownOn(screen)) === screen) continue;
        const own = workspace.desktops.find((d) => homeOf(d) === screen);
        if (own) workspace.setCurrentDesktopForScreen(own, screen);
    }
}

// Ein Fenster, das auf den anderen Monitor geschoben wird, gehört danach zum
// dort sichtbaren Workspace.
function watch(window) {
    if (!window.normalWindow) return;
    window.outputChanged.connect(() => later(() => {
        if (window.deleted || window.onAllDesktops) return;
        if (!window.desktops.some((d) => homeOf(d) === window.output)) window.desktops = [shownOn(window.output)];
    }));
}

if (perScreen) {
    workspace.windowList().forEach(watch);
    workspace.windowAdded.connect(watch);
    workspace.screensChanged.connect(() => later(arrange));
    workspace.screenOrderChanged.connect(() => later(arrange));
    arrange();
}
""".replace("@SECOND_SCREEN@", json.dumps(SECOND_SCREEN)).replace("@WORKSPACES@", json.dumps(list(WORKSPACES)))

DRY = False
KGA = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")
VDM = ("org.kde.KWin", "/VirtualDesktopManager", "org.kde.KWin.VirtualDesktopManager")
SCRIPTING = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")


def die(msg):
    sys.exit(f"Fehler: {msg}")


def step(msg):
    print(f"==> {msg}")


def run(*cmd):
    """Ändernder Befehl: wird beim Dry-Run nur übersprungen."""
    if not DRY:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


# --- D-Bus -----------------------------------------------------------------

def dbus(target, method, *args):
    dest, path, iface = target
    out = subprocess.run(
        ["gdbus", "call", "--session", "--dest", dest, "--object-path", path,
         "--method", f"{iface}.{method}", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    out = re.sub(r"(?<=[(\[ ])@\S+ |^@\S+ ", "", out)
    out = {"(true,)": "(True,)", "(false,)": "(False,)"}.get(out, out)
    return ast.literal_eval(out) if out else ()


def gv(strings):
    return "[" + ", ".join(json.dumps(s, ensure_ascii=False) for s in strings) + "]"


# --- Tasten ----------------------------------------------------------------

MODS = {"Shift": 0x02000000, "Ctrl": 0x04000000, "Alt": 0x08000000, "Meta": 0x10000000}
KEYS = {
    "Tab": 0x01000001, "Return": 0x01000004, "Del": 0x01000007,
    "Left": 0x01000012, "Up": 0x01000013, "Right": 0x01000014, "Down": 0x01000015,
    "F1": 0x01000030, "F4": 0x01000033, "Space": 0x20, "Battery": 0x010000FE, "Screensaver": 0x010000BA,
}


def key(combo):
    """'Meta+Shift+H' -> Qt-Tastencode"""
    *mods, name = combo.split("+")
    code = KEYS[name] if name in KEYS else ord(name.upper())
    for mod in mods:
        code |= MODS[mod]
    return code


def char_key(char):
    """Meta + erzeugtes Zeichen. "ß".upper() wäre "SS", das bleibt klein."""
    upper = char.upper()
    return MODS["Meta"] | ord(upper if len(upper) == 1 else char)


def keyboard_layout():
    def kx(k):
        return subprocess.run(
            ["kreadconfig6", "--file", "kxkbrc", "--group", "Layout", "--key", k],
            capture_output=True, text=True).stdout.strip()

    if kx("Use") == "true" and kx("LayoutList"):
        return kx("LayoutList").split(",")[0], kx("VariantList").split(",")[0]
    out = subprocess.run(["localectl", "status"], capture_output=True, text=True).stdout
    layout = re.search(r"X11 Layout: *(\S+)", out)
    variant = re.search(r"X11 Variant: *(\S+)", out)
    return (layout[1].split(",")[0] if layout else "us",
            variant[1].split(",")[0] if variant else "")


def digit_row(layout, variant):
    """Zeichen der Zahlenreihe, ohne und mit Shift (entspricht bindcode 10-19).

    KWin meldet Shift+1 als das erzeugte Zeichen, auf einer deutschen Tastatur
    also "!" - deshalb hängen die Kürzel vom Layout ab.
    """
    class Names(ctypes.Structure):
        _fields_ = [(n, ctypes.c_char_p)
                    for n in ("rules", "model", "layout", "variant", "options")]

    xkb = ctypes.CDLL(ctypes.util.find_library("xkbcommon") or "libxkbcommon.so.0")
    xkb.xkb_context_new.restype = ctypes.c_void_p
    xkb.xkb_keymap_new_from_names.restype = ctypes.c_void_p
    xkb.xkb_keymap_new_from_names.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(Names), ctypes.c_int]
    xkb.xkb_keymap_key_get_syms_by_level.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32))]
    names = Names(None, None, layout.encode(), variant.encode(), None)
    keymap = xkb.xkb_keymap_new_from_names(
        xkb.xkb_context_new(0), ctypes.byref(names), 0)
    if not keymap:
        die(f"Tastaturlayout '{layout}' konnte nicht geladen werden")

    def char(code, level):
        syms = ctypes.POINTER(ctypes.c_uint32)()
        n = xkb.xkb_keymap_key_get_syms_by_level(keymap, code, 0, level, ctypes.byref(syms))
        return chr(xkb.xkb_keysym_to_utf32(syms[0])) if n == 1 else ""

    return {c: (char(c, 0), char(c, 1)) for c in range(10, 21)}


def first_installed(candidates):
    for binary, desktop in candidates:
        if shutil.which(binary):
            for base in (DATA, Path("/usr/local/share"), Path("/usr/share")):
                if (base / "applications" / desktop).exists():
                    return binary, desktop
    return None, None


# --- Schritte --------------------------------------------------------------

def missing_packages(packages):
    """Fehlende Pakete. Ersatzpakete ("provides", z.B. aus dem AUR) zählen mit."""
    if not shutil.which("pacman"):
        return []  # anderes System: check_environment prüft die Befehle selbst
    result = subprocess.run(["pacman", "-T", *packages], capture_output=True, text=True)
    if result.returncode not in (0, 127):  # 127 = es fehlt etwas
        die(f"pacman konnte die Pakete nicht prüfen: {result.stderr.strip()}")
    return result.stdout.split()


def install_packages(packages):
    """Gibt False zurück, wenn die Installation nicht geklappt hat."""
    if not packages:
        return True
    step(f"Pakete installieren: {' '.join(packages)}")
    if DRY:
        return True
    if not shutil.which("sudo"):
        print(f"    !! sudo fehlt, bitte als root: pacman -S --needed {' '.join(packages)}")
        return False
    return subprocess.run(["sudo", "pacman", "-S", "--needed", *packages]).returncode == 0


def check_environment():
    if os.geteuid() == 0:
        die("bitte als normaler User starten, nicht mit sudo")
    if not install_packages(missing_packages(PACKAGES)):
        die("benötigte Pakete wurden nicht installiert. Bei veralteten Paketlisten hilft\n"
            "        'sudo pacman -Syu', danach das Script noch einmal starten.")
    missing = [c for c in ("kpackagetool6", "kwriteconfig6", "kreadconfig6", "gdbus",
                           "kbuildsycoca6") if not shutil.which(c)]
    if missing:
        die(f"{', '.join(missing)} fehlt - läuft hier KDE Plasma 6?")
    try:
        dbus(KGA, "allMainComponents")
        dbus(SCRIPTING, "isScriptLoaded", "krohnkite")
    except subprocess.CalledProcessError:
        die("KWin ist nicht erreichbar - bitte in einer Plasma-6-Sitzung starten")


def backup():
    target = STATE / "kde-i3-setup" / time.strftime("%Y%m%d-%H%M%S")
    step(f"Sicherung nach {target}")
    if DRY:
        return
    target.mkdir(parents=True, exist_ok=True)
    for name in ("kwinrc", "kglobalshortcutsrc", "breezerc", "kwinrulesrc", "kdeglobals",
                 "plasma-org.kde.plasma.desktop-appletsrc"):
        if (CONFIG / name).exists():
            shutil.copy2(CONFIG / name, target / name)


def install_krohnkite():
    """Gibt True zurück, wenn eine vorhandene Version ersetzt wurde."""
    meta = DATA / "kwin/scripts/krohnkite/metadata.json"
    installed = json.loads(meta.read_text())["KPlugin"]["Version"] if meta.exists() else None
    if installed == KROHNKITE_VERSION:
        step(f"Krohnkite {installed} ist schon installiert")
        return False
    step(f"Krohnkite {KROHNKITE_VERSION} installieren (bisher: {installed or 'nicht vorhanden'})")
    if DRY:
        return bool(installed)
    with urllib.request.urlopen(KROHNKITE_URL, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != KROHNKITE_SHA256:
        die("Prüfsumme von Krohnkite stimmt nicht, Abbruch")
    with tempfile.TemporaryDirectory() as tmp:
        package = Path(tmp) / "krohnkite.kwinscript"
        package.write_bytes(data)
        run("kpackagetool6", "--type", "KWin/Script",
            "--upgrade" if installed else "--install", str(package))
    return bool(installed)


# Korrekturen an Krohnkites Baum-Layout: (Beschreibung, alter Code, neuer Code)
KROHNKITE_PATCHES = [
    # Zwei Nachbarfenster wurden beim Tauschen auf 50:50 zurückgesetzt. In i3 nimmt
    # jedes Fenster seine Größe mit, also muss sich nur das Verhältnis umdrehen.
    ("Fenster behalten beim Tauschen ihre Größe", """\
        parent.second = first;
        parent.ratio = 0.5;
""", """\
        parent.second = first;
        parent.ratio = 1 - parent.ratio;
"""),
    # Jede Teilung kann nur die Kante zwischen ihren beiden Hälften verschieben. Die
    # andere Kante gehört einer äußeren Teilung, ging aber verloren: Fenster in der
    # Mitte ließen sich dadurch nicht in der Größe ändern.
    ("Fenster in der Mitte lassen sich in der Größe ändern", """\
        return node.horizontal
            ? new RectDelta(0, 0, remainder.south, remainder.north)
            : new RectDelta(remainder.east, remainder.west, 0, 0);
""", """\
        return node.horizontal
            ? new RectDelta(firstContains ? 0 : remainder.east, firstContains ? remainder.west : 0, remainder.south, remainder.north)
            : new RectDelta(remainder.east, remainder.west, firstContains ? 0 : remainder.south, firstContains ? remainder.north : 0);
"""),
]


def patch_krohnkite():
    """Gibt True zurück, wenn der Code geändert wurde."""
    path = DATA / "kwin/scripts/krohnkite/contents/code/script.js"
    if not path.exists():  # nur beim Dry-Run vor der ersten Installation
        return False
    original = code = path.read_text(encoding="utf-8")
    for label, old, new in KROHNKITE_PATCHES:
        if new in code:
            continue
        if code.count(old) != 1:
            print(f"    !! Krohnkite-Korrektur passt nicht mehr, übersprungen: {label}")
            continue
        step(f"Krohnkite-Korrektur: {label}")
        code = code.replace(old, new)
    if code == original:
        return False
    if not DRY:
        path.write_text(code, encoding="utf-8")
    return True


def reload_krohnkite():
    """Lädt Krohnkite neu, auch geänderten Code.

    KWin merkt sich den Code je Dateipfad bis zum Abmelden. Deshalb läuft bis
    dahin eine Kopie unter neuem Namen, danach wieder die installierte Fassung.
    """
    cache = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "krohnkite"
    cache.mkdir(parents=True, exist_ok=True)
    copy = Path(tempfile.mkdtemp(prefix="reload-", dir=cache))
    shutil.copytree(DATA / "kwin/scripts/krohnkite", copy, dirs_exist_ok=True)
    name = json.dumps("krohnkite")
    dbus(SCRIPTING, "unloadScript", name)
    dbus(SCRIPTING, "loadDeclarativeScript", json.dumps(str(copy / "contents/ui/main.qml")), name)
    dbus(SCRIPTING, "start")
    for old in cache.glob("reload-*"):
        if old != copy:
            shutil.rmtree(old, ignore_errors=True)


def install_i3split():
    """Gibt True zurück, wenn sich das Script geändert hat."""
    base = DATA / "kwin/scripts/i3split"
    changed = False
    for path, content in ((base / "metadata.json", I3SPLIT_METADATA),
                          (base / "contents/code/main.js", I3SPLIT_CODE)):
        if path.exists() and path.read_text() == content:
            continue
        changed = True
        if not DRY:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
    step("Script für Workspaces und split h/v " + ("installieren" if changed else "ist aktuell"))
    return changed


# Ersetzt den KDE-Pager an gleicher Stelle. Ohne Pager kommt die Anzeige in die
# erste Leiste, direkt hinter das Startmenü.
PANEL_SCRIPT = """
var all = panels(), done = false;
all.forEach(function (p) { if (p.widgets("i3workspaces").length) done = true; });
if (!done && all.length) {
    var hits = 0;
    all.forEach(function (p) {
        p.widgets("org.kde.plasma.pager").forEach(function (old) {
            var index = old.index;
            old.remove();
            p.addWidget("i3workspaces").index = index;
            hits++;
        });
    });
    if (!hits) all[0].addWidget("i3workspaces").index = 1;
}
print(done ? "vorhanden" : all.length ? "eingebaut" : "keine Leiste");
"""


def install_workspace_widget():
    step("Workspace-Anzeige in der Leiste")
    source = Path(__file__).resolve().parent / "extras/i3workspaces"
    target = DATA / "plasma/plasmoids/i3workspaces"
    if not source.is_dir():
        print("    übersprungen: extras/i3workspaces fehlt")
        return
    files = [f.relative_to(source) for f in source.rglob("*") if f.is_file()]
    stale = [f for f in files if not (target / f).exists()
             or (target / f).read_bytes() != (source / f).read_bytes()]
    updated = bool(stale) and target.exists()
    if DRY:
        print(f"    {len(stale)} Dateien neu")
        return
    for f in stale:
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / f, target / f)
    result = dbus(("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell"),
                  "evaluateScript", PANEL_SCRIPT)[0].strip()
    print(f"    {result}")
    if updated:
        print("    Anzeige aktualisiert: sichtbar nach dem nächsten Anmelden")


def install_extras():
    """Pakete, ohne die nur einzelne Funktionen fehlen."""
    if not shutil.which("wezterm") and not install_packages(["wezterm"]):
        print("    nicht installiert, es wird ein anderes Terminal verwendet")
    if os.access(AUDIO_SCRIPT, os.X_OK) and not install_packages(missing_packages(AUDIO_PACKAGES)):
        print("    nicht installiert, Meta+P bleibt eventuell ohne Funktion")


def write_config(filename, groups):
    """Schreibt nur Abweichungen und gibt die geänderten Gruppen zurück."""
    changed = []
    for group, entries in groups.items():
        for name, value in entries.items():
            where = ("--file", filename, "--group", group, "--key", name)
            old = subprocess.run(["kreadconfig6", *where], check=True,
                                 capture_output=True, text=True).stdout.removesuffix("\n")
            if old != value:
                changed.append(group)
                run("kwriteconfig6", *where, value)
    return changed


def write_window_rule():
    """Farbschema und KWin-Regeln anlegen, vorhandene Regeln bleiben erhalten."""
    changed = []
    scheme = DATA / "color-schemes/I3Border.colors"
    if not scheme.exists() or scheme.read_text() != BORDER_SCHEME:
        changed.append("I3Border.colors")
        if not DRY:
            scheme.parent.mkdir(parents=True, exist_ok=True)
            scheme.write_text(BORDER_SCHEME)
    return changed + write_config("kwinrulesrc", {
        WINDOW_RULE_ID: WINDOW_RULE,
        FRAME_RULE_ID: FRAME_RULE,
        **rule_list(),
    })


def rule_list():
    """Eintrag für die Regelliste in kwinrulesrc.

    Neuere KWin-Versionen führen "Order" und finden neue Regeln von selbst. Ein
    zusätzliches "rules" (altes Format) würde dort alle nicht genannten Regeln
    löschen, darum wird es nur ohne "Order" geschrieben und nennt dann alle.
    """
    path = CONFIG / "kwinrulesrc"
    text = path.read_text() if path.exists() else ""
    general = re.search(r"^\[General\]\n((?:(?!\[).*\n?)*)", text, re.M)
    keys = dict(line.split("=", 1) for line in (general[1] if general else "").splitlines()
                if "=" in line)
    if "Order" in keys:
        return {}
    rules = [r for r in keys.get("rules", "").split(",") if r] or [
        g for g in re.findall(r"^\[([^\]]+)\]$", text, re.M)
        if g != "General" and not g.startswith("$")]
    rules += [r for r in (WINDOW_RULE_ID, FRAME_RULE_ID) if r not in rules]
    return {"General": {"count": str(len(rules)), "rules": ",".join(rules)}}


def krunner_windows_first():
    """KRunner (Meta+D) zeigt offene Fenster vor den Programmen.

    "brave" + Enter springt dadurch zum offenen Fenster statt ein neues zu öffnen.
    """
    where = ("--file", "krunnerrc", "--group", "Plugins", "--group", "Favorites",
             "--key", "plugins")
    old = subprocess.run(["kreadconfig6", *where], check=True,
                         capture_output=True, text=True).stdout.strip()
    # Ohne Eintrag gelten KDEs Vorgaben, die hier erhalten bleiben sollen
    plugins = [p for p in (old or "krunner_sessions,krunner_powerdevil,krunner_services,"
                                  "krunner_systemsettings").split(",") if p != "windows"]
    new = ",".join(["windows", *plugins])
    if new != old:
        print("    KRunner zeigt offene Fenster zuerst")
        run("kwriteconfig6", "--notify", *where, new)


def brave_system_frame():
    """Brave auf KDEs Fensterrahmen umstellen, sonst zeichnet es einen eigenen."""
    base = CONFIG / "BraveSoftware/Brave-Browser"
    todo = []
    for path in base.glob("*/Preferences"):
        prefs = json.loads(path.read_text(encoding="utf-8"))
        if prefs.get("browser", {}).get("custom_chrome_frame") is not False:
            todo.append((path, prefs))
    if not todo:
        return
    # Brave überschreibt die Datei beim Beenden, darum nur bei geschlossenem Browser.
    # SingletonLock zeigt auf "<rechner>-<pid>" und kann nach einem Absturz liegen bleiben.
    lock = base / "SingletonLock"
    if lock.is_symlink() and Path("/proc", os.readlink(lock).rpartition("-")[2]).exists():
        print("    !! Brave läuft und hat noch keinen Rahmen: Rechtsklick neben die Tabs ->\n"
              "       Systemtitelleiste und -rahmen verwenden (oder Brave schließen und\n"
              "       das Script neu starten)")
        return
    print("    Brave nutzt jetzt den KDE-Rahmen")
    for path, prefs in todo:
        prefs.setdefault("browser", {})["custom_chrome_frame"] = False
        if not DRY:
            shutil.copy2(path, path.with_name("Preferences.kde-i3-backup"))
            tmp = path.with_name("Preferences.kde-i3-tmp")
            tmp.write_text(json.dumps(prefs, ensure_ascii=False, separators=(",", ":")),
                           encoding="utf-8")
            shutil.copymode(path, tmp)
            tmp.replace(path)


def firefox_system_frame():
    """Firefox auf KDEs Fensterrahmen umstellen (über user.js, wirkt beim nächsten Start)."""
    line = 'user_pref("browser.tabs.inTitlebar", 0);'
    for base in (CONFIG / "mozilla/firefox", HOME / ".mozilla/firefox"):
        for prefs in base.glob("*/prefs.js"):  # nur benutzte Profile
            user_js = prefs.with_name("user.js")
            old = user_js.read_text(encoding="utf-8") if user_js.exists() else ""
            if line in old.splitlines():
                continue
            print("    Firefox nutzt ab dem nächsten Start den KDE-Rahmen")
            if not DRY:
                if old and not old.endswith("\n"):
                    old += "\n"
                user_js.write_text(old + line + "\n", encoding="utf-8")


def write_settings():
    """Gibt True zurück, wenn sich Krohnkite-Einstellungen geändert haben."""
    step("KWin, Krohnkite und Fensterrahmen konfigurieren")
    changed = write_config("kwinrc", KWINRC)
    for filename, groups in BORDERS.items():
        changed += write_config(filename, groups)
    changed += write_window_rule()
    krunner_windows_first()
    brave_system_frame()
    firefox_system_frame()
    print(f"    {len(changed)} Einstellungen geändert")
    return "Script-krohnkite" in changed


def list_desktops():
    # Die Antwort ist ein Variant "<[(uint32 0, 'id', 'name'), ...]>"
    out = subprocess.run(
        ["gdbus", "call", "--session", "--dest", VDM[0], "--object-path", VDM[1],
         "--method", "org.freedesktop.DBus.Properties.Get", VDM[2], "desktops"],
        check=True, capture_output=True, text=True).stdout.strip()
    out = out.replace("(<", "(").replace(">,)", ",)").replace("uint32 ", "")
    return ast.literal_eval(out)[0]


def setup_desktops():
    step(f"Workspaces {' '.join(WORKSPACES)} anlegen")
    for _, desktop_id, name in list_desktops():
        if name in REMOVED_WORKSPACES and name not in WORKSPACES:
            print(f"    '{name}' wird entfernt")
            if not DRY:
                dbus(VDM, "removeDesktop", json.dumps(desktop_id))
    current = [d for d in list_desktops()
               if d[2] in WORKSPACES or d[2] not in REMOVED_WORKSPACES]
    for i, name in enumerate(WORKSPACES):
        if i >= len(current):
            if not DRY:
                dbus(VDM, "createDesktop", str(i), json.dumps(name))
        elif current[i][2] != name:
            print(f"    '{current[i][2]}' -> '{name}'")
            if not DRY:
                dbus(VDM, "setDesktopName", json.dumps(current[i][1]), json.dumps(name))


def reconfigure_kwin():
    run("gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/KWin",
        "--method", "org.kde.KWin.reconfigure")
    run("gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/Effects",
        "--method", "org.kde.kwin.Effects.reconfigureEffect", "overview")


def start_krohnkite(restart):
    if DRY:
        return
    if restart:
        def enable(value):
            run("kwriteconfig6", "--file", "kwinrc", "--group", "Plugins",
                "--key", "i3splitEnabled", value)

        enable("false")
        try:
            reconfigure_kwin()
            time.sleep(1)
        finally:
            enable("true")
    reconfigure_kwin()
    if restart:
        # Bestehende Workspaces übernehmen Layout-Änderungen erst nach einem Neustart
        reload_krohnkite()
    for _ in range(50):
        if (all(dbus(SCRIPTING, "isScriptLoaded", s)[0] for s in ("krohnkite", "i3split"))
                and {"KrohnkiteFocusLeft", "I3WorkspacePrev"} <= component_actions("kwin").keys()):
            time.sleep(1)  # restliche Kürzel registrieren lassen
            step("Krohnkite läuft")
            return
        time.sleep(0.2)
    die("KWin hat Krohnkite nicht geladen. Bitte ab- und wieder anmelden "
        "und das Script noch einmal starten.")


def audio_switch_entry():
    """Startdatei für das vorhandene i3-Script (bindsym $mod+p)."""
    needed = ("pactl", "wpctl", "jq", "notify-send")
    if not os.access(AUDIO_SCRIPT, os.X_OK) or not all(map(shutil.which, needed)):
        print("    Meta+P übersprungen: audio-device-switch oder pactl/wpctl/jq/notify-send fehlt")
        return None
    name = "i3-audio-device-switch.desktop"
    if not DRY:
        path = DATA / "applications" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[Desktop Entry]\nType=Application\nName=Audio-Ausgabe wechseln\n"
                        f'Exec="{AUDIO_SCRIPT}"\nIcon=audio-volume-high\nNoDisplay=true\n')
        run("kbuildsycoca6")
    return name


def build_shortcuts():
    """{(Komponente, Aktion): [Tasten]} - genau diese Tasten bekommt die Aktion."""
    s = {
        # Fokus
        ("kwin", "KrohnkiteFocusLeft"): ["Meta+H", "Meta+Left"],
        ("kwin", "KrohnkiteFocusDown"): ["Meta+J", "Meta+Down"],
        ("kwin", "KrohnkiteFocusUp"): ["Meta+K", "Meta+Up"],
        ("kwin", "KrohnkiteFocusRight"): ["Meta+L", "Meta+Right"],
        # Fenster verschieben
        ("kwin", "KrohnkiteShiftLeft"): ["Meta+Shift+H"],
        ("kwin", "KrohnkiteShiftDown"): ["Meta+Shift+J"],
        ("kwin", "KrohnkiteShiftUp"): ["Meta+Shift+K"],
        ("kwin", "KrohnkiteShiftRight"): ["Meta+Shift+L"],
        # Größe ändern
        ("kwin", "KrohnkiteShrinkWidth"): ["Meta+Shift+Left"],
        ("kwin", "KrohnkiteGrowHeight"): ["Meta+Shift+Down"],
        ("kwin", "KrohnkiteShrinkHeight"): ["Meta+Shift+Up"],
        ("kwin", "KrohnkitegrowWidth"): ["Meta+Shift+Right"],
        # Layout
        ("kwin", "KrohnkiteMonocleLayout"): ["Meta+W", "Meta+S"],
        ("kwin", "KrohnkiteBTreeLayout"): ["Meta+E"],
        ("kwin", "KrohnkiteRotatePart"): ["Meta+Ctrl+E"],
        ("kwin", "I3SplitHorizontal"): ["Meta+Ctrl+H"],
        ("kwin", "I3SplitVertical"): ["Meta+Ctrl+V"],
        ("kwin", "KrohnkiteToggleFloat"): ["Meta+Shift+Space", "Meta+Shift+F"],
        ("kwin", "Window Fullscreen"): ["Meta+F"],
        ("kwin", "Window Close"): ["Meta+Q", "Alt+F4"],
        # Workspaces
        ("kwin", "I3WorkspaceNext"): ["Meta+Tab"],
        ("kwin", "I3WorkspacePrev"): ["Meta+Shift+Tab"],
        # Menüs und Sitzung
        ("org.kde.krunner.desktop", "_launch"): ["Meta+D"],
        ("kwin", "Overview"): ["Meta+Shift+D"],
        ("ksmserver", "Log Out"): ["Meta+Shift+E", "Ctrl+Alt+Del"],
        ("ksmserver", "Lock Session"): ["Meta+Ctrl+L", "Screensaver"],
        ("org_kde_powerdevil", "powerProfile"): ["Meta+Shift+P", "Battery"],
        # Meta allein öffnet in i3 nichts
        ("plasmashell", "activate application launcher"): ["Alt+F1"],
    }
    result = {action: [key(k) for k in keys] for action, keys in s.items()}

    layout, variant = keyboard_layout()
    print(f"    Tastaturlayout: {layout} {variant}".rstrip())
    chars = digit_row(layout, variant)
    for name, code in WORKSPACES.items():
        plain, shifted = chars[code]
        go = {char_key(c) for c in (plain, name) if len(c) == 1}
        move = {char_key(shifted)} if shifted else set()
        move |= {MODS["Shift"] | char_key(c) for c in (plain, name) if len(c) == 1}
        result[("kwin", f"I3Workspace {name}")] = sorted(go)
        result[("kwin", f"I3Move {name}")] = sorted(move)

    for label, candidates, combo in (("Terminal", TERMINALS, "Meta+Return"),
                                     ("Browser", BROWSERS, "Meta+Shift+B")):
        binary, desktop = first_installed(candidates)
        if desktop:
            print(f"    {label}: {binary}")
            result[(desktop, "_launch")] = [key(combo)]
            if label == "Terminal":  # z.B. "Terminal hier öffnen" in Dolphin
                write_config("kdeglobals", {"General": {
                    "TerminalApplication": binary, "TerminalService": desktop}})
            if binary != candidates[0][0]:
                print(f"    (i3 nutzt {candidates[0][0]}: installieren und Script neu starten)")
        else:
            print(f"    {label}: keins gefunden, {combo} bleibt frei")

    audio = audio_switch_entry()
    if audio:
        result[(audio, "_launch")] = [key("Meta+P")]
    return result


def component_actions(component):
    """{Aktion: vollständige actionId}"""
    # Rückgabe je Aktion: [Komponente, Aktion, Komponentenname, Aktionsname]
    rows = dbus(KGA, "allActionsForComponent", gv([component, "", "", ""]))[0]
    return {row[1]: row for row in rows}


def get_keys(action_id):
    return [seq[0][0] for seq in dbus(KGA, "shortcutKeys", gv(action_id))[0] if seq[0][0]]


def set_keys(action_id, codes):
    if DRY:
        return
    value = ("[" + ", ".join(f"([{c}, 0, 0, 0],)" for c in codes) + "]") if codes else "@a(ai) []"
    if action_id[1] == "_launch":
        # Programmstarts hat noch niemand angemeldet. Ohne SetPresent (2) stehen
        # sie zwar in der Liste, reagieren aber nicht auf die Taste.
        # 4 = NoAutoloading: die übergebenen Tasten wirklich übernehmen
        dbus(KGA, "setShortcutKeys", gv(action_id), value, "6")
    else:
        dbus(KGA, "setForeignShortcutKeys", gv(action_id), value)


def apply_shortcuts():
    step("Tastenkürzel setzen")
    wanted = build_shortcuts()

    ids = {}
    actions = {c: component_actions(c) for c in {c for c, _ in wanted}}
    for component, action in wanted:
        action_id = actions[component].get(action)
        if action_id is None and action == "_launch":
            action_id = [component, "_launch", component, component]
            if not DRY:
                dbus(KGA, "doRegister", gv(action_id))
        if action_id is None:
            if not (DRY and action.startswith(("Krohnkite", "I3"))):
                print(f"    !! Aktion fehlt in dieser Plasma-Version: {component} / {action}")
            continue
        ids[(component, action)] = action_id

    # Kürzel gelöschter Workspaces abmelden
    for name in REMOVED_WORKSPACES:
        for action in (f"I3Workspace {name}", f"I3Move {name}"):
            if action in actions["kwin"] and ("kwin", action) not in wanted:
                set_keys(actions["kwin"][action], [])
                if not DRY:
                    dbus(KGA, "unregister", json.dumps("kwin"), json.dumps(action))

    # Ungenutzte Krohnkite-Vorgaben entfernen (z.B. Meta+Return, Meta+R)
    for action, action_id in actions["kwin"].items():
        if action.startswith("Krohnkite") and ("kwin", action) not in wanted:
            if get_keys(action_id):
                set_keys(action_id, [])

    # Erst alle Tasten freimachen, dann vergeben: kglobalaccel lehnt belegte ab.
    todo = {t: a for t, a in ids.items() if sorted(get_keys(a)) != sorted(wanted[t])}
    for target in todo:
        for code in wanted[target]:
            for owner in dbus(KGA, "getGlobalShortcutsByKey", str(code))[0]:
                action, friendly, component, component_name = owner[:4]
                if (component, action) == target:
                    continue
                if (component, action) not in wanted:
                    print(f"    frei gemacht: {component_name} / {friendly}")
                owner_id = [component, action, component_name, friendly]
                set_keys(owner_id, [k for k in get_keys(owner_id) if k != code])
    for target, action_id in ids.items():
        # Programmstarts immer setzen, "aktiv" lässt sich nicht einzeln abfragen
        if target in todo or target[1] == "_launch":
            set_keys(action_id, wanted[target])
    print(f"    {len(todo)} von {len(ids)} Aktionen geändert")

    if DRY:
        return
    failed = [t for t, a in ids.items() if sorted(get_keys(a)) != sorted(wanted[t])]
    if failed:
        die("diese Kürzel wurden nicht übernommen: "
            + ", ".join(f"{c} / {a}" for c, a in failed))


def main():
    global DRY
    args = sys.argv[1:]
    if args == ["-n"]:
        DRY = True
    elif args:
        print(__doc__.strip())
        sys.exit(0 if args[0] in ("-h", "--help") else 1)

    check_environment()
    backup()
    upgraded = install_krohnkite()
    patched = patch_krohnkite()
    install_extras()
    split_changed = install_i3split()
    restart = write_settings() or split_changed or upgraded or patched
    setup_desktops()
    start_krohnkite(restart)
    apply_shortcuts()
    install_workspace_widget()
    step("Dry-Run, nichts geändert" if DRY else "Fertig")


if __name__ == "__main__":
    main()
