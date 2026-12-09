"""
Generate gentle, cozy Christmas sound effects for the 3D Gingerbread House Puzzle.
Produces:
  - assets/audio/sfx_pickup.wav   (light rounded 'poko' pop)
  - assets/audio/sfx_rotate.wav   (soft gentle wooden tick)
  - assets/audio/sfx_snap.wav     (cozy 'koton / kachi' snap with subtle bell shimmer)
  - assets/audio/sfx_complete.wav (short festive sleigh bells + glockenspiel fanfare)
  - assets/audio/sfx_ui.wav       (soft pleasant button tap)
"""

import os
import wave
import numpy as np

SR = 44100


def save_wav(path: str, samples: np.ndarray) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    peak = np.max(np.abs(samples))
    if peak > 0.92:
        samples = samples * (0.92 / peak)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {path} ({len(samples) / SR:.2f}s)")


def make_pickup() -> np.ndarray:
    """Light rounded 'ポコッ' (poko) pop sound."""
    dur = 0.14
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Rising pitch bubble/wood pop: 360 Hz -> 640 Hz
    freq = 360.0 + 280.0 * (1.0 - np.exp(-t * 38.0))
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    env = np.sin(np.minimum(t / 0.012, 1.0) * np.pi * 0.5) * np.exp(-t * 28.0)
    body = np.sin(phase) * 0.72 + np.sin(phase * 2.0) * 0.16
    # Subtle soft marimba overtone
    ping = np.sin(2.0 * np.pi * 1046.5 * t) * np.exp(-t * 42.0) * 0.12
    return (body * env + ping) * 0.85


def make_rotate() -> np.ndarray:
    """Gentle wooden tick for 90-degree piece rotation."""
    dur = 0.09
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.exp(-t * 58.0) * np.minimum(t / 0.003, 1.0)
    sig = (
        np.sin(2.0 * np.pi * 680.0 * t) * 0.55
        + np.sin(2.0 * np.pi * 1320.0 * t) * 0.25
        + np.sin(2.0 * np.pi * 1980.0 * t) * 0.10
    )
    return sig * env * 0.7


def make_snap() -> np.ndarray:
    """Cozy 'コトン・カチッ' wooden fit + tiny bright chime."""
    dur = 0.28
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)

    # 1. Warm wooden 'koton' knock at t=0
    f_knock = 260.0 + 140.0 * np.exp(-t * 60.0)
    p_knock = 2.0 * np.pi * np.cumsum(f_knock) / SR
    e_knock = np.exp(-t * 36.0) * np.minimum(t / 0.004, 1.0)
    knock = (np.sin(p_knock) * 0.65 + np.sin(p_knock * 2.02) * 0.20) * e_knock

    # 2. Crisp 'kachi' click + gentle glockenspiel sparkle at t=0.032s
    t2 = np.maximum(0.0, t - 0.032)
    m2 = (t >= 0.032).astype(np.float64)
    click = np.sin(2.0 * np.pi * 1568.0 * t2) * np.exp(-t2 * 48.0) * 0.28 * m2
    chime = (
        np.sin(2.0 * np.pi * 1046.5 * t2) * 0.30
        + np.sin(2.0 * np.pi * 1318.5 * t2) * 0.22
        + np.sin(2.0 * np.pi * 2093.0 * t2) * 0.12
    ) * np.exp(-t2 * 13.0) * m2

    return (knock + click + chime) * 0.85


def make_ui() -> np.ndarray:
    """Soft, friendly music-box tap for UI buttons."""
    dur = 0.11
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.minimum(t / 0.004, 1.0) * np.exp(-t * 38.0)
    sig = (
        np.sin(2.0 * np.pi * 880.0 * t) * 0.55
        + np.sin(2.0 * np.pi * 1760.0 * t) * 0.22
    )
    return sig * env * 0.65


def make_complete() -> np.ndarray:
    """Short festive Christmas fanfare: sparkling glockenspiel arpeggio + sleigh bells."""
    dur = 2.4
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(1225)

    # Glockenspiel notes (C major festive arpeggio + warm cadence: C5 E5 G5 B5 C6 E6 G6 C6)
    notes = [
        (0.00, 523.25, 0.55),  # C5
        (0.11, 659.25, 0.55),  # E5
        (0.22, 783.99, 0.60),  # G5
        (0.34, 1046.50, 0.85), # C6
        (0.50, 987.77, 0.50),  # B5
        (0.62, 1046.50, 0.55), # C6
        (0.76, 1318.51, 1.15), # E6
        (0.76, 1046.50, 1.15), # C6 harmony
        (0.76, 783.99, 1.15),  # G5 harmony
        (0.92, 1567.98, 1.35), # G6 sparkle top
        (1.06, 2093.00, 1.20), # C7 final star chime
    ]

    for start_s, freq, length_s in notes:
        i0 = int(start_s * SR)
        m = min(int(length_s * SR), n - i0)
        if m <= 0:
            continue
        t = np.linspace(0, m / SR, m, endpoint=False)
        env = np.minimum(t / 0.006, 1.0) * np.exp(-t * (3.2 / max(length_s, 0.3)))
        # Music-box / glockenspiel timbre
        tone = (
            np.sin(2.0 * np.pi * freq * t) * 0.62
            + np.sin(2.0 * np.pi * freq * 2.0 * t) * 0.22 * np.exp(-t * 5.0)
            + np.sin(2.0 * np.pi * freq * 3.0 * t) * 0.09 * np.exp(-t * 9.0)
        )
        out[i0 : i0 + m] += tone * env * 0.30

    # Shimmering sleigh bells (band-limited high metallic jingles at rhythmic shakes)
    bell_times = [0.02, 0.24, 0.48, 0.74, 0.96, 1.24]
    bell_freqs = [4280.0, 5120.0, 5890.0, 6640.0, 7420.0, 8190.0]
    for bt in bell_times:
        i0 = int(bt * SR)
        m = min(int(0.32 * SR), n - i0)
        if m <= 0:
            continue
        t = np.linspace(0, m / SR, m, endpoint=False)
        jingle = np.zeros(m, dtype=np.float64)
        for bf in bell_freqs:
            jitter = rng.uniform(0.985, 1.015)
            phase_off = rng.uniform(0, 2 * np.pi)
            decay = rng.uniform(11.0, 18.0)
            jingle += np.sin(2.0 * np.pi * bf * jitter * t + phase_off) * np.exp(-t * decay)
        env = np.minimum(t / 0.012, 1.0) * np.exp(-t * 8.5)
        out[i0 : i0 + m] += (jingle / len(bell_freqs)) * env * 0.22

    return out * 0.90


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    audio_dir = os.path.join(root, "assets", "audio")
    save_wav(os.path.join(audio_dir, "sfx_pickup.wav"), make_pickup())
    save_wav(os.path.join(audio_dir, "sfx_rotate.wav"), make_rotate())
    save_wav(os.path.join(audio_dir, "sfx_snap.wav"), make_snap())
    save_wav(os.path.join(audio_dir, "sfx_complete.wav"), make_complete())
    save_wav(os.path.join(audio_dir, "sfx_ui.wav"), make_ui())


if __name__ == "__main__":
    main()
