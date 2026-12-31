"""Comprehensive Unicorn x64 emulation test suite for Spartan Kick (Bit 12).

Tests the compiled machine code inside mb_warband_wse2_x64_QoL_Tracker.exe
at a non-preferred ASLR base (0x180000000), stubbing only native engine callees.
"""
from pathlib import Path
from unittest.mock import patch
import math
import struct
import wave
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(__file__).with_name("mb_warband_wse2_x64_QoL_Tracker.exe")
pe = pefile.PE(str(EXE_PATH), fast_load=True)

# 1. Verify binary isolation: ONLY the 5 expected 5-byte call sites change in .text
import build as build_mod
with patch("features.spartan_kick.install", return_value=b""):
    ref_pe = pefile.PE(data=build_mod.build(), fast_load=True)
orig_text = ref_pe.sections[0].get_data()
new_text = bytearray(pe.sections[0].get_data())
HOOK_SITES = (0x4a589, 0x2c665, 0x2afec, 0x2b117, 0x252e9b)
for site in HOOK_SITES:
    off = site - pe.sections[0].VirtualAddress
    assert new_text[off:off + 5] != orig_text[off:off + 5], f"Hook missing at 0x{site:x}"
    new_text[off:off + 5] = orig_text[off:off + 5]
assert new_text == orig_text, "Unexpected bytes modified outside the 5 Spartan Kick hooks"
# Verify jump cooldown writes (0x4a1cf, 0x4a405) are untouched
for jsite in (0x4a1cf, 0x4a405):
    off = jsite - pe.sections[0].VirtualAddress
    assert pe.sections[0].get_data()[off:off + 8] == orig_text[off:off + 8]
print("PASS: binary isolation (only 5 hook call sites modified; jump cooldown untouched)")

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
    0x05df70: "stock_get_action_speed",
    0x170090: "get_obstructing",
    0x170520: "get_relation",
    0x170c80: "deliver_blow",
    0x17a110: "burst_psys",
    0x38fc80: "stock_wm_clear",
}

# Memory layout for synthetic mission/agents/game/sound/psys
MEM_BASE = 0x200000
MISSION = 0x200000
PAGES = 0x202000
GAME = 0x204000
TROOPS = 0x220000
SOUNDS = 0x240000
PSYS = 0x250000
STRINGS = 0x260000
STACK = 0x2f0000
PAGE0 = 0x300000  # 16 agents * 0x9640 = 0x96400 (~600 KB)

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

    def wu32(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<I", val))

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
        # Clear dynamic memory & .qstate
        self.uc.mem_write(BASE + 0x85a000, b"\x00" * 0x1000)
        self.uc.mem_write(MEM_BASE, b"\x00" * 0x60000)
        self.uc.mem_write(PAGE0, b"\x00" * 0xa0000)

        # Enable Bit 12 (0x10 at 0x859f02), Single-player mode
        self.w8(BASE + 0x859f02, 0x1f)
        self.w32(BASE + 0x6dca10 + 0x4f68, 0)
        self.w8(BASE + 0x76c1c0 + 0x59, 0)
        self.w64(BASE + 0x697e00, 1_000_000)  # g_timersTotal[0] = 10.0 s

        # Mission, game, troops
        self.w64(BASE + 0x697e40, GAME)
        self.w64(GAME + 0x13e70, TROOPS)
        self.w64(BASE + 0x697e48, MISSION)
        self.w32(MISSION + 0x0c, 16)
        self.w64(MISSION + 0x28, PAGES)
        self.w64(PAGES, PAGE0)
        self.w32(MISSION + 0xc0, 0)  # playerAgentNo = 0

        self.set_sounds(["snd_blunt_hit", "snd_man_hit_blunt_strong", "snd_qol_spartan_kick"])
        self.set_psys(["psys_game_rain", "psys_game_hoof_dust", "psys_fire_sparks_1"])

        self.relations = {}        # (a, b) -> -1 hostile, 1 ally, 0 neutral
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
        self.uc.mem_write(ag, b"\x00" * AGENT_STRIDE)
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
        self.w32(ag + 0x840, action)
        self.wf32(ag + 0x864, prog)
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
            self.w64(rcx + 0x9360, 1_180_000)  # stock 1.8 s cooldown
        elif name == "stock_get_action_speed":
            self.events.append(("stock_speed", rcx, rdx & 0xffffffff, r8 & 0xffffffff))
            uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", 1.0))[0])
        elif name == "stock_update_kicking":
            self.events.append(("stock_update_kicking", rcx))
        elif name == "stock_update_dynamics":
            dt = struct.unpack("<f", struct.pack("<I", uc.reg_read(UC_X86_REG_XMM1) & 0xffffffff))[0]
            vx = self.rf32(rcx + 0x9244)
            vy = self.rf32(rcx + 0x9248)
            # Simulate native ground damping (~0.88) + integrateMotion
            vx *= 0.88
            vy *= 0.88
            self.wf32(rcx + 0x9244, vx)
            self.wf32(rcx + 0x9248, vy)
            nx = self.rf32(rcx + 0x3c) + vx * dt
            ny = self.rf32(rcx + 0x40) + vy * dt
            if self.wall_x is not None and nx > self.wall_x:
                nx = self.wall_x
            self.wf32(rcx + 0x3c, nx)
            self.wf32(rcx + 0x40, ny)
            self.events.append(("stock_update_dynamics", rcx, dt))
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
                self.w32(vag + 0x30, 2)  # dead/unconscious
                self.w8(vag + 0x9168, 0)
            else:
                self.w8(vag + 0x9168, 1)  # m_hasBlow queued for updateBlow
            uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<I", struct.pack("<f", raw_dmg))[0])
        elif name == "set_action":
            ano = self.r32(rcx + 0x0c)
            chan = rdx & 0xffffffff
            act = r8 & 0xffffffff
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

    def invoke_hook(self, site_rva, rcx=0, rdx=0, r8=0, r9=0, xmm1_f=0.0, r14=0, r15=0):
        # Call the wrapper targeted by the 5-byte `call rel32` at site_rva
        off = pe.get_offset_from_rva(site_rva)
        rel = struct.unpack_from("<i", pe.__data__, off + 1)[0]
        target_rva = site_rva + 5 + rel
        self.uc.reg_write(UC_X86_REG_RSP, STACK - 8)
        self.w64(STACK - 8, STOP_ADDR)
        self.uc.reg_write(UC_X86_REG_RCX, rcx)
        self.uc.reg_write(UC_X86_REG_RDX, rdx)
        self.uc.reg_write(UC_X86_REG_R8, r8)
        self.uc.reg_write(UC_X86_REG_R9, r9)
        self.uc.reg_write(UC_X86_REG_R14, r14)
        self.uc.reg_write(UC_X86_REG_R15, r15)
        self.uc.reg_write(UC_X86_REG_XMM1, struct.unpack("<I", struct.pack("<f", xmm1_f))[0])
        self.uc.emu_start(BASE + target_rva, 0, count=200000)
        assert self.uc.reg_read(UC_X86_REG_RIP) == STOP_ADDR
        assert self.uc.reg_read(UC_X86_REG_RSP) == STACK
        return struct.unpack("<f", struct.pack("<I", self.uc.reg_read(UC_X86_REG_XMM0) & 0xffffffff))[0]


h = Harness()

# --- Test A: Feature toggle, SP/MP guard, AI guard, mounted guard ---
p = h.add_agent(0, controller=2, strength=30)
ai = h.add_agent(1, x=1.0, controller=0)
# Disabled (Bit 12 off)
h.w8(BASE + 0x859f02, 0x0f)
assert abs(h.invoke_hook(0x2c665, rcx=p, r14=24, r15=0) - 1.0) < 1e-5
h.invoke_hook(0x4a589, rcx=p)
assert h.r64(p + 0x9360) == 1_180_000  # stock 1.8 s untouched
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert ("stock_update_kicking", p) in h.events

# Enabled + Multiplayer blocked (both g_basicGame mode and networkActive)
for addr, val, sz in [(BASE + 0x6dca10 + 0x4f68, 1, 4), (BASE + 0x76c1c0 + 0x59, 1, 1)]:
    h.reset_state()
    p = h.add_agent(0, controller=2, strength=30)
    if sz == 4:
        h.w32(addr, val)
    else:
        h.w8(addr, val)
    assert abs(h.invoke_hook(0x2c665, rcx=p, r14=24, r15=0) - 1.0) < 1e-5
    h.invoke_hook(0x4a589, rcx=p)
    assert h.r64(p + 0x9360) == 1_180_000

# Enabled + AI untouched + Mounted player untouched
h.reset_state()
p = h.add_agent(0, controller=2, horse=5, strength=30)
ai = h.add_agent(1, controller=0, strength=30)
assert abs(h.invoke_hook(0x2c665, rcx=p, r14=24, r15=0) - 1.0) < 1e-5
assert abs(h.invoke_hook(0x2c665, rcx=ai, r14=24, r15=0) - 1.0) < 1e-5
h.invoke_hook(0x4a589, rcx=ai)
assert h.r64(ai + 0x9360) == 1_180_000
print("PASS: Bit 12 toggle, SP/MP guard, AI guard, and mounted guard")

# --- Test B: 2.5x speed strictly on player kick actions 20..25 channel 0 + 0.5s cooldown ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
for act in range(20, 26):
    assert abs(h.invoke_hook(0x2c665, rcx=p, r14=act, r15=0) - 2.5) < 1e-5
for act in (0, 19, 26, 184, 394, 440):
    assert abs(h.invoke_hook(0x2c665, rcx=p, r14=act, r15=0) - 1.0) < 1e-5
assert abs(h.invoke_hook(0x2c665, rcx=p, r14=24, r15=1) - 1.0) < 1e-5  # channel 1 untouched
h.invoke_hook(0x4a589, rcx=p)
assert h.r64(p + 0x9360) == 1_050_000  # 1_000_000 + 50_000 (0.5 s)
print("PASS: 2.5x speed on player kick actions 20..25 (ch0 only) & 0.5s cooldown")

# --- Test C: 1.8m forward geometry, nearest selection, wall & ally blocking, zero-feedback miss ---
def kick_scenario(setup_fn):
    h.reset_state()
    p = h.add_agent(0, x=0.0, y=0.0, z=0.0, fx=1.0, fy=0.0, controller=2, strength=30)
    setup_fn(h, p)
    h.invoke_hook(0x4a589, rcx=p)
    h.events.clear()
    h.invoke_hook(0x2afec, rcx=p)
    return [e for e in h.events if e[0] in ("deliver_blow", "damage_shield", "play_sound", "burst_psys")]

# Front 1.2m -> hit
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.2), h.relations.update({(0, 1): -1})))
assert any(e[0] == "deliver_blow" and e[2] == 1 for e in ev)
# Edge 1.79m -> hit
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.79), h.relations.update({(0, 1): -1})))
assert any(e[0] == "deliver_blow" and e[2] == 1 for e in ev)
# Out of range 1.85m -> pure miss (zero sound, zero particles, zero blow)
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.85), h.relations.update({(0, 1): -1})))
assert ev == [], f"Expected zero feedback on miss, got {ev}"
# Behind (-1.0m) -> miss
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=-1.0), h.relations.update({(0, 1): -1})))
assert ev == []
# Lateral outside cone (1.0, 0.6) -> miss
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.0, y=0.6), h.relations.update({(0, 1): -1})))
assert ev == []
# Elevation mismatch (dz = 1.0) -> miss
ev = kick_scenario(lambda h, p: (h.add_agent(1, x=1.0, z=1.0), h.relations.update({(0, 1): -1})))
assert ev == []
# Reversed agent array order -> picks nearest (slot 2 at 1.0m beats slot 1 at 1.6m)
ev = kick_scenario(lambda h, p: (
    h.add_agent(1, x=1.6), h.add_agent(2, x=1.0),
    h.relations.update({(0, 1): -1, (0, 2): -1}),
))
blows = [e for e in ev if e[0] == "deliver_blow"]
assert len(blows) == 1 and blows[0][2] == 2
# Wall obstruction -> miss
def wall_case(h, p):
    h.add_agent(1, x=1.1)
    h.relations[(0, 1)] = -1
    h.obstructed = True
assert kick_scenario(wall_case) == []
# Solid ally in front blocks kick (no friendly fire, hostile behind protected)
ev = kick_scenario(lambda h, p: (
    h.add_agent(1, x=0.8), h.add_agent(2, x=1.4),
    h.relations.update({(0, 1): 1, (0, 2): -1}),
))
assert ev == [], f"Ally should block corridor, got {ev}"
print("PASS: 1.8m forward geometry, nearest target, wall/ally blocking, silent miss")

# --- Test D: Low-FPS (15 FPS) window crossing [0.5, 0.7) without native updateKicking ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
h.add_agent(1, x=1.3)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.w32(p + 0x840, 24)
h.wf32(p + 0x864, 0.42)
h.events.clear()
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)  # frame 1: prog 0.42 -> no hit
assert not any(e[0] == "deliver_blow" for e in h.events)
h.wf32(p + 0x864, 0.74)
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)  # frame 2: [0.42, 0.74] overlaps [0.5, 0.7) -> HIT!
blows = [e for e in h.events if e[0] == "deliver_blow"]
assert len(blows) == 1 and blows[0][2] == 1
h.wf32(p + 0x864, 0.92)
h.events.clear()
h.invoke_hook(0x2b117, rcx=p, xmm1_f=0.067)  # frame 3: already consumed -> 0 extra hits
assert not any(e[0] == "deliver_blow" for e in h.events)
print("PASS: 15 FPS low-FPS impact window catch & single consumption")

# --- Test E: Piecewise-linear Strength scaling (knots, midpoints, clamping) ---
expected_scaling = [
    (5, 20.0, 0.5, 1),
    (10, 20.0, 0.5, 1),
    (15, 30.0, 1.0, 1),
    (20, 40.0, 1.5, 2),
    (25, 50.0, 2.25, 2),
    (30, 60.0, 3.0, 3),
    (46, 60.0 + 40.0 * (16.0 / 33.0), 3.0 + 2.0 * (16.0 / 33.0), 3),
    (63, 100.0, 5.0, 3),
    (99, 100.0, 5.0, 3),
]
for s, exp_dmg, exp_dist, exp_react in expected_scaling:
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
    assert abs(dmg - exp_dmg) < 0.02, f"STR {s}: dmg {dmg} != {exp_dmg}"
    # Inspect queued KnockbackSlot in .qstate (offset +40 inside SpartanState)
    slot_addr = BASE + 0x85ac00 + 40
    assert h.r32(slot_addr + 0) == 1
    assert h.r32(slot_addr + 12) == exp_react, f"STR {s}: react != {exp_react}"
    assert abs(h.rf32(slot_addr + 24) - exp_dist) < 0.02, f"STR {s}: dist != {exp_dist}"
print("PASS: piecewise-linear Strength scaling across STR 5..99")

# --- Test F: Active directional shield break + single body blow + audio/particle feedback ---
# Front-facing blocking shield -> breaks shield AND delivers 1 blunt blow + sparks + dust + custom sound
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
assert ("play_sound", 1, 0, 2, 0) in h.events  # index 2 = snd_qol_spartan_kick
assert ("burst_psys", 1, 14) in h.events       # index 1 = psys_game_hoof_dust
assert ("burst_psys", 2, 18) in h.events       # index 2 = psys_fire_sparks_1

# Back-facing shield -> shield untouched, body blow still delivered; unarmored -> no sparks
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2, fx=1.0, fy=0.0, armor=10)  # facing AWAY from player
h.relations[(0, 1)] = -1
h.shield_blocking.add(1)
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert not any(e[0] == "damage_shield" for e in h.events)
assert len([e for e in h.events if e[0] == "deliver_blow"]) == 1
assert not any(e[0] == "burst_psys" and e[1] == 2 for e in h.events)

# Sound fallback when snd_qol_spartan_kick is absent + sparks on armored target (bodyArmor >= 25)
h.reset_state()
h.set_sounds(["snd_blunt_hit", "snd_man_hit_blunt_strong"])
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2, armor=45)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.events.clear()
h.invoke_hook(0x2afec, rcx=p)
assert ("play_sound", 1, 0, 1, 0) in h.events  # fallback to snd_man_hit_blunt_strong
assert ("burst_psys", 2, 10) in h.events       # sparks on armored target
print("PASS: directional shield break, single body blow, audio fallback, dust & sparks")

# --- Test G: Post-updateBlow knockdown (440/441) vs lethal death preservation ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=30)
v = h.add_agent(1, x=1.2)
h.relations[(0, 1)] = -1
h.invoke_hook(0x4a589, rcx=p)
h.invoke_hook(0x2afec, rcx=p)
# Simulate updateBlow completing (clears m_hasBlow +0x9168 to 0 while victim survives)
h.w8(v + 0x9168, 0)
h.events.clear()
h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
assert ("set_action", 1, 0, 440) in h.events
assert ("set_action", 1, 1, 441) in h.events

# Lethal blow: victim dies (m_status = 2) -> NEVER force living 440/441 rise!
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
print("PASS: guaranteed knockdown (440/441) on surviving STR>=30 & native death on lethal blow")

# --- Test H: Smooth open-ground knockback at STR 10/20/30/63 & wall stop ---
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
    assert abs(traveled - exp_d) <= 0.18, f"STR {s_val}: expected ~{exp_d}m, got {traveled:.3f}m"
    assert h.r32(BASE + 0x85ac00 + 40) == 0, f"STR {s_val}: knockback slot should deactivate"

# Wall obstruction at x = 2.4m (1.2m travel) -> stops cleanly without infinite slide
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
assert h.r32(BASE + 0x85ac00 + 40) == 0, "Wall-stopped slot should deactivate cleanly"
assert abs(h.rf32(v + 0x9244)) < 1e-3
print(f"PASS: smooth collision-aware knockback ({traveled:.2f}m open ground) & clean wall stop")

# --- Test I: Collision-based secondary crowd control (max 3 hostiles, 0 dmg, 0 allies, 0 recursion) ---
h.reset_state()
p = h.add_agent(0, controller=2, strength=63)
v = h.add_agent(1, x=1.2)
h.relations[(0, 1)] = -1
# 5 hostiles + 1 ally along the primary's flight path
for idx, (ax, ay, rel) in enumerate([
    (2.0, 0.2, -1), (2.4, -0.2, 1), (2.8, 0.1, -1),
    (3.3, -0.1, -1), (3.9, 0.15, -1), (4.5, 0.0, -1),
], start=2):
    h.add_agent(idx, x=ax, y=ay)
    h.relations[(0, idx)] = rel
h.invoke_hook(0x4a589, rcx=p)
h.invoke_hook(0x2afec, rcx=p)
h.w8(v + 0x9168, 0)
h.events.clear()
for _ in range(40):
    h.invoke_hook(0x2b117, rcx=v, xmm1_f=0.016)
sec_staggers = [e for e in h.events if e[0] == "set_action" and e[1] != 1]
assert len(sec_staggers) == 3, f"Expected max 3 secondary hostiles, got {sec_staggers}"
assert all(e[3] == 394 and e[2] == 0 for e in sec_staggers)
assert all(e[1] != 3 for e in sec_staggers), "Ally (slot 3) must NEVER be staggered"
assert len({e[1] for e in sec_staggers}) == 3, "Each secondary hostile bumped at most once"
assert not any(e[0] in ("deliver_blow", "damage_shield") for e in h.events), "No secondary damage/shield break"
# Verify no secondary got added to KnockbackSlot[1..3] (no recursion)
for k in range(1, 4):
    assert h.r32(BASE + 0x85ac00 + 40 + k * 64) == 0
print("PASS: secondary crowd control (capped at 3 unique hostiles, 0 ally hits, 0 damage, 0 recursion)")

# --- Test J: Mission-open reset (0x252e9b) clears all transient state ---
h.w32(BASE + 0x85ac00, 77)
h.w32(BASE + 0x85ac00 + 40, 1)
h.events.clear()
h.invoke_hook(0x252e9b, rcx=0x201000)
assert ("stock_wm_clear", 0x201000) in h.events
assert all(b == 0 for b in h.uc.mem_read(BASE + 0x85ac00, 320))
print("PASS: mission-open reset clears all Spartan Kick state cleanly")
print("ALL SPARTAN KICK TESTS PASSED")
