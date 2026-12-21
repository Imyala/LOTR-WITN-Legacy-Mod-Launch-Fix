# ============================================================
#  War in the North - Launch Fix (graphics card selection)
#  Author:  Imyala
#  Version: 0.3 (test build)
#  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
#  Licensed under MIT. Copyright (c) 2026 Imyala.
#  Keep this header intact in forks and redistributions.
# ============================================================
# The routine witn_gpufix.py writes into witn.exe, as source.
#   as --64 -o routine.o routine.s && objcopy -O binary -j .text routine.o routine.bin
# routine.bin is then byte for byte the ROUTINE in witn_gpufix.py.
#
#
# This is written over the body of a function the game never calls (an
# unused twin of its card-choosing function).  The twin's own first 22 bytes
# (its prologue) are kept, and the routine leaves through an epilogue of the
# same shape, so the unwind data the game already has for these addresses
# still describes the stack correctly.  rbx and rbp are never changed.
#
#   edx = 0   rcx = card, r8 = &output
#             -> the card's first monitor; when the card has none, the first
#                monitor of any card (all cards of the card's own factory).
#   edx = 2   from the choosing loop.  rbp = that function's frame,
#   edx = 1   r10 = D3D12CreateDevice, r11 = IID of ID3D12Device.
#             -> replaces the video-memory figure the loop compares with a
#                rank: a 12_0 card before an 11_0 card, then the most video
#                memory (the game's own rule), a monitor only breaks a tie.
#                edx = 1: video memory alone - an 11_0 card with more of it
#                beats a 12_0 card.
#                0 = the card can do neither 12_0 nor 11_0; the loop skips it.
        .intel_syntax noprefix
        .text
twin:   .byte 0x48,0x8B,0xC4, 0x48,0x89,0x58,0x18, 0x48,0x89,0x68,0x20
        .byte 0x56, 0x57, 0x41,0x56, 0x48,0x81,0xEC,0x70,0x01,0x00,0x00
body:   test    edx, edx
        jnz     rank
        mov     rsi, r8
        and     qword ptr [rsi], 0
        mov     rdi, rcx
        mov     rax, [rcx]
        call    [rax+0x38]              # card->EnumOutputs(0, out)
        cmp     qword ptr [rsi], 0
        jne     done
        and     qword ptr [rsp+0x30], 0
        mov     rcx, rdi
        mov     rax, [rcx]
        lea     rdx, [rip+iid_factory]
        lea     r8, [rsp+0x30]
        call    [rax+0x30]              # card->GetParent(IDXGIFactory, &f)
        mov     r14, [rsp+0x30]
        test    r14, r14
        jz      done
        xor     edi, edi
next:   and     qword ptr [rsp+0x38], 0
        mov     rcx, r14
        mov     rax, [rcx]
        mov     edx, edi
        lea     r8, [rsp+0x38]
        call    [rax+0x38]              # f->EnumAdapters(i, &a)
        mov     rcx, [rsp+0x38]
        test    rcx, rcx
        jz      last
        mov     rax, [rcx]
        xor     edx, edx
        mov     r8, rsi
        call    [rax+0x38]              # a->EnumOutputs(0, out)
        mov     rcx, [rsp+0x38]
        mov     rax, [rcx]
        call    [rax+0x10]              # a->Release()
        cmp     qword ptr [rsi], 0
        jne     last
        inc     edi
        cmp     edi, 16
        jb      next
last:   mov     rcx, r14
        mov     rax, [rcx]
        call    [rax+0x10]              # f->Release()
done:   add     rsp, 0x170
        pop     r14
        pop     rdi
        pop     rsi
        ret

rank:   mov     esi, edx
        mov     r14, r10
        mov     rdi, r11
        mov     rcx, [rbp+0xA0]         # the card being looked at
        mov     edx, 0xC000
        mov     r8, rdi
        xor     r9d, r9d
        call    r14                     # D3D12CreateDevice(card, 12_0, iid, 0)
        test    eax, eax
        jns     lvl12
        mov     rcx, [rbp+0xA0]
        mov     edx, 0xB000
        mov     r8, rdi
        xor     r9d, r9d
        call    r14                     # D3D12CreateDevice(card, 11_0, iid, 0)
        test    eax, eax
        js      none
        xor     esi, esi                # an 11_0 card never gets the bonus
lvl12:  shr     esi, 1                  # edx 2 -> 1: 12_0 cards go first
        mov     edi, esi
        xor     esi, esi
        and     qword ptr [rsp+0x30], 0
        mov     rcx, [rbp+0xA0]
        mov     rax, [rcx]
        xor     edx, edx
        lea     r8, [rsp+0x30]
        call    [rax+0x38]              # card->EnumOutputs(0, &o)
        mov     rcx, [rsp+0x30]
        test    rcx, rcx
        jz      key
        mov     rax, [rcx]
        call    [rax+0x10]              # o->Release()
        inc     esi                     # has a monitor: wins a tie
key:    shl     rdi, 63
        mov     rax, [rbp+0x40]         # DedicatedVideoMemory
        shr     rax, 3
        lea     rax, [rsi+rax*2+2]
        or      rax, rdi
        jmp     store
none:   xor     eax, eax
store:  mov     [rbp+0x40], rax
        jmp     done
iid_factory:                            # IDXGIFactory
        .byte 0xEC,0x66,0x71,0x7B, 0xC7,0x21, 0xAE,0x44, 0xB2,0x1A,0xC9,0xAE,0x32,0x1A,0xE3,0x69
tag:    .ascii "Launch Fix 0.3 Imyala"
        .byte 0
end_body:
        .fill 360 - (end_body - twin), 1, 0xCC
end_twin:
