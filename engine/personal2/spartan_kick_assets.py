"""Generate the original CC0 procedural Spartan Kick impact WAV asset.

Produces a punchy, cinematic, low-frequency physical THUMP / BOOM impact sound:
- 44.1 kHz, 16-bit signed PCM, mono, ~0.42 s
- 0 ms onset (immediate physical impact transient at sample 0)
- Sub-bass pitch drop (92 Hz -> 36 Hz) + damped leather/armor body thud
- Soft-clipped and normalized to -0.8 dBFS with zero clipping and clean fade-out
"""
from pathlib import Path
import hashlib
import math
import struct
import wave

SAMPLE_RATE = 44100
DURATION_S = 0.42
NUM_SAMPLES = int(SAMPLE_RATE * DURATION_S)


def _lcg(seed):
    state = seed & 0xFFFFFFFF
    while True:
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        yield ((state >> 8) / 16777216.0) * 2.0 - 1.0


def synthesize_spartan_kick_wav() -> bytes:
    """Deterministically synthesize the Spartan Kick impact WAV bytes."""
    rng = _lcg(0x53504152)  # 'SPAR'
    raw = [0.0] * NUM_SAMPLES

    # Simple 2-pole low-pass and band-pass filter states for physical grit
    lp1 = 0.0
    lp2 = 0.0
    hp1 = 0.0
    prev_n = 0.0

    phase_sub = 0.0
    phase_body = 0.0
    phase_crack = 0.0

    dt = 1.0 / SAMPLE_RATE

    for i in range(NUM_SAMPLES):
        t = i * dt
        n = next(rng)

        # Layer 1: Immediate 0 ms physical boot/chest impact punch (0 - 35 ms)
        # Starts near peak immediately so there is zero audible latency.
        f_crack = 260.0 * math.exp(-t / 0.012) + 65.0
        phase_crack += 2.0 * math.pi * f_crack * dt
        # Cosine starts at 1.0 at t=0 -> immediate 0 ms impact impulse
        env_crack = math.exp(-t / 0.016) * (0.45 + 0.55 * min(1.0, t / 0.0012))
        crack = math.cos(phase_crack) * env_crack * 0.85

        # Layer 2: Heavy chest/shield body thud (0 - 120 ms)
        f_body = 148.0 * math.exp(-t / 0.028) + 46.0
        phase_body += 2.0 * math.pi * f_body * dt
        env_body = math.exp(-t / 0.068) * min(1.0, (t + 0.0006) / 0.0015)
        body = (math.sin(phase_body) + 0.35 * math.sin(2.0 * phase_body)) * env_body * 0.90

        # Layer 3: Deep cinematic sub-bass THUMP / BOOM (0 - 340 ms)
        f_sub = 92.0 * math.exp(-t / 0.085) + 34.0
        phase_sub += 2.0 * math.pi * f_sub * dt
        env_sub = math.exp(-t / 0.135) * min(1.0, (t + 0.001) / 0.004)
        sub = (math.sin(phase_sub) + 0.22 * math.sin(2.0 * phase_sub)) * env_sub * 1.15

        # Layer 4: Filtered heavy cloth/leather/air-displacement thump (no gunfire hiss)
        # High-pass > 70 Hz, then 2-pole low-pass around 520 Hz
        hp1 = 0.985 * (hp1 + n - prev_n)
        prev_n = n
        alpha = 0.072
        lp1 += alpha * (hp1 - lp1)
        lp2 += alpha * (lp1 - lp2)
        env_grit = math.exp(-t / 0.048) * min(1.0, (t + 0.0005) / 0.001)
        grit = lp2 * env_grit * 1.65

        sample = crack + body + sub + grit

        # Smooth end fade over last 35 ms to guarantee zero click
        rem = DURATION_S - t
        if rem < 0.035:
            sample *= max(0.0, rem / 0.035) ** 2

        raw[i] = sample

    # Remove DC offset
    mean = sum(raw) / len(raw)
    raw = [x - mean for x in raw]

    # Gentle analog soft-clipping for punchy weight without harsh digital clipping
    shaped = [math.tanh(x * 1.35) for x in raw]

    # Peak normalize to -0.8 dBFS (~0.912)
    peak = max(abs(x) for x in shaped)
    scale = 0.912 / peak if peak > 0 else 1.0
    pcm = bytearray()
    for x in shaped:
        val = max(-32767, min(32767, int(round(x * scale * 32767.0))))
        pcm.extend(struct.pack('<h', val))

    # Build canonical 44-byte RIFF/WAVE header + PCM payload
    data_size = len(pcm)
    header = struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 36 + data_size, b'WAVE',
        b'fmt ', 16, 1, 1, SAMPLE_RATE, SAMPLE_RATE * 2, 2, 16,
        b'data', data_size,
    )
    return header + bytes(pcm)


def main():
    root = Path(__file__).resolve().parents[2]
    out = root / 'assets' / 'spartan_kick' / 'Sounds' / 'qol_spartan_kick.wav'
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = synthesize_spartan_kick_wav()
    out.write_bytes(wav)
    # Validate readable via stdlib wave module
    with wave.open(str(out), 'rb') as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == SAMPLE_RATE
        nframes = wf.getnframes()
        frames = wf.readframes(nframes)
    samples = struct.unpack(f'<{nframes}h', frames)
    peak = max(abs(s) for s in samples)
    first_10ms_peak = max(abs(s) for s in samples[:int(SAMPLE_RATE * 0.01)])
    clipped = sum(1 for s in samples if abs(s) >= 32767)
    rms = math.sqrt(sum(s * s for s in samples) / nframes) / 32767.0
    print(
        f'Generated {out} ({len(wav)} bytes, {nframes/SAMPLE_RATE:.3f}s, '
        f'peak={peak/32767:.3f}, onset10ms={first_10ms_peak/32767:.3f}, '
        f'rms={rms:.3f}, clipped={clipped}, sha256={hashlib.sha256(wav).hexdigest()})'
    )


if __name__ == '__main__':
    main()
