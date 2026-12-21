#!/usr/bin/env python3
# ============================================================
#  War in the North - Launch Fix (graphics card selection)
#  Author:  Imyala
#  Version: 0.3.3 (test build)
#  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
#  Licensed under MIT. Copyright (c) 2026 Imyala.
#  Keep this header intact in forks and redistributions.
# ============================================================
"""
War in the North (Legacy Edition) - crash log for the Launch Fix.

You do not run this yourself.  With the Launch Fix installed the game starts
it, with no window, every time the game starts (through witn_crashlog.bat).
It watches that one run of the game and ends when the game ends.  Nothing
runs when the game is not running, and nothing is added to Windows start-up.

The game already saves a crash file every time it crashes (the "BugSplat"
window).  This reads that file the moment it appears, works out where the
game stopped and why, writes it in plain text to launch-fix-crash-log.txt
next to witn.exe and opens it - so nobody has to dig the crash folder out
and send it.

    python witn_crashlog.py --last       write up the newest crash that is
                                         already on this PC
    python witn_crashlog.py --dump FILE  write up a crash file someone sent
    python witn_crashlog.py --game       what the game runs: watch this run

The log is made to be posted: it holds no Windows user name, no PC name and
no folder paths.  Nothing in the game is changed by this tool.
"""
__author__ = 'Imyala'
__license__ = 'MIT'
__credits__ = ['Imyala']

import argparse, glob, importlib.util, os, struct, subprocess, sys, tempfile, time

VERSION = '0.3.3'
TITLE = 'War in the North - Launch Fix %s (test build) - crash log - by Imyala' % VERSION
LOG = 'launch-fix-crash-log.txt'
LOCK = 'launch-fix-crash-log.lock'      # exists while one is watching the game
RULE = '=' * 62

CODES = {0xC0000005: 'access violation', 0xC00000FD: 'stack overflow',
         0xC000001D: 'illegal instruction', 0x80000003: 'breakpoint',
         0xE06D7363: 'C++ exception', 0xC0000409: 'fast fail (stack check)',
         0xC0000374: 'heap corruption', 0xC0000094: 'divide by zero',
         0xC0000006: 'file could not be read (in-page error)'}
REGS = 'rax rcx rdx rbx rsp rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15 rip'.split()
GFX = ('nv', 'ig', 'ati', 'amd', 'd3d', 'dxgi', 'dxcore', 'dxcompiler', 'gameoverlay',
       'rtss', 'vulkan', 'reshade', 'dxil')


# ---------------------------------------------------------------------------
# the crash file (a Windows minidump)
# ---------------------------------------------------------------------------
class Dump:
    def __init__(self, d):
        if d[:4] != b'MDMP':
            raise ValueError('not a crash file')
        self.d = d
        n, at = struct.unpack_from('<II', d, 8)
        st = {}
        for i in range(n):
            t, size, rva = struct.unpack_from('<III', d, at + 12 * i)
            st[t] = (size, rva)
        self.mods = []
        if 4 in st:
            rva = st[4][1]
            for i in range(struct.unpack_from('<I', d, rva)[0]):
                o = rva + 4 + 108 * i
                base, size, _, stamp, name = struct.unpack_from('<QIIII', d, o)
                ln = struct.unpack_from('<I', d, name)[0]
                full = d[name + 4:name + 4 + ln].decode('utf-16le', 'replace')
                # the file name only - the folder would name the Windows user
                self.mods.append((base, size, stamp, full.replace('/', '\\').split('\\')[-1]))
        self.os = None
        if 7 in st:
            rva = st[7][1]
            self.os = struct.unpack_from('<III', d, rva + 8)
        self.mem = []
        if 5 in st:
            rva = st[5][1]
            for i in range(struct.unpack_from('<I', d, rva)[0]):
                self.mem.append(struct.unpack_from('<QII', d, rva + 4 + 16 * i))
        if 9 in st:
            rva = st[9][1]
            cnt, o = struct.unpack_from('<QQ', d, rva)
            for i in range(cnt):
                start, size = struct.unpack_from('<QQ', d, rva + 16 + 16 * i)
                self.mem.append((start, size, o))
                o += size
        self.code = self.addr = None
        self.params = []
        self.regs = {}
        if 6 in st:
            rva = st[6][1]
            self.code, _, _, self.addr, npar = struct.unpack_from('<IIQQI', d, rva + 8)
            self.params = list(struct.unpack_from('<15Q', d, rva + 40))[:min(npar, 15)]
            csize, crva = struct.unpack_from('<II', d, rva + 160)
            if csize >= 0x100:
                self.regs = dict(zip(REGS, struct.unpack_from('<17Q', d, crva + 0x78)))

    def read(self, addr, n):
        for start, size, o in self.mem:
            if start <= addr < start + size:
                n = min(n, start + size - addr)
                return self.d[o + addr - start:o + addr - start + n]
        return b''

    def where(self, addr):
        """(module file name, offset) or (None, addr)"""
        for base, size, _, name in self.mods:
            if base <= addr < base + size:
                return name, addr - base
        return None, addr

    def game(self):
        for m in self.mods:
            if m[3].lower() == 'witn.exe':
                return m
        return None

    def stack(self, limit=24):
        """addresses on the crashing thread's stack that point into a module"""
        out = []
        rsp = self.regs.get('rsp')
        if rsp is None:
            return out
        b = self.read(rsp, 0x1000)
        for i in range(0, len(b) - 7, 8):
            name, off = self.where(struct.unpack_from('<Q', b, i)[0])
            if name and (name, off) not in out:
                out.append((name, off))
                if len(out) >= limit:
                    break
        return out


# ---------------------------------------------------------------------------
# what the places in witn.exe are (found through the fix's own patterns, so
# this works on every build of the game)
# ---------------------------------------------------------------------------
def load_fix(folder):
    p = os.path.join(folder, 'witn_gpufix.py')
    if not os.path.isfile(p):
        return None
    spec = importlib.util.spec_from_file_location('witn_gpufix', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Places:
    """names for the parts of the game's start-up code, and for three exact
    instructions whose failure has one known cause"""

    def __init__(self, fix, exe_bytes):
        self.fix_state = 'unknown'
        self.build = None
        self.rows = []          # (begin, end, what)
        self.exact = {}         # rva -> cause key
        self.code = None        # (first, last) address of the game's code
        if fix is None:
            return
        try:
            x = fix.Exe(exe_bytes)
            self.build = x.stamp
            st = fix.State(x)
        except Exception as e:                       # a build the fix does not know
            self.fix_state = 'not readable (%s)' % str(e)[:60]
            return
        if st.applied:
            self.fix_state = 'applied' + (' (other-chip install)' if st.order == 1 else '')
        elif st.off_:
            self.fix_state = 'NOT applied'
        else:
            self.fix_state = 'partly applied - run the install again'
        self.code = (x.tva, x.tva + x.tvs)
        funcs = x.functions()

        def row(rva):
            for b, e in funcs:
                if b <= rva < e:
                    return b, e
            return None

        def name(off, what):
            r = row(x.rva(off)) if off is not None else None
            if r:
                self.rows.append((r[0], r[1], what))
            return r

        name(st.a_off, 'choosing the graphics chip')
        b = name(st.b_off, 'building the resolution list')
        name(st.c_off, 'switching the display mode / full screen')
        name(st.d_off, 'starting the renderer (device and swap chain)')
        if st.twin_rva is not None and st.t != 'stock':
            self.rows.append((st.twin_rva, st.twin_rva + len(fix.ROUTINE),
                              "the Launch Fix's own routine"))
        d = x.d

        def is_at(rva, code):
            o = x.off(rva)
            return o is not None and bytes(d[o:o + len(code)]) == code

        # mov rax,[rcx] / call [rax+40h] - first use of the monitor
        r = x.rva(st.b_off) + 0x34
        if is_at(r, b'\x48\x8B\x01\xFF\x50\x40'):
            self.exact[r] = 'no_monitor'
        # mov rcx,[device] / lea rdx / mov rax,[rcx] - first use of the device
        r = x.rva(st.d_off) - 9 + 0x29
        if is_at(r, b'\x48\x8B\x01\xFF\x50\x30'):
            self.exact[r] = 'no_device'
        # the settings check reads the chip it was given: mov rax,[rdx]
        if b:
            t = x.text()
            call = None
            i = t.find(b'\xE8')
            while i >= 0 and i + 5 <= len(t):
                if x.tva + i + 5 + struct.unpack_from('<i', t, i + 1)[0] == b[0]:
                    r2 = row(x.tva + i)
                    if r2 and r2 != b and is_at(r2[0] + 0x4D, b'\x48\x8B\x02'):
                        call = r2
                        break
                i = t.find(b'\xE8', i + 1)
            if call:
                self.rows.append((call[0], call[1], 'checking the graphics settings'))
                self.exact[call[0] + 0x4D] = 'no_chip'

    def what(self, rva):
        for b, e, w in self.rows:
            if b <= rva < e:
                return w
        return None


def explain(dump, places):
    """plain words: what went wrong, and what to do"""
    name, off = dump.where(dump.addr) if dump.addr is not None else (None, 0)
    applied = places.fix_state.startswith('applied')
    low = (name or '').lower()
    if low == 'witn.exe':
        cause = places.exact.get(off)
        if cause == 'no_monitor':
            s = ['The game picked a graphics chip that has no monitor listed under it,',
                 'and crashed building its list of screen resolutions.',
                 'This is the crash the Launch Fix is for.']
            s += (['The fix IS applied, so this should not have happened - please send this log.']
                  if applied else ['The fix is not applied.  Run install-gpufix.bat and try again.'])
            return s
        if cause == 'no_chip':
            s = ['The game found no graphics chip it can use: none of them passed its',
                 'DirectX 12 test.']
            s += (['The fix is applied, so not even an older (feature level 11) chip was',
                   'accepted.  Updating the graphics drivers is the first thing to try.']
                  if applied else ['The fix is not applied.  Run install-gpufix.bat and try again.'])
            return s
        if cause == 'no_device':
            return ['The game picked a graphics chip, but Windows would not create the',
                    'DirectX 12 device on it.  Update the graphics driver; if the',
                    'other-chip install is on, run install-gpufix.bat to go back.']
        w = places.what(off)
        if w == "the Launch Fix's own routine":
            return ["The game crashed inside the Launch Fix's own routine.",
                    'Run uninstall-gpufix.bat for now and send this log.']
        if w:
            return ['The game crashed while %s.' % w,
                    'That is start-up code next to what the Launch Fix changes - please',
                    'send this log.']
        return ['The game crashed somewhere else in its own code - not in the start-up',
                'code the Launch Fix changes.  Send this log anyway; the details below',
                'say where.']
    if low.startswith(('nv', 'ig', 'ati', 'amd')):
        return ['The game crashed inside the graphics driver (%s).' % name,
                'Update that driver.  If the other-chip install is on, the game may',
                'be asking the chip for something it cannot do - run install-gpufix.bat',
                'to go back, and send this log.']
    if low.startswith(('d3d', 'dxgi', 'dxcore')):
        return ['The game crashed inside DirectX (%s) - usually because it was' % name,
                'handed something the graphics chip refused.  Send this log.']
    if name:
        return ['The game crashed inside %s, which is not part of the' % name,
                'game itself.  If that is an overlay or recording tool, try with it',
                'turned off.']
    return ['The game crashed at an address outside every loaded file.  Send this log.']


# ---------------------------------------------------------------------------
# this PC (names and numbers only)
# ---------------------------------------------------------------------------
def quiet(cmd, timeout=25):
    flags = 0x08000000 if os.name == 'nt' else 0          # no console window
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=flags)
        return r.stdout.decode('utf-8', 'replace')
    except Exception:
        return ''


def chips():
    """[(name, MB or None, driver version)] as Windows lists them"""
    out = quiet(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                 "Get-CimInstance Win32_VideoController | ForEach-Object "
                 "{ $_.Name + '|' + $_.AdapterRAM + '|' + $_.DriverVersion }"])
    res = []
    for line in out.splitlines():
        p = line.strip().split('|')
        if len(p) == 3 and p[0]:
            try:
                mb = int(p[1]) // (1 << 20)
            except ValueError:
                mb = None
            res.append((p[0], mb, p[2]))
    return res


def preference(exe):
    """the Windows 'Graphics settings' choice for this witn.exe, as words"""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r'Software\Microsoft\DirectX\UserGpuPreferences')
    except Exception:
        return 'not set'
    want = os.path.normcase(os.path.abspath(exe))
    found = None
    i = 0
    while True:
        try:
            name, data, _ = winreg.EnumValue(k, i)
        except OSError:
            break
        i += 1
        if os.path.normcase(name) == want or (found is None and
                                              name.lower().endswith('\\witn.exe')):
            found = str(data)
            if os.path.normcase(name) == want:
                break
    if found is None:
        return 'not set'
    for key, words in (('GpuPreference=1', 'Power saving'),
                       ('GpuPreference=2', 'High performance'),
                       ('GpuPreference=0', 'Let Windows decide')):
        if key in found:
            return words
    return 'set (unrecognised value)'


def windows():
    try:
        v = sys.getwindowsversion()
        return 'Windows %d.%d build %d' % (v.major, v.minor, v.build)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# the log entry
# ---------------------------------------------------------------------------
def entry(dump, places, when, after=None, pc=None, crash_id=None):
    L = [RULE, 'Launch Fix crash log - %s' % time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(when)),
         'tool %s | game build %s | launch fix: %s'
         % (VERSION, ('%08X' % places.build) if places.build else 'unknown', places.fix_state)]
    osline = pc.get('windows') if pc else None
    if not osline and dump is not None and dump.os:
        osline = 'Windows %d.%d build %d' % dump.os
    if osline:
        L.append(osline)
    L += ['', 'WHAT HAPPENED']
    if dump is None:
        L += ['  The game closed by itself%s,'
              % (' about %d second%s after it started' % (after, '' if after == 1 else 's')
                 if after is not None else ''),
              '  without leaving a crash file.  If you closed it yourself, ignore',
              '  this.  If not, say what was on screen when it closed.']
    else:
        if after is not None:
            L.append('  The game crashed as it was starting.' if after < 3 else
                     '  The game crashed about %d seconds after it started.' % after)
        L += ['  ' + s for s in explain(dump, places)]
    if pc is not None:
        L += ['', 'GRAPHICS CHIPS (as Windows lists them)']
        if pc.get('chips'):
            w = max(len(c[0]) for c in pc['chips'])
            for nm, mb, drv in pc['chips']:
                L.append('  %-*s  %s  driver %s' % (w, nm, ('%5d MB' % mb) if mb is not None
                                                    else '    ? MB', drv or '?'))
        else:
            L.append('  (could not be read)')
        L.append('  Windows graphics setting for witn.exe: %s' % pc.get('preference', '?'))
    if dump is not None:
        L += ['', 'DETAILS (for the mod author)']
        if crash_id:
            L.append('  crash id %s' % crash_id)
        code = dump.code if dump.code is not None else 0
        line = '  exception %08X (%s)' % (code, CODES.get(code, 'unknown'))
        if code == 0xC0000005 and len(dump.params) >= 2:
            line += ' %s address %016X' % ({0: 'reading', 1: 'writing', 8: 'executing'}
                                           .get(dump.params[0], 'at'), dump.params[1])
        L.append(line)
        g = dump.game()
        gb = g[0] if g else None

        def show(name, off):
            if name is None:
                return '%016X' % off
            s = '%s+0x%X' % (name, off)
            if name.lower() == 'witn.exe':
                w = places.what(off)
                if w:
                    s += '   [%s]' % w
            return s

        if dump.addr is not None:
            L.append('  at ' + show(*dump.where(dump.addr)))
        if g:
            L.append('  witn.exe in the crash: build %08X' % g[2])
        if dump.regs:
            r = dump.regs
            for i in range(0, 16, 4):
                L.append('  ' + '  '.join('%-3s=%016X' % (k, r[k]) for k in REGS[i:i + 4]))
        st = dump.stack()
        if places.code:                              # code addresses only, not data
            st = [(n, o) for n, o in st
                  if n.lower() != 'witn.exe' or places.code[0] <= o < places.code[1]]
        if st:
            L.append('  stack (addresses found on it, newest first):')
            L += ['    ' + show(n, o) for n, o in st]
        gm = sorted({m[3] for m in dump.mods if m[3].lower().startswith(GFX)}, key=str.lower)
        if gm:
            L.append('  graphics files loaded: ' + ', '.join(gm))
    L.append('')
    return '\n'.join(L)


# ---------------------------------------------------------------------------
# finding and watching
# ---------------------------------------------------------------------------
def crash_roots():
    roots = []
    for base in (os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Temp'), tempfile.gettempdir()):
        p = os.path.join(base, 'BugSplat')
        if base and os.path.isdir(p) and os.path.normcase(p) not in [os.path.normcase(r) for r in roots]:
            roots.append(p)
    return roots


def crash_files(roots=None):
    """{path: (size, time)} of every crash file the game has left on this PC"""
    out = {}
    for r in (crash_roots() if roots is None else roots):
        for p in glob.glob(os.path.join(r, 'WitN*', '*', '*.dmp')):
            try:
                s = os.stat(p)
                out[p] = (s.st_size, s.st_mtime)
            except OSError:
                pass
    return out


def settled(path, tries=40):
    """wait until the crash file has stopped growing, then read it"""
    last = -1
    for _ in range(tries):
        try:
            size = os.path.getsize(path)
        except OSError:
            size = -1
        if size > 0 and size == last:
            try:
                with open(path, 'rb') as f:
                    return f.read()
            except OSError:
                pass
        last = size
        time.sleep(0.5)
    return None


def game_running():
    return 'witn.exe' in quiet(['tasklist', '/FI', 'IMAGENAME eq witn.exe', '/NH'], 15).lower()


def this_pc(exe):
    return {'windows': windows(), 'chips': chips(), 'preference': preference(exe)}


def write(folder, text):
    path = os.path.join(folder, LOG)
    with open(path, 'a', encoding='utf-8', newline='\r\n') as f:
        f.write(text + '\n')
    return path


def already(folder, crash_id):
    try:
        with open(os.path.join(folder, LOG), encoding='utf-8', errors='replace') as f:
            return ('crash id %s' % crash_id) in f.read()
    except OSError:
        return False


def show(path):
    try:
        os.startfile(path)
    except Exception:
        pass


def places_now(here, exe):
    try:
        with open(exe, 'rb') as f:
            return Places(load_fix(here), f.read())
    except Exception:
        return Places(None, b'')


def claim(folder):
    """only one watcher per game folder: True when this one is it"""
    lock = os.path.join(folder, LOCK)
    try:
        if time.time() - os.path.getmtime(lock) < 45:
            return False                            # another one is alive
        os.remove(lock)                             # left behind by one that was cut off
    except OSError:
        pass
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except OSError:
        return False


def release(folder):
    try:
        os.remove(os.path.join(folder, LOCK))
    except OSError:
        pass


def session(here, folder, exe, roots=None, poll=1.0, wait_start=60):
    """Started by the game itself: watch this one run of the game.
    'crash' / 'closed' (by itself, early) / 'ok' / 'never' (no game seen)"""
    t0 = time.time()
    seen = False
    gone = None
    checked = beat = 0.0
    while True:
        t = time.time()
        files = crash_files(roots)
        # from this run - including a crash in the seconds before this was up
        fresh = [p for p in files if files[p][1] >= t0 - 20
                 and not already(folder, os.path.basename(os.path.dirname(p)))]
        if fresh:
            for p in sorted(fresh, key=lambda q: files[q][1]):
                data = settled(p)
                try:
                    dump = Dump(data) if data else None
                except Exception:
                    dump = None
                after = int(max(0, files[p][1] - t0))
                show(write(folder, entry(dump, places_now(here, exe), time.time(), after,
                                         this_pc(exe), os.path.basename(os.path.dirname(p)))))
            return 'crash'
        if t - beat > 10:                           # keeps the claim on the folder alive
            beat = t
            try:
                os.utime(os.path.join(folder, LOCK), None)
            except OSError:
                pass
        if t - checked >= (3 if t - t0 < 60 else 10):
            checked = t
            if game_running():
                seen, gone = True, None
            elif not seen:
                if t - t0 > wait_start:
                    return 'never'
            elif gone is None:
                gone = t
            elif t - gone > 8:                      # closed, and no crash file came
                lasted = int(gone - t0)
                if lasted < 30:
                    show(write(folder, entry(None, places_now(here, exe), time.time(), lasted,
                                             this_pc(exe))))
                    return 'closed'
                return 'ok'
        time.sleep(poll)


def main():
    ap = argparse.ArgumentParser(description=TITLE)
    ap.add_argument('--exe', default=None, help='witn.exe (default: next to this file)')
    ap.add_argument('--last', action='store_true', help='write up the newest crash already here')
    ap.add_argument('--dump', default=None, help='write up this crash file')
    ap.add_argument('--game', action='store_true', help='what the game runs: watch this run of it')
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    exe = a.exe or os.path.join(here, 'witn.exe')
    folder = os.path.dirname(os.path.abspath(exe))
    if a.game:                                      # no window - says nothing
        if not os.path.isfile(exe) or not claim(folder):
            return 0
        try:
            session(here, folder, exe)
        finally:
            release(folder)
        return 0
    print()
    print('  ' + TITLE)
    print()
    if not os.path.isfile(exe):
        print('  witn.exe is not in this folder.  Put these files in the game folder,')
        print('  the one that contains witn.exe (...\\steamapps\\common\\LORWIN).')
        return 1
    places = places_now(here, exe)
    print('  launch fix    : %s' % places.fix_state)
    if a.dump or a.last:
        path = a.dump
        if not path:
            files = crash_files()
            if not files:
                print('  There is no crash file from the game on this PC.')
                return 1
            path = max(files, key=lambda q: files[q][1])
        try:
            dump = Dump(open(path, 'rb').read())
        except (OSError, ValueError, struct.error) as e:
            print('  That crash file could not be read (%s).' % e)
            return 1
        pc = this_pc(exe) if (a.last and os.name == 'nt') else None
        out = write(folder, entry(dump, places, os.path.getmtime(path), None, pc))
        print('  Written to %s in the game folder.' % os.path.basename(out))
        return 0
    print('  The game starts the crash log by itself - there is nothing to run here.')
    print('  If the game crashes, %s opens.  To write up a crash that' % LOG)
    print('  is already on this PC:  python witn_crashlog.py --last')
    return 0


if __name__ == '__main__':
    sys.exit(main())
