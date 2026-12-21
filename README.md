<!--
============================================================
 War in the North - Launch Fix (graphics card selection)
 Author:  Imyala
 Version: 0.3 (test build)
 Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix

 Licensed under MIT. Copyright (c) 2026 Imyala.
 Keep this header intact in forks and redistributions.
============================================================
-->

# War in the North - Launch Fix

Fixes the crash at start-up (a BugSplat crash report and no game window) in **The Lord of the Rings: War in the North - Legacy Edition** on Steam, on PCs with two graphics chips. Works on Windows 10 and Windows 11.

**Version 0.3 (test build)** by [Imyala](https://github.com/Imyala) supports the launch build, Patch 1 and Patch 2.

> [!WARNING]
> This is a test build. It has been checked against the game's own start-up code, but it has not yet been confirmed on every kind of affected PC, so it may take a round or two to get right on yours. Please [say how it went](https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix/issues), whether it worked or not.

[Who it is for](#who-it-is-for) · [Installation](#installation) · [Older NVIDIA chips](#laptops-with-an-older-nvidia-chip) · [Troubleshooting](#troubleshooting) · [Uninstall](#uninstall) · [How it works](#how-it-works) · [Changelog](#changelog)

## Who it is for

The game closes, or shows a BugSplat crash report, before its window appears, and your PC is one of these:

- **A laptop with two graphics chips** — built-in Intel or AMD graphics plus an NVIDIA or AMD chip.
- **A desktop with two graphics cards**, or with the monitor plugged into the motherboard instead of the graphics card.
- **An older DirectX 12 card that stops at "feature level 11"** — GeForce 600/700, GTX 750 / 750 Ti, 820M–940MX, MX110, MX130, Intel HD 4000–6000.

It is not a Windows 10 problem. The same crash happens on Windows 11.

## What it changes

- **No more crash** — The game picks the same graphics chip as always. When that chip has no monitor listed under it, the game now uses the monitor that is there instead of crashing.
- **Older cards** — A card that only reaches feature level 11 is used when the PC has no newer one, instead of crashing.
- **Nothing else** — On a PC where the game already starts, nothing changes.

## Installation

1. Install [Python 3](https://www.python.org/downloads/). Select **Add python.exe to PATH** in the installer.
2. Extract **every file** from the mod ZIP into the game folder containing `witn.exe`. In Steam, right-click the game and select **Manage → Browse local files**.
3. Quit the game completely, then run `install-gpufix.bat`.
4. Launch the game.

> [!IMPORTANT]
> Run `install-gpufix.bat` again after each game update.

If you set `witn.exe` to **Power saving** or **High performance** in the Windows graphics settings to get past the crash, you can remove that setting again once the fix is installed.

### Using other mods too

Install the other mods first and this fix last. The [Widescreen Mod](https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Widescreen-Splitscreen) rebuilds `witn.exe` every time its installer runs, so before running it again:

1. Run `uninstall-gpufix.bat`.
2. Run the Widescreen Mod's `install.bat`.
3. Run `install-gpufix.bat`.

## Laptops with an older NVIDIA chip

This applies to laptops with an MX110, MX130 or 920M–940MX next to built-in graphics.

After the normal install the game runs on the built-in Intel or AMD chip, because that is the only chip in such a laptop that offers what the game asks for (feature level 12). The NVIDIA chip is the faster of the two, so this is where better graphics settings would come from. To put the game on it:

1. Quit the game, then run `install-gpufix-other-chip.bat`.
2. Launch the game.
3. Set your graphics options again. The game resets them when it sees a different chip.

> [!NOTE]
> This is the untested part. The game was not made for these chips, so it may look wrong, refuse to start or be no faster. Run `install-gpufix.bat` again to go back to the built-in chip.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `witn.exe is not in this folder` | Extract all mod files into the folder containing `witn.exe`. |
| Python not found | Reinstall Python 3 and select **Add python.exe to PATH**. |
| `Windows would not let this write to witn.exe` | Quit the game completely. If it still fails, right-click `install-gpufix.bat` and select **Run as administrator**. |
| **Windows protected your PC** appears | Select **More info → Run anyway**. |
| The crash came back after a game update or after installing another mod | Run `install-gpufix.bat` again. |
| The game looks wrong after `install-gpufix-other-chip.bat` | Run `install-gpufix.bat` to go back to the built-in chip. |

### If it still crashes

[Open a GitHub issue](https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix/issues) and say which step you reached. Paste the **full output from the installer window**, and have these two things ready:

1. **A DxDiag report** — Press **Win+R**, type `dxdiag`, press **Enter**, wait for the green bar to finish, then select **Save All Information**.
2. **The crash folder** — Paste `%LOCALAPPDATA%\Temp\BugSplat\WitN-Steam-558552` into the File Explorer address bar and zip the newest folder inside it. Copy it **before** pressing **Send** in the crash window, because the folder can be removed once the report has gone.

> [!CAUTION]
> Both files contain the name of your PC and your Windows user name. Do not attach them to a public issue. Say that you have them and share them privately.

## Uninstall

Choose either method.

### Installer

Run `uninstall-gpufix.bat`. It puts back exactly the bytes the fix changed, so other mods are left alone.

### Steam

Right-click the game in your Steam library, then select **Properties → Installed Files → Verify integrity of game files**. This also removes every other mod that changes `witn.exe`.

## How it works

At start-up the game picks the graphics chip with the most dedicated video memory among those that can create a DirectX 12 device at feature level 12_0. It then asks **that** chip for its first monitor, once to build the resolution list and again to go full screen, and uses the answer without checking it.

Windows lists a monitor under one chip only. On a laptop with two chips that is the chip Windows has assigned to the game. When the game picked the other chip there is no monitor to be had, the answer is empty, and the game reads through a null pointer:

```text
access violation reading 0 at witn.exe + 0x7A6ACC   (Patch 2)
```

When no chip offers 12_0 at all, no chip is picked and the game crashes a few instructions later, at `witn.exe + 0x7A679D`.

The fix makes both monitor requests fall back to the first monitor of any chip, and lets a feature level 11_0 chip be used when nothing better is present. Nothing in `witn.exe` is moved or resized: the new code is written over the body of a function the game never calls, and three call sites are redirected to it. A backup is kept as `witn.exe.gpufixbak`.

```powershell
python witn_gpufix.py --check      # say what is applied, change nothing
python witn_gpufix.py --revert     # put the original bytes back
```

## Changelog

| Version | Changes |
| --- | --- |
| **0.3 (test build)** | First public test build. |

## Source

[`routine.s`](routine.s) contains the source code for the routine built into [`witn_gpufix.py`](witn_gpufix.py).

[`test/`](test) is a test bench for Linux. It runs the game's own card-choosing code from your `witn.exe` against made-up sets of graphics cards, so the crash and the fix can be checked without owning the hardware.

## Licence and credits

Copyright © 2026 Imyala. Released under the [MIT Licence](LICENSE).

You’re welcome to fork the mod, improve it or include it in a mod pack. Keep the header intact, credit **Imyala** and link back to the original mod or its [GitHub repository](https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix). If you release a modified version, describe what you changed.

This is an unofficial fan mod. It is not affiliated with or endorsed by the game's developers or publishers, and it contains no game files.
