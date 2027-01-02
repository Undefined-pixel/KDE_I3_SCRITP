<div align="center">

<img src="assets/banner.svg" alt="KDE Plasma, i3 style: tiled windows, the active one with a blue border" width="100%">

<br><br>

![KDE Plasma 6](https://img.shields.io/badge/KDE_Plasma-6-5294e2?style=for-the-badge&logo=kdeplasma&logoColor=white)
![Arch Linux](https://img.shields.io/badge/Arch_Linux-383c4a?style=for-the-badge&logo=archlinux&logoColor=5294e2)
![Python 3](https://img.shields.io/badge/Python-3-383c4a?style=for-the-badge&logo=python&logoColor=5294e2)
![Krohnkite](https://img.shields.io/badge/Krohnkite-0.9.11.1-383c4a?style=for-the-badge)

**Keep Plasma, drive it like i3.**

[Quick start](#-quick-start) · [Shortcuts](#%EF%B8%8F-shortcuts) · [Customize](#-customize) · [Restore your old settings](#-restore-your-old-settings)

<br>

<img src="example.png" alt="Plasma desktop with two tiled terminals: fastfetch on the left with a blue border, htop on the right, and the workspace indicator in the panel" width="100%">

<sub>Two tiled terminals. The focused one has the blue border, and the workspaces are at the top left of the panel.</sub>

</div>

---

## ✨ What you get

| | |
|---|---|
| 🪟 **Real tiling** | [Krohnkite](https://codeberg.org/anametologin/Krohnkite) with a binary tree layout: a new window splits the focused one, side by side or stacked. |
| ⌨️ **i3 shortcuts** | Focus, move, resize and workspaces are where i3 has them. Conflicting KDE shortcuts are cleared. |
| 🖥️ **Workspaces per monitor** | Every workspace belongs to a fixed monitor (KWin 6.7 or newer). |
| 🎨 **Borders, not title bars** | The active window gets a blue border. With KWin 6.8 or newer, this includes newly installed apps that ask for no border. |
| 🔢 **Workspaces in the panel** | Numbers and running apps replace the KDE pager. |
| 🖱️ **Focus follows the mouse** | And `Meta+D` lists open windows before apps to launch. |

## 🚀 Quick start

```sh
./setup_kde.py -n     # preview what would happen
./setup_kde.py        # set everything up
```

Run the script as your **normal user inside a running Plasma session**. You can run it as often as you like.

> [!NOTE]
> On Arch and CachyOS, both scripts check for the packages they need and install missing ones with `pacman`. `setup_kde.py` also installs WezTerm if it is missing. `sudo` is only used for that, and `pacman` asks before installing anything.

> [!TIP]
> Close Brave before running the script, otherwise it cannot switch to the KDE border. Firefox picks it up on its next start.

<details>
<summary><b>Optional: switch the audio output with Meta+P</b></summary>
<br>

This needs `~/.config/i3/scripts/audio-device-switch` plus `pactl`, `wpctl`, `jq` and `notify-send`. If the script exists, missing tools are installed. Without it, this part is skipped and the rest is set up.

</details>

## ⌨️ Shortcuts

<kbd>Meta</kbd> is the Windows key.

### Windows

| Keys | Action |
|---|---|
| <kbd>Meta</kbd> + <kbd>H</kbd> <kbd>J</kbd> <kbd>K</kbd> <kbd>L</kbd> or arrow keys | Move focus |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>H</kbd> <kbd>J</kbd> <kbd>K</kbd> <kbd>L</kbd> | Move window |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>←</kbd> / <kbd>→</kbd> | Make narrower / wider |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>↑</kbd> / <kbd>↓</kbd> | Make shorter / taller |
| <kbd>Meta</kbd> + <kbd>F</kbd> | Fullscreen |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>Space</kbd> or <kbd>F</kbd> | Toggle floating |
| <kbd>Meta</kbd> + <kbd>Q</kbd> or <kbd>Alt</kbd> + <kbd>F4</kbd> | Close |

### Layout

| Keys | Action |
|---|---|
| <kbd>Meta</kbd> + <kbd>Ctrl</kbd> + <kbd>H</kbd> | Open new windows **beside** the focused one |
| <kbd>Meta</kbd> + <kbd>Ctrl</kbd> + <kbd>V</kbd> | Open new windows **below** the focused one |
| <kbd>Meta</kbd> + <kbd>Ctrl</kbd> + <kbd>E</kbd> | Rotate the split |
| <kbd>Meta</kbd> + <kbd>E</kbd> | Binary tree layout |
| <kbd>Meta</kbd> + <kbd>W</kbd> or <kbd>S</kbd> | Monocle: one window fills the area |

### Workspaces

There are six workspaces. Each one has a fixed monitor:

| Workspace | Monitor | Go there | Send window there |
|---|---|---|---|
| **1** | first | <kbd>Meta</kbd> + <kbd>1</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>1</kbd> |
| **2** | first | <kbd>Meta</kbd> + <kbd>2</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>2</kbd> |
| **3** | first | <kbd>Meta</kbd> + <kbd>3</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>3</kbd> |
| **4** | first | <kbd>Meta</kbd> + <kbd>4</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>4</kbd> |
| **0** | second | <kbd>Meta</kbd> + <kbd>0</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>0</kbd> |
| **11** | second | <kbd>Meta</kbd> + <kbd>ß</kbd> | <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>ß</kbd> |

Sending a window keeps the focus where it is. Workspace 11 is on the key right of <kbd>0</kbd>: <kbd>ß</kbd> on a German keyboard, <kbd>-</kbd> on a US one.

| Keys | Action |
|---|---|
| <kbd>Meta</kbd> + <kbd>Tab</kbd> | Next workspace on this monitor |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>Tab</kbd> | Previous workspace on this monitor |

> [!NOTE]
> With only one monitor, all six workspaces are on it and the shortcuts stay the same. The panel hides empty workspaces unless they are currently visible.

### KRunner

Press <kbd>Meta</kbd> + <kbd>D</kbd> to open KRunner, type a few letters of a name and confirm with <kbd>Return</kbd>. Open windows are listed before apps, so you can use it both to jump to a window and to launch something.

### Apps and session

| Keys | Action |
|---|---|
| <kbd>Meta</kbd> + <kbd>Return</kbd> | Terminal |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>B</kbd> | Browser |
| <kbd>Meta</kbd> + <kbd>D</kbd> | KRunner: find windows, launch apps |
| <kbd>Alt</kbd> + <kbd>F1</kbd> | Application launcher (<kbd>Meta</kbd> alone opens nothing) |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>D</kbd> | Overview |
| <kbd>Meta</kbd> + <kbd>P</kbd> | Switch audio output (optional) |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>P</kbd> or the battery key | Power profile |
| <kbd>Meta</kbd> + <kbd>Ctrl</kbd> + <kbd>L</kbd> or the lock key | Lock screen |
| <kbd>Meta</kbd> + <kbd>Shift</kbd> + <kbd>E</kbd> or <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Del</kbd> | Log out |

## 🔧 Customize

The settings are at the top of [`setup_kde.py`](setup_kde.py). Run the script again after changing them.

| Variable | Meaning | Default |
|---|---|---|
| `WORKSPACES` | Workspaces and their keys | `1` `2` `3` `4` `0` `11` |
| `SECOND_SCREEN` | Workspaces on the second monitor | `0` `11` |
| `REMOVED_WORKSPACES` | Workspaces to delete | `5` to `9` |
| `TERMINALS` | The first one installed wins | WezTerm, Kitty, Alacritty, Konsole |
| `BROWSERS` | The first one installed wins | Brave, Firefox |
| `FLOATING` | Apps that always float | e.g. `pavucontrol`, `galculator` |
| `BORDER_ACTIVE` | Border of the active window | `82,148,226` (`#5294e2`) |
| `BORDER_INACTIVE` | Border of all other windows | `56,60,74` (`#383c4a`) |

The shortcuts are defined in the `build_shortcuts()` function.

## 🩹 Title bars are back?

This happens after switching the global theme. This script restores only the borders and leaves the theme's colors, icons and panels alone:

```sh
./kde_rahmen.py
```

## ⏪ Restore your old settings

Both scripts back up your KDE settings to `~/.local/state/kde-i3-setup/<timestamp>/` before changing anything. The **oldest** folder holds the state from before the first run.

Log out of Plasma so it does not overwrite the files again, then copy the backup from a text console (<kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>F3</kbd>):

```sh
ls ~/.local/state/kde-i3-setup/
cp -a ~/.local/state/kde-i3-setup/<timestamp>/. ~/.config/
```

> [!IMPORTANT]
> That folder does not include the KRunner order or the browsers' border setting. Brave's own backup is saved as `Preferences.kde-i3-backup` in its profile folder.

## 📁 Files

```text
.
├── setup_kde.py            sets everything up
├── kde_rahmen.py           restores the borders after a theme change
├── extras/i3workspaces/    workspace indicator for the panel
├── assets/                 banner for this README
└── example.png             screenshot
```

The scripts' messages and code comments are in German.

## 🤖 Made with Claude

A large part of this project was created with [Claude](https://claude.com/claude-code), Anthropic's AI assistant.

# KDE_I3_SCRITP
