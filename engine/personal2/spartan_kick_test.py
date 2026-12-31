"""Comprehensive Unicorn x64 emulation test suite for Spartan Kick (Bit 12).

Tests the compiled machine code inside mb_warband_wse2_x64_QoL_Tracker.exe
at a non-preferred ASLR base (0x180000000), faithfully modeling WSE2's real
grounded walking-velocity overwrite (0x52187), integrateMotion (0x529e6),
setAction speed store (0x2c6c4), and setAction priority checks (0x2c36d).
"""
from pathlib import Path
from unittest.mock import patch
import struct
import wave
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(__file__).with_name("mb_warband_wse2_x64_QoL_Tracker.exe")
pe = pefile.PE(str(EXE_PATH), fast_load=True)

# 1. Verify binary isolation: ONLY the 6 expected sites change in .text
import build as build_mod
with patch("features.spartan_kick.install", return_value=b""):
    ref_pe = pefile.PE(data=build_mod.build(), fast_load=True)
orig_text = ref_pe.sections[0].get_data()
new_text = bytearray(pe.sections[0].get_data())
HOOK_SITES = (
    (0x4a589, 5),
    (0x2c6c4, 9),
    (0x2afec, 5),
    (0x2b117, 5),
    (0x252e9b, 5),
    (0x529e6, 5),
)
for site, size in HOOK_SITES:
    off = site - pe.sections[0].VirtualAddress
    assert new_text[off:off + size] != orig_text[off:off + size], f"Hook missing at 0x{site:x}"
    new_text[off:off + size] = orig_text[off:off + size]
assert new_text == orig_text, "Unexpected bytes modified outside the 6 Spartan Kick hooks"
# Verify jump cooldown writes (0x4a1cf, 0x4a405) are untouched
for jsite in (0x4a1cf, 0x4a405):
    off = jsite - pe.sections[0].VirtualAddress
    assert pe.sections[0].get_data()[off:off + 8] == orig_text[off:off + 8]
print("PASS: binary isolation (only 6 audited hook sites modified; jump cooldown untouched)")

# 2. Validate generated WAV asset
wav_path = ROOT / "assets" / "spartan_kick" / "Sounds" / "qol_spartan_kick.wav"
assert wav_path.exists(), "Missing qol_spartan_kick.wav"
import spartan_kick_assets
assert wav_path.read_bytes() == spartan_kick_assets.synthesize_spartan_kick_wav()
with wave.open(str(wav_path), "rb") as wf:
    assert wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == 44100
    nframes = wf.getnframes()
    samples = struct.unpack(f"<{nframes}h", wf.readframes(nframes))
    assert 0.25 <= nframes / 44100.0 <= 0.65
    assert max(abs(s) for s in samples[:441]) > 20000, "Expected 0 ms impact onset"
    assert sum(1 for s in samples if abs(s) >= 32767) == 0, "Clipped samples detected"
print("PASS: procedural Spartan Kick WAV asset verified (44.1 kHz mono, 0 ms onset, 0 clipping)")

# 3. Unicorn emulation harness
BASE = 0x180000000  # non-preferred ASLR base
STOP_ADDR = BASE + 0x1000
STUB_RVAS = {
    0x02c2c0: "set_action",
    0x043640: "is_block_shield",
    0x04cb10: "stock_update_kicking",
    0x051c50: "stock_update_dynamics",
    0x057730: "play_sound",
    0x0583e0: "stock_kick",
    0x05bf50: "damage_shield",
    0x170090: "get_obstructing",
    0x170520: "get_relation",
    0x170c80: "deliver_blow",
    0x17a110: "burst_psys",
    0x2aa420: "stock_integrate_motion",
    0x38fc80: "stock_wm_clear",
}

MEM_BASE = 0x200000
MISSION = 0x200000
PAGES = 0x202000
GAME = 0x204000
TROOPS = 0x220000
SOUNDS = 0x240000
PSYS = 0x250000
STRINGS = 0x260000
CC_BASE = 0x270000  # synthetic rglCharacterController structs (0x100 bytes each)
STACK = 0x2f0000
PAGE0 = 0x300000

AGENT_STRIDE = 0x9640
TROOP_STRIDE = 0xa28


class Harness:
    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(BASE, 0x900000)
        self.uc.mem_write(BASE, pe.get_memory_mapped_image())
        self.uc.mem_map(MEM_BASE, 0x100000)
        self.uc.mem_map(PAGE0, 0x100000)
        self.reset_state()
        self.uc.hook_add(UC_HOOK_CODE, self._on_code)

    def w8(self, addr, val):
        self.uc.mem_write(addr, bytes([val & 0xff]))

    def w32(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<i", val))

    def w64(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<Q", val))

    def wf32(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<f", val))

    def r32(self, addr):
        return struct.unpack("<i", self.uc.mem_read(addr, 4))[0]

    def r64(self, addr):
        return struct.unpack("<Q", self.uc.mem_read(addr, 8))[0]

    def rf32(self, addr):
        return struct.unpack("<f", self.uc.mem_read(addr, 4))[0]

    def agent_ptr(self, idx):
        return PAGE0 + idx * AGENT_STRIDE

    def cc_ptr(self, idx):
        return CC_BASE + idx * 0x100

    def write_rgl_string(self, struct_addr, text_addr, text):
        b = text.encode("ascii") + b"\x00"
        self.uc.mem_write(text_addr, b)
        self.w64(struct_addr + 8, text_addr)
        self.w32(struct_addr + 20, len(text))

    def set_sounds(self, names):
        self.w32(BASE + 0x69b0c0, len(names))
        self.w64(BASE + 0x69b0c8, SOUNDS)
        str_cur = STRINGS
        for i, name in enumerate(names):
            entry = SOUNDS + i * 0x68
            self.uc.mem_write(entry, b"\x00" * 0x68)
            self.write_rgl_string(entry, str_cur, name)
            str_cur += 64

    def set_psys(self, names):
        self.w64(BASE + 0x69abf8, PSYS)
        self.w32(BASE + 0x69ac00, len(names))
        str_cur = STRINGS + 0x1000
        for i, name in enumerate(names):
            entry = PSYS + i * 0x138
            self.uc.mem_write(entry, b"\x00" * 0x138)
            self.write_rgl_string(entry, str_cur, name)
            str_cur += 64

    def reset_state(self):
        self.uc.mem_write(BASE + 0x85a000, b"\x00" * 0x1000)
        self.uc.mem_write(MEM_BASE, b"\x00" * 0x80000)
        self.uc.mem_write(PAGE0, b"\x00" * 0xa0000)

        self.w8(BASE + 0x859f02, 0x1f)
        self.w32(BASE + 0x6dca10 + 0x4f68, 0)
        self.w8(BASE + 0x76c1c0 + 0x59, 0)
        self.w64(BASE + 0x697e00, 1_000_000)

        self.w64(BASE + 0x697e40, GAME)
        self.w64(GAME + 0x13e70, TROOPS)
        self.w64(BASE + 0x697e48, MISSION)
        self.w32(MISSION + 0x0c, 16)
        self.w64(MISSION + 0x28, PAGES)
        self.w64(PAGES, PAGE0)
        self.w32(MISSION + 0xc0, 0)

        self.set_sounds(["snd_blunt_hit", "snd_man_hit_blunt_strong", "snd_qol_spartan_kick"])
        self.set_psys(["psys_game_rain", "psys_game_hoof_dust", "psys_fire_sparks_1"])

        self.relations = {}
        self.obstructed = False
        self.shield_blocking = set()
        self.wall_x = None
        self.blow_lethal = False
        self.events = []

    def add_agent(self, idx, x=0.0, y=0.0, z=0.0, fx=1.0, fy=0.0,
                  controller=0, horse=-1, status=1, atype=0, troop=None,
                  strength=30, armor=10, action=0, prog=0.0, kick_active=0):
        if troop is None:
            troop = idx
        ag = self.agent_ptr(idx)
        cc = self.cc_ptr(idx)
        self.uc.mem_write(ag, b"\x00" * AGENT_STRIDE)
        self.uc.mem_write(cc, b"\x00" * 0x100)
        self.w32(ag + 0x08, 1)
        self.w32(ag + 0x0c, idx)
        self.wf32(ag + 0x10, fx)
        self.wf32(ag + 0x14, fy)
        self.w32(ag + 0x28, atype)
        self.w32(ag + 0x30, status)
        self.wf32(ag + 0x3c, x)
        self.wf32(ag + 0x40, y)
        self.wf32(ag + 0x44, z)
        self.w32(ag + 0x110, horse)
        self.w32(ag + 0x2a0, controller)
        self.w32(ag + 0x2c8, troop)
        self.w64(ag + 0x838, cc)
        self.w32(ag + 0x840, action)
        self.wf32(ag + 0x864, prog)
        self.wf32(ag + 0x86c, 1.0)
        self.w32(ag + 0xaa0, armor)
        self.w32(ag + 0x9114, kick_active)
        self.w32(ag + 0x9358, 0)
        self.w32(TROOPS + troop * TROOP_STRIDE + 0x140, strength)
        return ag

    def _ret(self, uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret_addr = self.r64(rsp)
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret_addr)

    def _hook_target(self, site_rva):
        off = pe.get_offset_from_rva(site_rva)
        rel = struct.unpack_from("<i", pe.__data__, off + 1)[0]
        return site_rva + 5 + rel

    def _on_code(self, uc, pc, size, _):
        if pc == STOP_ADDR:
            uc.emu_stop()
            return
        rva = pc - BASE
        name = STUB_RVAS.get(rva)
        if not name:
            return
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        r8 = uc.reg_read(UC_X86_REG_R8)
        r9 = uc.reg_read(UC_X86_REG_R9)
        rsp = uc.reg_read(UC_X86_REG_RSP)

        if name == "stock_kick":
            self.events.append(("stock_kick", rcx))
            self.w32(rcx + 0x9114, 1)
            self.w64(rcx + 0x9360, 1_180_000)
        elif name == "stock_update_kicking":
            self.events.append(("stock_update_kicking", rcx))
        elif name == "stock_update_dynamics":
            # Faithfully model WSE2's 0x52187 walking-velocity overwrite on grounded agents,
            # then call our REAL 0x529e6 (integrateMotion) wrapper with 6 arguments!
            dt = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM1) & 0xffffffff))[0]
            self.wf32(rcx + 0x9244, 0.0)  # simulates 0x52187 wiping [ag+0x9244] on ground!
            self.wf32(rcx + 0x9248, 0.0)
            cc = self.r64(rcx + 0x838)
            self.wf32(cc + 0x10, 0.0)
            self.wf32(cc + 0x14, 0.0)
            self.wf32(cc + 0x18, -9.8)  # gravity sentinel (must survive untouched!)
            # Set up nested call to wrapper 5 (0x529e6) with callee-saved rbx = agent
            # and stack args 5 & 6 above return address to verify tail-jump preservation!
            ret_orig = self.r64(rsp)
            saved_rbx = uc.reg_read(UC_X86_REG_RBX)
            # We'll stash original return & rbx on stack, call wrapper5, then restore on return
            self._dyn_ctx = (rcx, cc, dt, ret_orig, saved_rbx, rsp)
            new_rsp = rsp - 0x40
            self.w64(new_rsp + 0x00, BASE + 0x1004)  # synthetic return hook -> handled below?
            # Actually simpler: let stock_integrate_motion read cc+0x10..0x18 & integrate directly,
            # and return straight to ret_orig via our tail-jump!
            self.w64(new_rsp + 0x28, 0xdeadbeef11111111)  # arg5
            self.w64(new_rsp + 0x30, 0xcafebabe22222222)  # arg6
            self.w64(new_rsp + 0x00, ret_orig)
            uc.reg_write(UC_X86_REG_RSP, new_rsp)
            uc.reg_write(UC_X86_REG_RBX, rcx)
            uc.reg_write(UC_X86_REG_RCX, cc)
            uc.reg_write(UC_X86_REG_RDX, 0x11223344)
            uc.reg_write(UC_X86_REG_R8, 0x55667788)
            uc.reg_write(UC_X86_REG_R9, 0x99aabbcc)
            uc.reg_write(UC_X86_REG_XMM2, struct.unpack("<I", struct.pack("<f", dt))[0])
            uc.reg_write(UC_X86_REG_RIP, BASE + self._hook_target(0x529e6))
            self.events.append(("stock_update_dynamics", rcx, dt))
            return
        elif name == "stock_integrate_motion":
            # Verify wrapper 5 preserved ALL 6 arguments (including stack args 5 & 6) AND gravity!
            ag, cc, dt, ret_orig, saved_rbx, orig_rsp = self._dyn_ctx
            assert rcx == cc and rdx == 0x11223344 and r8 == 0x55667788 and r9 == 0x99aabbcc
            assert self.r64(rsp + 0x28) == 0xdeadbeef11111111, "wrapper5 corrupted arg5!"
            assert self.r64(rsp + 0x30) == 0xcafebabe22222222, "wrapper5 corrupted arg6!"
            assert abs(self.rf32(cc + 0x18) - (-9.8)) < 1e-4, "gravity [cc+0x18] clobbered!"
            vx = self.rf32(cc + 0x10)
            vy = self.rf32(cc + 0x14)
            nx = self.rf32(ag + 0x3c) + vx * dt
            ny = self.rf32(ag + 0x40) + vy * dt
            if self.wall_x is not None and nx > self.wall_x:
                nx = self.wall_x
            self.wf32(ag + 0x3c, nx)
            self.wf32(ag + 0x40, ny)
            uc.reg_write(UC_X86_REG_RBX, saved_rbx)
            uc.reg_write(UC_X86_REG_RSP, orig_rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, ret_orig)
            return
        elif name == "get_relation":
            a = rdx & 0xffffffff
            b = r8 & 0xffffffff
            rel = self.relations.get((a, b), self.relations.get((b, a), 0))
            uc.reg_write(UC_X86_REG_RAX, rel & 0xffffffff)
        elif name == "get_obstructing":
            ent_ptr = self.r64(rsp + 0x28)
            if self.obstructed:
                self.w64(r9, 0x1234)
                self.w64(ent_ptr, 0x5678)
            else:
                self.w64(r9, 0)
                self.w64(ent_ptr, 0)
            uc.reg_write(UC_X86_REG_XMM0, 0)
        elif name == "is_block_shield":
            ano = self.r32(rcx + 0x0c)
            uc.reg_write(UC_X86_REG_RAX, 1 if ano in self.shield_blocking else 0)
        elif name == "damage_shield":
            ano = self.r32(rcx + 0x0c)
            dmg = rdx & 0xffffffff
            self.events.append(("damage_shield", ano, dmg))
            self.w8(rcx + 0xa88, 1)
        elif name == "deliver_blow":
            attacker = rdx & 0xffffffff
            victim = r8 & 0xffffffff
            btype = self.r32(r9 + 0x00)
            bflags = self.r32(r9 + 0x04)
            raw_dmg = self.rf32(r9 + 0x44)
            dtype = self.r32(r9 + 0x50)
            self.events.append(("deliver_blow", attacker, victim, btype, bflags, raw_dmg, dtype))
            vag = self.agent_ptr(victim)
            if self.blow_lethal:
                self.w32(vag + 0x30, 2)
                self.w8(vag + 0x9168, 0)
            else:
                self.w8(vag + 0x9168, 1)
            uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", raw_dmg))[0])
        elif name == "set_action":
            ano = self.r32(rcx + 0x0c)
            chan = rdx & 0xffffffff
            act = r8 & 0xffffffff
            # Enforce WSE2's real priority check! If current priority > 80, reject unless cleared!
            cur_prio = self.r32(rcx + (0x85c if chan == 0 else 0x894)) & 0xfff
            if cur_prio > 80:
                uc.reg_write(UC_X86_REG_RAX, 0)
                self._ret(uc)
                return
            self.events.append(("set_action", ano, chan, act))
            if chan == 0:
                self.w32(rcx + 0x840, act)
            elif chan == 1:
                self.w32(rcx + 0x878, act)
            uc.reg_write(UC_X86_REG_RAX, 1)
        elif name == "play_sound":
            ano = self.r32(rcx + 0x0c)
            net = rdx & 0xff
            snd = r8 & 0xffffffff
            voice = r9 & 0xff
            self.events.append(("play_sound", ano, net, snd, voice))
        elif name == "burst_psys":
            psys = rdx & 0xffffffff
            cnt = r9 & 0xffffffff
            self.events.append(("burst_psys", psys, cnt))
            uc.reg_write(UC_X86_REG_RAX, 0)
        elif name == "stock_wm_clear":
            self.events.append(("stock_wm_clear", rcx))
        self._ret(uc)

    def invoke_hook(self, site_rva, rcx=0, rdx=0, r8=0, r9=0, xmm1_f=0.0,
                    rbx=0, rdi=0, r14=0, r15=0):
        target_rva = self._hook_target(site_rva)
        self.uc.reg_write(UC_X86_REG_RSP, STACK - 8)
        self.w64(STACK - 8, STOP_ADDR)
        self.uc.reg_write(UC_X86_REG_RCX, rcx)
        self.uc.reg_write(UC_X86_REG_RDX, rdx)
        self.uc.reg_write(UC_X86_REG_R8, r8)
        self.uc.reg_write(UC_X86_REG_R9, r9)
        self.uc.reg_write(UC_X86_REG_RBX, rbx)
        self.uc.reg_write(UC_X86_REG_RDI, rdi)
        self.uc.reg_write(UC_X86_REG_R14, r14)
        self.uc.reg_write(UC_X86_REG_R15, r15)
        self.uc.reg_write(UC_X86_REG_XMM1, struct.unpack("<I", struct.pack("<f", xmm1_f))[0])
        self.uc.emu_start(BASE + target_rva, 0, count=200000)
        assert self.uc.reg_read(UC_X86_REG_RIP) == STOP_ADDR
        assert self.uc.reg_read(UC_X86_REG_RSP) == STACK

    def invoke_speed_store(self, ag, act, chan=0, speed=1.0):
        self.invoke_hook(0x2c6c4, rdi=ag, rbx=chan * 0x38, r14=act, r15=chan, xmm1_f=speed)
        return self.rf32(ag + chan * 0x38 + 0x86c)


h = Harness()

# --- Test A: Feature toggle, SP/MP guard, AI guard, mounted guard ---
p = h.add_agent(0, controller=2, strength=30)
ai = h.add_agent(1, x=1.0, controller=0)
h.w8(BASE + 0x859f02, 0x0f)  # Bit 12 OFF
assert abs(h.invoke_speed_store(p, 24, 0, 1.0) - 1.0) < 1e-5
h.invoke_hook(0x4a589, rcx=p)
assert h.r64(p + 0x9360) == 1_180_000
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert ("stock_update_kicking", p) in h.events

for addr, val, sz in [(BASE + 0x6dca10 + 0x4f68, 1, 4), (BASE + 0x76c1c0 + 0x59, 1, 1)]:
    h.reset_state()
    p = h.add_agent(0, controller=2, strength=30)
    (h.w32 if sz == 4 else h.w8)(addr, val)
    assert abs(h.invoke_speed_store(p, 24, 0, 1.0) - 1.0) < 1e-5
    h.invoke_hook(0x4a589, rcx=p)
    assert h.r64(p + 0x9360) == 1_180_000

h.reset_state()
p = h.add_agent(0, controller=2, horse=5, strength=30)
ai = h.add_agent(1, controller=0, strength=30)
assert abs(h.invoke_speed_store(p, 24, 0, 1.0) - 1.0) < 1e-5
assert abs(h.invoke_speed_store(ai, 24, 0, 1.0) - 1.0) < 1e-5
h.invoke_hook(0x4a589, rcx=ai)
assert h.r64(ai + 0x9360) == 1_180_000
print("PASS: Bit 12 toggle, SP/MP guard, AI guard, and mounted guard")

# --- Test B: 2.5x speed via 0x2c6c4 strictly on player kick actions 20..25 ch0 + 0.5s cooldown ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
for act in range(20, 26):
    assert abs(h.invoke_speed_store(p, act, 0, 1.0) - 2.5) < 1e-5
for act in (0, 19, 26, 184, 394, 440):
    assert abs(h.invoke_speed_store(p, act, 0, 1.0) - 1.0) < 1e-5
assert abs(h.invoke_speed_store(p, 24, 1, 1.0) - 1.0) < 1e-5
h.invoke_hook(0x4a589, rcx=p)
assert h.r64(p + 0x9360) == 1_050_000
print("PASS: 2.5x speed via 0x2c6c4 on player kick actions 20..25 (ch0 only) & 0.5s cooldown")

# --- Test C: 1.8m forward geometry, nearest selection, wall & ally blocking, silent miss ---
def kick_scenario(setup_fn):
    h.reset_state()
    p = h.add_agent(0, x=0.0, y=0.0, z=0.0, fx=1.0, fy=0.0, controller=2, strength=30)
    setup_fn(h, p)
    h.invoke_hook(0x4a589, rcx=p)
    h.events.clear()
    h.invoke_hook(0x2afec, rcx=p)
    return [e for e in h.events if e[0] in ("deliver_blow", "damage_shield", "play_sound", "burst_psys")]

ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.2), h.relations.update({(0, 1): -1})))
assert any(e[0] == "deliver_blow" and e[2] == 1 for e in ev)
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.79), h.relations.update({(0, 1): -1})))
assert any(e[0] == "deliver_blow" and e[2] == 1 for e in ev)
assert kick_scenario(lambda h, p: (h.add_agent(1, x=1.85), h.relations.update({(0, 1): -1}))) == []
assert kick_scenario(lambda h, p: (h.add_agent(1, x=-1.0), h.relations.update({(0, 1): -1}))) == []
assert kick_scenario(lambda h, p: (h.add_agent(1, x=1.0, y=0.6), h.relations.update({(0, 1): -1}))) == []
assert kick_scenario(lambda h, p: (h.add_agent(1, x=1.0, z=1.0), h.relations.update({(0, 1): -1}))) == []
ev = kick_scenario(lambda h, p: (
    h.add_agent(1, x=1.6), h.add_agent(2, x=1.0),
    h.relations.update({(0, 1): -1, (0, 2): -1}),
))
blows = [e for e in ev if e[0] == "deliver_blow"]
assert len(blows) == 1 and blows[0][2] == 2
def wall_case(h, p):
    h.add_agent(1, x=1.1)
    h.relations[(0, 1)] = -1
    h.obstructed = True
assert kick_scenario(wall_case) == []
assert kick_scenario(lambda h, p: (
    h.add_agent(1, x=0.8), h.add_agent(2, x=1.4),
    h.relations.update({(0, 1): 1, (0, 2): -1}),
)) == []
print("PASS: 1.8m forward geometry, nearest target, wall/ally blocking, silent miss")

# --- Test D: 15 FPS low-FPS impact window catch & single consumption ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
h.add_agent(1, x=1.3)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.w32(p + 0x840, 24)
h.wf32(p + 0x864, 0.42)
h.events.clear()
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)
assert not any(e[0] == "deliver_blow" for e in h.events)
h.wf32(p + 0x864, 0.74)
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)
blows = [e for e in h.events if e[0] == "deliver_blow"]
assert len(blows) == 1 and blows[0][2] == 1
h.wf32(p + 0x864, 0.92)
h.events.clear()
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)
assert not any(e[0] == "deliver_blow" for e in h.events)
print("PASS: 15 FPS low-FPS impact window catch & single consumption")

# --- Test E: Piecewise-linear Strength scaling (knots, midpoints, clamping) ---
for s, exp_dmg, exp_dist, exp_react in [
    (5, 20.0, 0.5, 1), (10, 20.0, 0.5, 1), (15, 30.0, 1.0, 1),
    (20, 40.0, 1.5, 2), (25, 50.0, 2.25, 2), (30, 60.0, 3.0, 3),
    (46, 60.0 + 40.0 * (16.0 / 33.0), 3.0 + 2.0 * (16.0 / 33.0), 3),
    (63, 100.0, 5.0, 3), (99, 100.0, 5.0, 3),
]:
    h.reset_state()
    p = h.add_agent(0, controller=2, strength=s)
    h.add_agent(1, x=1.2)
    h.relations[(0, 1)] = -1
    h.invoke_hook(0x4a589, rcx=p)
    h.events.clear()
    h.invoke_hook(0x2afec, rcx=p)
    blows = [e for e in h.events if e[0] == "deliver_blow"]
    assert len(blows) == 1
    _, atk, vic, btype, bflags, dmg, dtype = blows[0]
    assert atk == 0 and vic == 1 and btype == 3 and bflags == 0x83 and dtype == 2
    assert abs(dmg - exp_dmg) < 0.02
    slot_addr = BASE + 0x85ac00 + 40
    assert h.r32(slot_addr + 0) == 1
    assert h.r32(slot_addr + 12) == exp_react
    assert abs(h.rf32(slot_addr + 24) - exp_dist) < 0.02
print("PASS: piecewise-linear Strength scaling across STR 5..99")

# --- Test F: Active directional shield break + single body blow + audio/particles ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2, fx=-1.0, fy=0.0, armor=10)
h.relations[(0, 1)] = -1
h.shield_blocking.add(1)
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert ("damage_shield", 1, 99999) in h.events
assert len([e for e in h.events if e[0] == "deliver_blow"]) == 1
assert ("play_sound", 1, 0, 2, 0) in h.events
assert ("burst_psys", 1, 14) in h.events
assert ("burst_psys", 2, 18) in h.events

h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2, fx=1.0, fy=0.0, armor=10)
h.relations[(0, 1)] = -1
h.shield_blocking.add(1)
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert not any(e[0] == "damage_shield" for e in h.events)
assert len([e for e in h.events if e[0] == "deliver_blow"]) == 1
assert not any(e[0] == "burst_psys" and e[1] == 2 for e in h.events)

h.reset_state()
h.set_sounds(["snd_blunt_hit", "snd_man_hit_blunt_strong"])
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2, armor=45)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert ("play_sound", 1, 0, 1, 0) in h.events
assert ("burst_psys", 2, 10) in h.events
print("PASS: directional shield break, single body blow, audio fallback, dust & sparks")

# --- Test G: Post-updateBlow knockdown with HIGH existing action priority (0x400!) vs lethal death ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2)
h.w32(v + 0x85c, 0x400)  # high priority action (e.g. strike3 / swing) -> would reject without priority clear!
h.w32(v + 0x894, 0x400)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.invoke_hook(0x2afec, rcx=p)
h.w8(v + 0x9168, 0)
h.events.clear()
h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
assert ("set_action", 1, 0, 440) in h.events, "High-priority action blocked knockdown 440!"
assert ("set_action", 1, 1, 441) in h.events, "High-priority action blocked knockdown 441!"

h.reset_state()
h.blow_lethal = True
p = h.add_agent(0, controller=2, strength=63)
v = h.add_agent(1, x=1.2)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
assert not any(e[0] == "set_action" for e in h.events)
print("PASS: guaranteed knockdown (440/441) beats high priority & preserves native death on lethal blow")

# --- Test H: Smooth open-ground knockback at STR 10/20/30/63 SURVIVING 0x52187 ground wipe & wall stop ---
for s_val, exp_d in ((10, 0.5), (20, 1.5), (30, 3.0), (63, 5.0)):
    h.reset_state()
    p = h.add_agent(0, controller=2, strength=s_val)
    v = h.add_agent(1, x=1.2)
    h.relations[(0, 1)] = -1
    h.invoke_hook(0x4a589, rcx=p)
    h.invoke_hook(0x2afec, rcx=p)
    h.w8(v + 0x9168, 0)
    for _ in range(45):
        h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
    traveled = h.rf32(v + 0x3c) - 1.2
    assert abs(traveled - exp_d) <= 0.15, f"STR {s_val}: expected ~{exp_d}m, got {traveled:.3f}m"
    assert h.r32(BASE + 0x85ac00 + 40) == 0, f"STR {s_val}: knockback slot should deactivate"

h.reset_state()
h.wall_x = 2.4
p = h.add_agent(0, controller=2, strength=63)
v = h.add_agent(1, x=1.2)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.invoke_hook(0x2afec, rcx=p)
h.w8(v + 0x9168, 0)
for _ in range(25):
    h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
assert abs(h.rf32(v + 0x3c) - 2.4) < 1e-4
assert h.r32(BASE + 0x85ac00 + 40) == 0
print(f"PASS: collision-aware knockback via 0x529e6 survives 0x52187 ground wipe ({traveled:.2f}m at STR 63) & wall stop")

# --- Test I: Secondary crowd control (max 3 hostiles, physical shove via 0x529e6, 0 dmg/ally/recursion) ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=63)
v = h.add_agent(1, x=1.2)
h.relations[(0, 1)] = -1
sec_agents = {}
for idx, (ax, ay, rel) in enumerate([
    (2.0, 0.2, -1), (2.4, -0.2, 1), (2.8, 0.1, -1),
    (3.3, -0.1, -1), (3.9, 0.15, -1), (4.5, 0.0, -1),
], start=2):
    sec_agents[idx] = h.add_agent(idx, x=ax, y=ay)
    h.w32(sec_agents[idx] + 0x85c, 0x200)  # verify high-priority secondary still staggers!
    h.relations[(0, idx)] = rel
h.invoke_hook(0x4a589, rcx=p)
h.invoke_hook(0x2afec, rcx=p)
h.w8(v + 0x9168, 0)
h.events.clear()
for _ in range(40):
    h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
    # Also tick bumped secondary hostiles through updateDynamics to prove physical shove moves them!
    for sid in (2, 3, 4, 5):
        h.invoke_hook(0x2b117, rcx=sec_agents[sid], xmm1_f=0.016)
sec_staggers = [e for e in h.events if e[0] == "set_action" and e[1] != 1]
assert len(sec_staggers) == 3, f"Expected max 3 secondary hostiles, got {sec_staggers}"
assert all(e[3] == 394 and e[2] == 0 for e in sec_staggers)
assert all(e[1] != 3 for e in sec_staggers), "Ally (slot 3) must NEVER be staggered"
assert len({e[1] for e in sec_staggers}) == 3
assert not any(e[0] in ("deliver_blow", "damage_shield") for e in h.events)
# Verify bumped secondary hostile (slot 2) actually moved forward from 2.0m while ally (slot 3) stayed at 2.4m!
assert h.rf32(sec_agents[2] + 0x3c) > 2.15, "Secondary hostile did not get physically shoved!"
assert abs(h.rf32(sec_agents[3] + 0x3c) - 2.4) < 1e-4, "Ally must not be shoved!"
for k in range(1, 4):
    assert h.r32(BASE + 0x85ac00 + 40 + k * 64) == 0
print("PASS: secondary crowd control (3 unique hostiles staggered + physically shoved via 0x529e6, 0 ally/dmg/recursion)")

# --- Test J: Mission-open reset (0x252e9b) clears all transient state including shove slots ---
h.w32(BASE + 0x85ac00, 77)
h.w32(BASE + 0x85ac00 + 40, 1)
h.w32(BASE + 0x85ac00 + 40 + 4 * 64, 1)
h.events.clear()
h.invoke_hook(0x252e9b, rcx=0x201000)
assert ("stock_wm_clear", 0x201000) in h.events
assert all(b == 0 for b in h.uc.mem_read(BASE + 0x85ac00, 488))
print("PASS: mission-open reset clears all Spartan Kick state cleanly")
print("ALL AUDITED SPARTAN KICK TESTS PASSED")
