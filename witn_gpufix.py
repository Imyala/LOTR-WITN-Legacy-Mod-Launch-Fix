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
War in the North (Legacy Edition) - launch fix for the crash before the
first window ("BugSplat" at start-up) on PCs with two graphics chips or an
older DirectX 12 card.  Windows 10 and Windows 11.

    python witn_gpufix.py                  apply the fix to witn.exe
    python witn_gpufix.py --check          say what is applied, change nothing
    python witn_gpufix.py --revert         put the original bytes back
    python witn_gpufix.py --older-chip     testers: pick by video memory
                                           alone, so an older (feature level
                                           11) chip with more of it is used
    python witn_gpufix.py --no-crash-log   the fix without the crash log

WHAT THE GAME DOES (read from witn.exe; the same code is in the launch
build, Patch 1 and Patch 2)
----------------------------------------------------------------------
At start-up the game walks the graphics cards, throws out any that cannot
make a DirectX 12 device at feature level 12_0, and keeps the one with the
most dedicated video memory.  It then asks THAT card for its first monitor
(to build the resolution list, and again to go full screen) and uses the
answer without looking at it.

Windows lists a monitor under one card only: on a laptop with two graphics
chips, under the chip Windows has assigned to the game.  When the card the
game picked is not that one, there is no monitor to be had, the answer is
empty, and the game reads through a null pointer:

    access violation reading 0 at witn.exe + 0x7A6ACC   (Patch 2)

That is the whole crash.  It has nothing to do with the Windows version.
A second one sits next to it: when no card offers 12_0 at all, no card is
kept and the game falls over a few instructions later.

WHAT THIS CHANGES
-----------------
 monitor        Both places that ask the card for its monitor now fall back
                to the first monitor of any card when the picked card has
                none.  The game then starts on the card it picked.
 choice         Still the game's own rule - the card with the most video
                memory among those that offer 12_0 - so the same card is
                chosen as before on every PC, including the ones where that
                used to crash.  Between two equal cards the one with the
                monitor wins.
 feature level  A card that only reaches feature level 11_0 is used when
                there is no 12_0 card at all, instead of crashing.  With
                --older-chip it is also used when it simply has more video
                memory than the 12_0 one (an NVIDIA MX110/MX130/9xxM beside
                built-in Intel graphics).  The game asks for 12_0 in one
                place only and never asks a card what else it supports, and
                its shaders are Shader Model 6.0 with no optional features -
                but how it looks on such a chip has to be seen on one.

 crash log      When witn_crashlog.py and witn_crashlog.bat are in the game
                folder, the game is made to start the crash log itself: the
                first time it looks for a graphics chip it also asks Windows
                to run witn_crashlog.bat with no window.  That waits beside
                the game and, if the game crashes, writes what went wrong to
                launch-fix-crash-log.txt.  It ends when the game ends, and
                nothing is added to Windows start-up.  If the two files are
                later removed the game starts as before - the request just
                finds nothing to run.

Nothing is moved or resized in witn.exe.  The new code is written over the
body of a function the game never calls (an unused copy of its own
card-choosing function); three call sites are redirected to it.  A backup
is kept as witn.exe.gpufixbak, and --revert puts back exactly the bytes
that were changed, so other mods applied before or after are left alone.

If another mod's installer rebuilds witn.exe from its own backup, run this
again afterwards.
"""
__author__ = 'Imyala'
__license__ = 'MIT'
__credits__ = ['Imyala']

import argparse, json, os, re, shutil, struct, sys

VERSION = '0.3.3'
TITLE = 'War in the North - Launch Fix %s (test build) - by Imyala' % VERSION

IID_D3D12DEVICE = bytes.fromhex('f1199818b61d574bbe541821339b85f7')

# ---------------------------------------------------------------------------
# The routine.  It replaces the body of the unused twin of the card-choosing
# function: the twin's own 22-byte prologue is kept and the routine leaves
# through an epilogue of the same shape, so the unwind data the game already
# has for these addresses still describes the stack.  rbx/rbp are not changed.
#
#   edx = 0     rcx = card, r8 = &output
#               the card's first monitor; when it has none, the first
#               monitor of any card of the same factory
#   edx = 2/1   from the choosing loop (rbp = its frame, r10 =
#               D3D12CreateDevice, r11 = IID of ID3D12Device): replaces the
#               video-memory figure the loop compares with a rank -
#               2: a 12_0 card before an 11_0 card, then video memory
#               1: video memory alone
#               a monitor only breaks a tie; 0 = neither 12_0 nor 11_0, the
#               loop skips the card
#
#   twin:  mov rax,rsp / mov [rax+18h],rbx / mov [rax+20h],rbp     (stock)
#          push rsi / push rdi / push r14 / sub rsp,170h           (stock)
#          test edx,edx / jnz rank
#          mov rsi,r8 / and qword [rsi],0 / mov rdi,rcx
#          mov rax,[rcx] / call [rax+38h]          ; card->EnumOutputs(0,out)
#          cmp qword [rsi],0 / jne done
#          and qword [rsp+30h],0 / mov rcx,rdi / mov rax,[rcx]
#          lea rdx,[iid_factory] / lea r8,[rsp+30h]
#          call [rax+30h]                          ; card->GetParent(.., &f)
#          mov r14,[rsp+30h] / test r14,r14 / jz done / xor edi,edi
#   next:  and qword [rsp+38h],0 / mov rcx,r14 / mov rax,[rcx] / mov edx,edi
#          lea r8,[rsp+38h] / call [rax+38h]       ; f->EnumAdapters(i,&a)
#          mov rcx,[rsp+38h] / test rcx,rcx / jz last
#          mov rax,[rcx] / xor edx,edx / mov r8,rsi
#          call [rax+38h]                          ; a->EnumOutputs(0,out)
#          mov rcx,[rsp+38h] / mov rax,[rcx] / call [rax+10h]  ; a->Release
#          cmp qword [rsi],0 / jne last / inc edi / cmp edi,16 / jb next
#   last:  mov rcx,r14 / mov rax,[rcx] / call [rax+10h]        ; f->Release
#   done:  add rsp,170h / pop r14 / pop rdi / pop rsi / ret
#   rank:  mov esi,edx / mov r14,r10 / mov rdi,r11
#          mov rcx,[rbp+A0h] / mov edx,C000h / mov r8,rdi / xor r9d,r9d
#          call r14 / test eax,eax / jns lvl12     ; 12_0 ?
#          mov rcx,[rbp+A0h] / mov edx,B000h / mov r8,rdi / xor r9d,r9d
#          call r14 / test eax,eax / js none       ; 11_0 ?
#          xor esi,esi
#   lvl12: shr esi,1 / mov edi,esi / xor esi,esi
#          and qword [rsp+30h],0 / mov rcx,[rbp+A0h] / mov rax,[rcx]
#          xor edx,edx / lea r8,[rsp+30h]
#          call [rax+38h]                          ; card->EnumOutputs(0,&o)
#          mov rcx,[rsp+30h] / test rcx,rcx / jz key
#          mov rax,[rcx] / call [rax+10h]          ; o->Release
#          inc esi
#   key:   shl rdi,63 / mov rax,[rbp+40h] / shr rax,3
#          lea rax,[rsi+rax*2+2] / or rax,rdi / jmp store
#   none:  xor eax,eax
#   store: mov [rbp+40h],rax / jmp done
#   iid_factory: IDXGIFactory {7B7166EC-21C7-44AE-B21A-C9AE321AE369}
#          "Launch Fix 0.3 Imyala"
# ---------------------------------------------------------------------------
ROUTINE = bytes.fromhex(
    '488bc44889581848896820565741564881ec7001000085d20f85950000004c89c6'
    '488326004889cf488b01ff503848833e0075734883642430004889f9488b01488d'
    '15fb0000004c8d442430ff50304c8b7424304d85f6744e31ff4883642438004c89'
    'f1488b0189fa4c8d442438ff5038488b4c24384885c97423488b0131d24989f0ff'
    '5038488b4c2438488b01ff501048833e007507ffc783ff1072bd4c89f1488b01ff'
    '50104881c470010000415e5f5ec389d64d89d64c89df488b8da0000000ba00c000'
    '004989f84531c941ffd685c0791b488b8da0000000ba00b000004989f84531c941'
    'ffd685c0784a31f6d1ee89f731f6488364243000488b8da0000000488b0131d24c'
    '8d442430ff5038488b4c24304885c97408488b01ff5010ffc648c1e73f488b4540'
    '48c1e803488d4446024809f8eb0231c048894540e965ffffffec66717bc721ae44'
    'b21ac9ae321ae3694c61756e63682046697820302e3320496d79616c6100')
PROLOGUE = 22                      # the twin's own first bytes, left alone
assert len(ROUTINE) == 360 and b'Imyala' in ROUTINE
# the routine as the 0.2 test build wrote it - same place, same size, same call
# sites - so that this build can replace it or take it off
OLDER = [bytes.fromhex(
    '488bc44889581848896820565741564881ec7001000085d20f85950000004c89c6'
    '488326004889cf488b01ff503848833e0075734883642430004889f9488b01488d'
    '15fa0000004c8d442430ff50304c8b7424304d85f6744e31ff4883642438004c89'
    'f1488b0189fa4c8d442438ff5038488b4c24384885c97423488b0131d24989f0ff'
    '5038488b4c2438488b01ff501048833e007507ffc783ff1072bd4c89f1488b01ff'
    '50104881c470010000415e5f5ec389d64d89d64c89df488b8da0000000ba00c000'
    '004989f84531c941ffd685c0791d488b8da0000000ba00b000004989f84531c941'
    'ffd685c0784931ffeb0289f7488364243000488b8da0000000488b0131d24c8d44'
    '2430ff5038488b4c24304885c9740b488b01ff501083c70329f748c1e73e488b45'
    '4048c1e80348ffc04809f8eb0231c048894540e966ffffffec66717bc721ae44b2'
    '1ac9ae321ae3694c61756e63682046697820302e3220496d79616c6100cc')]
assert all(len(o) == 360 for o in OLDER)

# the unused twin as the game ships it: prologue + its first two instructions
TWIN_STOCK = re.compile(re.escape(ROUTINE[:PROLOGUE] + bytes.fromhex('488bd94c8d4010')))

# --- A: the choosing loop -------------------------------------------------
#   mov rcx,[rbp+A0h] / lea r8,[iid] / xor r9d,r9d / mov edx,C000h
#   call D3D12CreateDevice / test eax,eax / js skip        <- 31 bytes
#   cmp [rbp+40h],rdi / jbe skip                           <- stays
A_STOCK = re.compile(rb'\x48\x8B\x8D\xA0\x00\x00\x00\x4C\x8D\x05(....)\x45\x33\xC9'
                     rb'\xBA\x00\xC0\x00\x00\xE8(....)\x85\xC0\x78(.)'
                     rb'\x48\x39\x7D\x40\x76(.)', re.S)
#   mov edx,order / lea r10,[D3D12CreateDevice] / lea r11,[iid]
#   call routine / jmp +5 / int3 x5
A_DONE = re.compile(rb'\xBA([\x01\x02])\x00\x00\x00\x4C\x8D\x15(....)\x4C\x8D\x1D(....)'
                    rb'\xE8(....)\xEB\x05\xCC\xCC\xCC\xCC\xCC'
                    rb'\x48\x39\x7D\x40\x76(.)', re.S)
A_LEN = 31
# --- B: the resolution list -----------------------------------------------
#   xor r14d,r14d / xor edx,edx / [mov [r11+18h],r14 / mov rcx,r9 /
#   call [rax+38h]] / mov rcx,[rsp+..]
B_HEAD = b'\x45\x33\xF6\x33\xD2'
B_OLD = b'\x4D\x89\x73\x18\x49\x8B\xC9\xFF\x50\x38'
B_TAIL = b'\x48\x8B\x8C\x24'
B_STOCK = re.compile(re.escape(B_HEAD + B_OLD + B_TAIL))
#   mov rcx,r9 / call routine / 2-byte nop   (the routine clears the slot)
B_DONE = re.compile(re.escape(B_HEAD) + rb'\x49\x8B\xC9\xE8(....)\x66\x90' + re.escape(B_TAIL), re.S)
# --- C: going full screen ---------------------------------------------------
#   lea r8,[rbp+20h] / mov [rbp+20h],rdi / [mov rax,[rcx] / call [rax+38h]]
#   / mov r9d,[r12+4]
C_HEAD = b'\x4C\x8D\x45\x20\x48\x89\x7D\x20'
C_OLD = b'\x48\x8B\x01\xFF\x50\x38'
C_TAIL = b'\x45\x8B\x4C\x24\x04'
C_STOCK = re.compile(re.escape(C_HEAD + C_OLD + C_TAIL))
C_DONE = re.compile(re.escape(C_HEAD) + rb'\xE8(....)\x90' + re.escape(C_TAIL), re.S)
# --- D: the device itself ---------------------------------------------------
#   lea r9,[&device] / mov edx,C000h / lea r8,[iid] / mov rcx,rbx / call
D_SITE = re.compile(rb'\x4C\x8D\x0D....\xBA\x00([\xC0\xB0])\x00\x00\x4C\x8D\x05....'
                    rb'\x48\x8B\xCB\xE8(....)', re.S)
# --- E: the crash log ---------------------------------------------------
# The choosing function calls CreateDXGIFactory2 once, the first time the
# game looks for a graphics chip:
#   lea rdx,[iid] / mov [r11-20h],rdi / xor ecx,ecx / mov [r11-28h],r14 /
#   xor r14d,r14d / mov [rbp+B0h],r14 / call CreateDXGIFactory2
E_SITE = re.compile(rb'\x48\x8D\x15....\x49\x89\x7B\xE0\x33\xC9\x4D\x89\x73\xD8\x45\x33\xF6'
                    rb'\x4C\x89\xB5\xB0\x00\x00\x00\xE8(....)', re.S)
# That call is pointed at a hook written over the body of a second function
# the game never calls (its own unused crash-file writer; first 18 bytes, the
# prologue, kept so its unwind data stays right; rbx/rsi not changed):
#   host:  mov [rsp+10h],rbx / mov [rsp+18h],rsi / push rdi / sub rsp,200h (stock)
#          mov [rsp+30h],rcx / mov [rsp+38h],rdx / mov [rsp+40h],r8
#          xor ecx,ecx / xor edx,edx / lea r8,["cmd"]
#          lea r9,["/c witn_crashlog.bat"]
#          mov [rsp+20h],rcx / mov [rsp+28h],rcx          ; folder, SW_HIDE
#          call [ShellExecuteA]
#          mov rcx,[rsp+30h] / mov rdx,[rsp+38h] / mov r8,[rsp+40h]
#          add rsp,200h / pop rdi / jmp CreateDXGIFactory2
#          "cmd" "/c witn_crashlog.bat" "Imyala"
HOOK = bytes.fromhex(
    '48895c24104889742418574881ec0002000048894c243048895424384c89442440'
    '31c931d24c8d05330000004c8d0d3000000048894c242048894c2428ff15000000'
    '00488b4c2430488b5424384c8b4424404881c4000200005fe900000000636d6400'
    '2f63207769746e5f63726173686c6f672e62617400496d79616c61')
HOOK_PROLOGUE = 18
HOOK_SHELL = 0x3F                  # the rel32 in call [ShellExecuteA]
HOOK_JMP = 0x5B                    # the rel32 in jmp CreateDXGIFactory2
HOST_SIZE = 0x170                  # the unused function, whole
HOST_STOCK = re.compile(re.escape(HOOK[:HOOK_PROLOGUE] + bytes.fromhex('488bd9488d8c2410020000e8')))
assert len(HOOK) == 126 and b'Imyala' in HOOK
LOG_FILES = ('witn_crashlog.py', 'witn_crashlog.bat')
# --- the 0.1 test build of this fix ----------------------------------------
OLD_01 = re.compile(rb'\x85\xC0\x78.\xE8....\x76.\x66\x0F\x1F\x44\x00\x00'
                    rb'\x48\x8B\xB5\xA0\x00\x00\x00', re.S)


class Problem(Exception):
    pass


def rel32(frm_end, to):
    d = to - frm_end
    if not -0x80000000 <= d < 0x80000000:
        raise Problem('internal error: jump out of range')
    return struct.pack('<i', d)


class Exe:
    def __init__(self, data):
        self.d = bytearray(data)
        d = self.d
        if d[:2] != b'MZ' or len(d) < 0x400:
            raise Problem('that is not a Windows program file')
        pe = struct.unpack_from('<I', d, 0x3C)[0]
        if d[pe:pe + 4] != b'PE\0\0':
            raise Problem('that is not a Windows program file')
        nsec = struct.unpack_from('<H', d, pe + 6)[0]
        self.stamp = struct.unpack_from('<I', d, pe + 8)[0]
        optsz = struct.unpack_from('<H', d, pe + 20)[0]
        opt = pe + 24
        if struct.unpack_from('<H', d, opt)[0] != 0x20B:
            raise Problem('that is not a 64-bit program file')
        self.base = struct.unpack_from('<Q', d, opt + 24)[0]
        self.dirs = [struct.unpack_from('<II', d, opt + 112 + 8 * i) for i in range(16)]
        self.secs = []
        for i in range(nsec):
            o = opt + optsz + 40 * i
            name = bytes(d[o:o + 8]).rstrip(b'\0')
            vsize, va, rsize, raw = struct.unpack_from('<IIII', d, o + 8)
            self.secs.append((name, va, vsize, raw, rsize))
        text = [s for s in self.secs if s[0] == b'.text']
        if not text:
            raise Problem('no .text section')
        _, self.tva, self.tvs, self.traw, _ = text[0]

    # ---- addresses ----------------------------------------------------------
    def off(self, rva):
        for _, va, vsize, raw, rsize in self.secs:
            if va <= rva < va + rsize:
                return raw + rva - va
        return None

    def rva(self, off):
        for _, va, vsize, raw, rsize in self.secs:
            if raw <= off < raw + rsize:
                return va + off - raw
        return None

    def text(self):
        return bytes(self.d[self.traw:self.traw + self.tvs])

    def cstr(self, rva):
        o = self.off(rva)
        return bytes(self.d[o:self.d.index(b'\0', o)])

    def one(self, rx, what, need=True):
        """the single match of rx in .text as (file offset, match)"""
        hits = list(rx.finditer(self.text()))
        if len(hits) > 1:
            raise Problem('%s was found more than once - this game build is not '
                          'one this fix knows' % what)
        if not hits:
            if need:
                raise Problem('%s was not found - this game build is not one this '
                              'fix knows' % what)
            return None, None
        return self.traw + hits[0].start(), hits[0]

    # ---- d3d12.dll!D3D12CreateDevice ---------------------------------------
    def imported(self, dll, fn, ordinal=None):
        """address of the import slot of dll!fn, or None"""
        rva, size = self.dirs[1]
        o = self.off(rva)
        while o is not None:
            ilt, _, _, name, iat = struct.unpack_from('<IIIII', self.d, o)
            if not name:
                break
            if self.cstr(name).lower() == dll:
                p = self.off(ilt or iat)
                i = 0
                while True:
                    ent = struct.unpack_from('<Q', self.d, p + 8 * i)[0]
                    if not ent:
                        break
                    if ent >> 63:
                        if ordinal is not None and ent & 0xFFFF == ordinal:
                            return iat + 8 * i
                    elif self.cstr((ent & 0x7FFFFFFF) + 2) == fn:
                        return iat + 8 * i
                    i += 1
            o += 20
        return None

    def create_device_iat(self):
        r = self.imported(b'd3d12.dll', b'D3D12CreateDevice', 101)
        if r is None:
            raise Problem('this witn.exe does not import D3D12CreateDevice')
        return r

    def stub_for(self, rva, slot):
        """is rva a 'jmp [slot]' - the game's jump stub for that import?"""
        o = self.off(rva)
        if slot is None or o is None or bytes(self.d[o:o + 2]) != b'\xFF\x25':
            return False
        return rva + 6 + struct.unpack_from('<i', self.d, o + 2)[0] == slot

    def is_create_device(self, rva):
        """is rva the game's jump stub for D3D12CreateDevice?"""
        o = self.off(rva)
        if o is None or bytes(self.d[o:o + 2]) != b'\xFF\x25':
            return False
        return rva + 6 + struct.unpack_from('<i', self.d, o + 2)[0] == self.create_device_iat()

    # ---- the unused twin ----------------------------------------------------
    def functions(self):
        rva, size = self.dirs[3]
        o = self.off(rva)
        return [struct.unpack_from('<II', self.d, o + 12 * i) for i in range(size // 12)]

    def referenced(self, target):
        """is anything in the file pointing at this address?"""
        t = self.text()
        for m in re.finditer(rb'[\xE8\xE9]', t):
            p = m.start()
            if p + 5 <= len(t) and self.tva + p + 5 + struct.unpack_from('<i', t, p + 1)[0] == target:
                return True
        for m in re.finditer(rb'\x8D[\x05\x0D\x15\x1D\x25\x2D\x35\x3D]', t):
            p = m.start()
            if p + 6 <= len(t) and self.tva + p + 6 + struct.unpack_from('<i', t, p + 2)[0] == target:
                return True
        if struct.pack('<Q', self.base + target) in self.d:
            return True
        pd, pdsize = self.dirs[3]
        po = self.off(pd)
        for m in re.finditer(re.escape(struct.pack('<I', target)), bytes(self.d)):
            if not (po <= m.start() < po + pdsize):
                return True
        return False


class State:
    """where every piece is, and whether it is the game's or the fix's"""

    def __init__(self, x):
        self.x = x
        t = x.text()
        if OLD_01.search(t):
            raise Problem('the 0.1 test build of this fix is applied to this witn.exe.  '
                          'Take it off first (its uninstall-gpufix.bat, or "Verify integrity '
                          'of game files" in Steam), then run this again')
        # A
        self.a_off, m = x.one(A_STOCK, 'the card-choosing code', need=False)
        if m:
            self.a = 'stock'
            end = x.rva(self.a_off)
            self.iid = end + 14 + struct.unpack('<i', m.group(1))[0]
            self.create = end + 27 + struct.unpack('<i', m.group(2))[0]
            self.skip = m.group(4)[0]
            if m.group(3)[0] != self.skip + 6:
                raise Problem('the card-choosing code is not laid out as expected - this '
                              'game build is not one this fix knows')
            self.order = None
            self.routine = None
        else:
            self.a_off, m = x.one(A_DONE, 'the card-choosing code')
            self.a = 'done'
            at = x.rva(self.a_off)
            self.order = m.group(1)[0]
            self.create = at + 12 + struct.unpack('<i', m.group(2))[0]
            self.iid = at + 19 + struct.unpack('<i', m.group(3))[0]
            self.routine = at + 24 + struct.unpack('<i', m.group(4))[0]
            self.skip = m.group(5)[0]
        if not x.is_create_device(self.create):
            raise Problem('the card-choosing code does not call D3D12CreateDevice where '
                          'expected - this game build is not one this fix knows')
        o = x.off(self.iid)
        if o is None or bytes(x.d[o:o + 16]) != IID_D3D12DEVICE:
            raise Problem('the card-choosing code does not ask for ID3D12Device - this '
                          'game build is not one this fix knows')
        # B, C
        self.b_off, m = x.one(B_STOCK, 'the resolution-list code', need=False)
        self.b = 'stock'
        self.b_to = None
        if not m:
            self.b_off, m = x.one(B_DONE, 'the resolution-list code')
            self.b = 'done'
            self.b_to = x.rva(self.b_off) + 13 + struct.unpack('<i', m.group(1))[0]
        self.c_off, m = x.one(C_STOCK, 'the full-screen code', need=False)
        self.c = 'stock'
        self.c_to = None
        if not m:
            self.c_off, m = x.one(C_DONE, 'the full-screen code')
            self.c = 'done'
            self.c_to = x.rva(self.c_off) + 13 + struct.unpack('<i', m.group(1))[0]
        # D
        hits = [h for h in D_SITE.finditer(t)
                if x.tva + h.end() + struct.unpack('<i', h.group(2))[0] == self.create]
        if len(hits) != 1:
            raise Problem('the device-creation code was not found - this game build is '
                          'not one this fix knows')
        self.d_off = x.traw + hits[0].start() + 9          # the level's high byte
        self.dv = 'stock' if hits[0].group(1) == b'\xC0' else 'done'
        # the routine / the twin
        self.twin, m = x.one(TWIN_STOCK, 'the unused routine', need=False)
        self.t = 'stock'
        if m:
            self.twin_rva = x.rva(self.twin)
        else:
            self.t, self.twin, self.twin_rva = None, None, None
            for kind, blob in [('done', ROUTINE)] + [('older', o) for o in OLDER]:
                p = t.find(blob)
                if p >= 0 and t.find(blob, p + 1) < 0:
                    self.t, self.twin, self.twin_rva = kind, x.traw + p, x.tva + p
                    break
        # anything redirected must be redirected to the routine that is there
        for to in (self.routine, self.b_to, self.c_to):
            if to is not None and (self.t not in ('done', 'older') or to != self.twin_rva):
                raise Problem('witn.exe is redirected to a routine that is not there - it was '
                              'changed by something else.  Use "Verify integrity of game '
                              'files" in Steam, then run this again')
        # E: the crash log
        self.log = None                 # 'on' | 'off' | None = this build has no place for it
        self.e_off = self.factory = self.host = self.host_rva = None
        self.shell = x.imported(b'shell32.dll', b'ShellExecuteA')
        fslot = x.imported(b'dxgi.dll', b'CreateDXGIFactory2')
        near = [h for h in E_SITE.finditer(t)
                if 0 < (self.a_off - x.traw) - h.end() < 0x100]
        if len(near) == 1 and self.shell is not None:
            h = near[0]
            self.e_off = x.traw + h.end() - 5
            to = x.tva + h.end() + struct.unpack('<i', h.group(1))[0]
            if x.stub_for(to, fslot):
                self.factory = to
                self.host, m = x.one(HOST_STOCK, 'the unused crash-file writer', need=False)
                if m:
                    self.host_rva = x.rva(self.host)
                    self.log = 'off'
            else:
                o = x.off(to)
                got = bytes(x.d[o:o + len(HOOK)]) if o is not None else b''
                same = (len(got) == len(HOOK) and
                        all(got[i] == HOOK[i] for i in range(len(HOOK))
                            if not (HOOK_SHELL <= i < HOOK_SHELL + 4 or HOOK_JMP <= i < HOOK_JMP + 4)))
                if not same:
                    raise Problem('the card-choosing code calls something this fix did not put '
                                  'there - witn.exe was changed by something else.  Use "Verify '
                                  'integrity of game files" in Steam, then run this again')
                self.host, self.host_rva = o, to
                self.factory = to + HOOK_JMP + 4 + struct.unpack_from('<i', got, HOOK_JMP)[0]
                if not x.stub_for(self.factory, fslot):
                    raise Problem('the crash log hook does not lead back to CreateDXGIFactory2 - '
                                  'use "Verify integrity of game files" in Steam, then run this again')
                self.log = 'on'
        sites = (self.a, self.b, self.c, self.dv)
        self.applied = self.t == 'done' and all(p == 'done' for p in sites)
        self.off_ = all(p == 'stock' for p in sites)      # the game runs its own code
        self.clean = (self.off_ and self.t == 'stock'      # ... and every byte is the game's
                      and self.log in ('off', None))

    def describe(self):
        if self.applied:
            s = 'applied'
            if self.order == 1:
                s += ' (older chip allowed first)'
        elif self.off_:
            s = 'not applied'
        elif self.t == 'older':
            s = 'an earlier test build is applied - installing replaces it'
        else:
            s = 'partly applied - run the install again'
        print('  launch fix    : %s' % s)
        print('  crash log     : %s' % {'on': 'attached to the game', 'off': 'not attached',
                                        None: 'not available for this game build'}[self.log])


def site_a_stock(st):
    at = st.x.rva(st.a_off)
    return (b'\x48\x8B\x8D\xA0\x00\x00\x00\x4C\x8D\x05' + rel32(at + 14, st.iid) +
            b'\x45\x33\xC9\xBA\x00\xC0\x00\x00\xE8' + rel32(at + 27, st.create) +
            b'\x85\xC0\x78' + bytes([st.skip + 6]))


def site_a_done(st, routine, order):
    at = st.x.rva(st.a_off)
    return (b'\xBA' + struct.pack('<I', order) +
            b'\x4C\x8D\x15' + rel32(at + 12, st.create) +
            b'\x4C\x8D\x1D' + rel32(at + 19, st.iid) +
            b'\xE8' + rel32(at + 24, routine) + b'\xEB\x05' + b'\xCC' * 5)


def apply(x, side, order):
    st = State(x)
    d = x.d
    if st.t == 'stock':
        begin = st.twin_rva
        rows = [f for f in x.functions() if f[0] == begin]
        if len(rows) != 1 or rows[0][1] - begin != len(ROUTINE) or x.referenced(begin):
            raise Problem('the unused routine is not what it is in the game builds this fix '
                          'knows - nothing was changed')
        side.update(twin_rva=begin,
                    twin_orig=bytes(d[st.twin + PROLOGUE:st.twin + len(ROUTINE)]).hex())
        d[st.twin + PROLOGUE:st.twin + len(ROUTINE)] = ROUTINE[PROLOGUE:]
    elif st.t == 'older':
        d[st.twin + PROLOGUE:st.twin + len(ROUTINE)] = ROUTINE[PROLOGUE:]
    elif st.t is None:
        raise Problem('the unused routine this fix writes into was not found - this game '
                      'build is not one this fix knows')
    routine = st.twin_rva
    new = site_a_done(st, routine, order)
    assert len(new) == A_LEN
    d[st.a_off:st.a_off + A_LEN] = new
    o = st.b_off + len(B_HEAD)
    d[o:o + len(B_OLD)] = b'\x49\x8B\xC9\xE8' + rel32(x.rva(o) + 8, routine) + b'\x66\x90'
    o = st.c_off + len(C_HEAD)
    d[o:o + len(C_OLD)] = b'\xE8' + rel32(x.rva(o) + 5, routine) + b'\x90'
    d[st.d_off] = 0xB0


def log_on(x, side):
    """point the game's CreateDXGIFactory2 call at the crash log hook"""
    st = State(x)
    d = x.d
    if st.log != 'off':
        return st.log == 'on'
    begin = st.host_rva
    rows = [f for f in x.functions() if f[0] == begin]
    if len(rows) != 1 or rows[0][1] - begin != HOST_SIZE or x.referenced(begin):
        return False
    side.update(host_rva=begin,
                host_orig=bytes(d[st.host + HOOK_PROLOGUE:st.host + HOST_SIZE]).hex())
    body = bytearray(HOOK)
    body[HOOK_SHELL:HOOK_SHELL + 4] = rel32(begin + HOOK_SHELL + 4, st.shell)
    body[HOOK_JMP:HOOK_JMP + 4] = rel32(begin + HOOK_JMP + 4, st.factory)
    body += b'\xCC' * (HOST_SIZE - len(body))
    d[st.host + HOOK_PROLOGUE:st.host + HOST_SIZE] = body[HOOK_PROLOGUE:]
    d[st.e_off + 1:st.e_off + 5] = rel32(x.rva(st.e_off) + 5, begin)
    return True


def log_off(x, side, bak):
    """give the game its own CreateDXGIFactory2 call back"""
    st = State(x)
    d = x.d
    if st.log != 'on':
        return
    d[st.e_off + 1:st.e_off + 5] = rel32(x.rva(st.e_off) + 5, st.factory)
    body = None
    if side.get('host_rva') == st.host_rva and side.get('host_orig'):
        body = bytes.fromhex(side['host_orig'])
    elif bak is not None:
        try:
            b = Exe(bak)
            o = b.off(st.host_rva)
            if b.stamp == x.stamp and HOST_STOCK.match(bytes(b.d[o:o + 64])):
                body = bytes(b.d[o + HOOK_PROLOGUE:o + HOST_SIZE])
        except (Problem, TypeError, struct.error):
            body = None
    if body is not None and len(body) == HOST_SIZE - HOOK_PROLOGUE:
        d[st.host + HOOK_PROLOGUE:st.host + HOST_SIZE] = body


def revert(x, side, bak):
    log_off(x, side, bak)
    st = State(x)
    d = x.d
    if st.a == 'done':
        d[st.a_off:st.a_off + A_LEN] = site_a_stock(st)
    if st.b == 'done':
        o = st.b_off + len(B_HEAD)
        d[o:o + len(B_OLD)] = B_OLD
    if st.c == 'done':
        o = st.c_off + len(C_HEAD)
        d[o:o + len(C_OLD)] = C_OLD
    d[st.d_off] = 0xC0
    if st.t in ('done', 'older'):
        body = None
        if side.get('twin_rva') == st.twin_rva and side.get('twin_orig'):
            body = bytes.fromhex(side['twin_orig'])
        elif bak is not None:                       # the backup has the game's own bytes
            try:
                b = Exe(bak)
                o = b.off(st.twin_rva)
                if b.stamp == x.stamp and TWIN_STOCK.match(bytes(b.d[o:o + 64])):
                    body = bytes(b.d[o + PROLOGUE:o + len(ROUTINE)])
            except (Problem, TypeError, struct.error):
                body = None
        if body is not None and len(body) == len(ROUTINE) - PROLOGUE:
            d[st.twin + PROLOGUE:st.twin + len(ROUTINE)] = body
        else:
            print('  note: the unused routine could not be put back byte for byte (no record')
            print('        of it here).  Nothing calls it any more, so the game is as it was.')


def main():
    ap = argparse.ArgumentParser(description=TITLE)
    ap.add_argument('--exe', default=None, help='witn.exe to work on (default: next to this file)')
    ap.add_argument('--check', action='store_true', help='report only')
    ap.add_argument('--revert', action='store_true', help='put the original bytes back')
    ap.add_argument('--no-crash-log', action='store_true',
                    help='do not make the game start the crash log')
    ap.add_argument('--older-chip', action='store_true',
                    help='pick by video memory alone: a feature-level-11 chip with more of it is used')
    a = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    exe = a.exe or os.path.join(here, 'witn.exe')
    name = os.path.basename(exe)
    print()
    print('  ' + TITLE)
    print()
    if not os.path.isfile(exe):
        print('  %s is not in this folder.  Put these files in the game folder,' % name)
        print('  the one that contains witn.exe (...\\steamapps\\common\\LORWIN).')
        return 1
    tmp = exe + '.gpufix.tmp'
    try:
        before = open(exe, 'rb').read()
        x = Exe(before)
        print('  game build    : %08X / %X' % (x.stamp, x.tvs))
        sidefile = exe + '.gpufix'
        bakfile = exe + '.gpufixbak'
        side = {}
        if os.path.isfile(sidefile):
            try:
                side = json.load(open(sidefile))
            except (ValueError, OSError):
                side = {}
        st = State(x)
        st.describe()
        if a.check:
            return 0
        bak = open(bakfile, 'rb').read() if os.path.isfile(bakfile) else None
        folder = os.path.dirname(os.path.abspath(exe))
        want_log = (not a.revert and not a.no_crash_log and
                    all(os.path.isfile(os.path.join(folder, f)) for f in LOG_FILES))
        if a.revert:
            revert(x, side, bak)
        else:
            apply(x, side, 1 if a.older_chip else 2)
            if want_log:
                want_log = log_on(x, side)
            else:
                log_off(x, side, bak)
        try:                                   # the 0.3.2 crash log waited in the background
            os.remove(os.path.join(folder, 'launch-fix-crash-log.on'))
        except OSError:
            pass
        if bytes(x.d) == before:
            print()
            print('  Nothing to do.')
            return 0
        if len(x.d) != len(before):
            raise Problem('internal error: the file changed size')
        after = State(Exe(bytes(x.d)))             # read the result back before writing
        if ((a.revert and not (after.off_ and after.log != 'on')) or
                (not a.revert and not (after.applied and (after.log == 'on') == want_log))):
            raise Problem('internal error: the result did not check out')
        if not a.revert and st.clean:
            shutil.copyfile(exe, bakfile)
            print('  backup        : %s' % os.path.basename(bakfile))
        with open(tmp, 'wb') as f:
            f.write(x.d)
        os.replace(tmp, exe)
        after.describe()
        if a.revert:
            if os.path.isfile(sidefile):
                os.remove(sidefile)
        else:
            side['version'] = VERSION
            with open(sidefile, 'w') as f:
                json.dump(side, f)
        print()
        print('  Done.  %d bytes differ from before.'
              % sum(1 for p, q in zip(before, x.d) if p != q))
        return 0
    except Problem as e:
        print()
        print('  Nothing was changed: %s.' % e)
        return 1
    except PermissionError:
        print()
        print('  Nothing was changed: Windows would not let this write to %s.' % name)
        print('  Close the game first.  If the game is under Program Files, run this')
        print('  from a window opened with "Run as administrator".')
        return 1
    finally:
        if os.path.isfile(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


if __name__ == '__main__':
    sys.exit(main())
