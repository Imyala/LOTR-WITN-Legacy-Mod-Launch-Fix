#!/bin/sh
# ============================================================
#  War in the North - Launch Fix (graphics card selection)
#  Author:  Imyala
#  Version: 0.3 (test build)
#  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
#  Licensed under MIT. Copyright (c) 2026 Imyala.
#  Keep this header intact in forks and redistributions.
# ============================================================
# ./test.sh <witn.exe> [<another witn.exe> ...]
# Runs every made-up PC in harness.c against each file given.
d=$(dirname "$0")
[ -x "$d/harness" ] || gcc -O1 -o "$d/harness" "$d/harness.c" || exit 1
for exe in "$@"; do
    echo "######## $exe"
    a=$(python3 "$d/addrs.py" "$exe") || exit 1
    for s in 1 2 3 4 5 6 7 8 9 10 11; do "$d/harness" "$exe" $a $s; done
done
