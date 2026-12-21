============================================================
 War in the North - Launch Fix (graphics card selection)
 Author:  Imyala
 Version: 0.3 (test build)
 Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
 Licensed under MIT. Copyright (c) 2026 Imyala.
 Keep this header intact in forks and redistributions.
============================================================

For The Lord of the Rings: War in the North - Legacy Edition (Steam),
Windows 10 and Windows 11.
TEST BUILD - please report back whether the game starts.


WHO THIS IS FOR
---------------
The game closes or shows a BugSplat crash report before its window appears,
and your PC is one of these:

  * a laptop with two graphics chips (Intel or AMD built in + NVIDIA/AMD)
  * a desktop with two graphics cards, or with the monitor plugged into the
    motherboard instead of the graphics card
  * an older DirectX 12 card that stops at "feature level 11"
    (GeForce 600/700, GTX 750 / 750 Ti, 820M-940MX, MX110, MX130,
    Intel HD 4000-6000)

It is not a Windows 10 problem.  The same crash happens on Windows 11.


INSTALL
-------
1. Copy every file from this package into the game folder (the one that
   contains witn.exe - in Steam: right-click the game > Manage > Browse
   local files).
2. Run install-gpufix.bat.  It needs Python 3 (python.org - tick
   "Add python.exe to PATH" when installing).
3. Start the game.

A backup is kept as witn.exe.gpufixbak.

UNINSTALL: run uninstall-gpufix.bat (or verify the game files in Steam).

USING OTHER MODS TOO?  Install them first and this fix last.  The
Widescreen Mod rebuilds witn.exe each time its installer runs, so before
running it again: uninstall-gpufix.bat, then the Widescreen install, then
install-gpufix.bat.


WHAT IT CHANGES
---------------
At start-up the game picks the graphics chip with the most video memory and
then asks that chip for its monitor.  On a PC with two chips Windows lists
the monitor under only one of them.  When the game picked the other one it
got no monitor back, used the empty answer anyway, and crashed.

With the fix:

* The game picks the same chip as always - but when that chip has no
  monitor listed, it uses the monitor that is there instead of crashing.
* A card that only reaches feature level 11 is used when the PC has no
  newer one, instead of crashing.

On a PC where the game already starts, nothing changes.

You can still tell Windows which chip the monitor belongs to:
    Windows 11:  Settings > System > Display > Graphics
    Windows 10:  Settings > System > Display > Graphics settings
add witn.exe, press Options, pick "High performance" or "Power saving".
Without the fix, changing that setting is often enough to get in.


LAPTOP WITH AN OLDER NVIDIA CHIP?  (MX110, MX130, 920M-940MX ...)
-----------------------------------------------------------------
After the normal install the game runs on the built-in Intel/AMD chip,
because that is the only chip in such a laptop that offers what the game
asks for (feature level 12).  The NVIDIA chip is the faster of the two, so
this is where better graphics settings would come from.  To put the game
on it:

1. Run install-gpufix-other-chip.bat and start the game.
2. Your graphics options go back to their defaults when the game sees a
   different chip - set them again in the game's options.

This is the untested part: the game was not made for these chips.  If it
looks wrong, will not start or is no faster, run install-gpufix.bat again
to go back to the built-in chip.  Either way, please say what happened.


IF IT STILL CRASHES
-------------------
Say so at
    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix/issues
and have these two things ready:

1. A DxDiag report: press Win+R, type  dxdiag , press Enter, wait for the
   green bar, "Save All Information...".
2. The newest folder from
       %LOCALAPPDATA%\Temp\BugSplat\WitN-Steam-558552
   (paste that line into the File Explorer address bar).  Copy it before
   pressing Send in the crash window - the folder can be removed once the
   report has gone.
   Both files name your PC and your Windows user - send them privately, or
   take them down again afterwards.


Unofficial fan mod.  Not affiliated with or endorsed by the game's
developers or publishers.  No game files are included.
MIT licence - see LICENSE.  Made by Imyala.
https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
