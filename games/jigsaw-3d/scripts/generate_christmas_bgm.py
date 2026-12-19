"""
Generate a warm, cozy, unmistakably Christmas looping BGM for the 3D Gingerbread House Puzzle.
Arrangement:
  - Part 1 (16 bars, 4/4, 112 BPM): "Jingle Bells" (Chorus) in G major
  - Part 2 (16 bars, 3/4, 120 BPM): "We Wish You a Merry Christmas" in G major
Instruments:
  - Celesta / music-box lead with warm felt-hammer transient & subtle glockenspiel sparkle
  - Plucked harp / soft felt-piano arpeggiated accompaniment
  - Lush mellow legato strings pad with gentle vibrato
  - Warm pizzicato bass
  - Delicate rhythmic sleigh bells
  - Stereo warm hall reverb with circular tail wraparound for seamless looping
Output:
  - assets/audio/bgm_christmas.mp3
"""

import os
import subprocess
import tempfile
import wave
import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100


def note_to_freq(name: str) -> float:
    """Convert scientific pitch notation (e.g. 'G4', 'F#5', 'Bb3') to Hz."""
    semis = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
        "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
        "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    if len(name) >= 2 and name[1] in ("#", "b"):
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    midi = (octave + 1) * 12 + semis[pitch]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def add_stereo(buf_l: np.ndarray, buf_r: np.ndarray, start_s: float, sig: np.ndarray, pan: float = 0.0, gain: float = 1.0) -> None:
    """Mix a mono signal into stereo buffers with constant-power panning (-1..1)."""
    i0 = int(round(start_s * SR))
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    if i0 >= len(buf_l) or len(sig) == 0:
        return
    m = min(len(sig), len(buf_l) - i0)
    angle = (pan * 0.5 + 0.5) * (np.pi * 0.5)
    gl = np.cos(angle) * gain
    gr = np.sin(angle) * gain
    buf_l[i0 : i0 + m] += sig[:m] * gl
    buf_r[i0 : i0 + m] += sig[:m] * gr


def synth_celesta(freq: float, dur_s: float, vel: float = 0.85, sparkle: bool = False) -> np.ndarray:
    """Warm celesta / music-box bell tone with soft felt mallet attack."""
    total = min(dur_s + 1.35, 3.2)
    n = int(total * SR)
    t = np.linspace(0.0, total, n, endpoint=False)

    # Gentle attack + warm bell decay
    attack = np.minimum(t / 0.008, 1.0)
    decay_rate = 1.7 + (freq / 1200.0) * 1.1
    env_main = attack * np.exp(-t * decay_rate)

    # Celesta harmonic profile: warm silky fundamental, gentle 2nd, soft woody 3rd
    tone = (
        0.70 * np.sin(2.0 * np.pi * freq * t)
        + 0.20 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * (decay_rate * 1.8))
        + 0.06 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * (decay_rate * 3.2))
        + 0.025 * np.sin(2.0 * np.pi * freq * 4.005 * t) * np.exp(-t * (decay_rate * 4.4))
    ) * env_main

    if sparkle:
        # Delicate octave-up glockenspiel shimmer
        s_env = np.minimum(t / 0.006, 1.0) * np.exp(-t * (decay_rate * 2.3))
        tone += 0.11 * np.sin(2.0 * np.pi * freq * 2.0 * t) * s_env

    # Soft felt hammer thump (very subtle, gives acoustic realism)
    hammer_env = np.exp(-t * 110.0) * np.minimum(t / 0.002, 1.0)
    hammer = 0.05 * np.sin(2.0 * np.pi * (freq * 1.5) * t) * hammer_env

    return (tone + hammer) * vel


def synth_harp(freq: float, dur_s: float, vel: float = 0.55) -> np.ndarray:
    """Warm plucked harp / acoustic accompaniment note."""
    total = min(dur_s + 1.1, 2.4)
    n = int(total * SR)
    t = np.linspace(0.0, total, n, endpoint=False)

    attack = np.minimum(t / 0.006, 1.0)
    base_decay = 2.1 + (freq / 900.0) * 1.2
    sig = (
        0.60 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t * base_decay)
        + 0.25 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * base_decay * 1.9)
        + 0.10 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * base_decay * 3.1)
        + 0.04 * np.sin(2.0 * np.pi * freq * 4.0 * t) * np.exp(-t * base_decay * 4.4)
    ) * attack
    return sig * vel


def synth_pizz_bass(freq: float, dur_s: float, vel: float = 0.65) -> np.ndarray:
    """Warm acoustic upright / cello pizzicato bass."""
    total = min(dur_s + 0.6, 1.4)
    n = int(total * SR)
    t = np.linspace(0.0, total, n, endpoint=False)
    attack = np.minimum(t / 0.009, 1.0)
    sig = (
        0.72 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 3.2)
        + 0.24 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * 6.5)
        + 0.06 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * 12.0)
    ) * attack
    return sig * vel


def synth_string_voice(freq: float, dur_s: float, vel: float = 0.30, rng: np.random.Generator | None = None) -> np.ndarray:
    """Warm, mellow legato string ensemble voice with subtle vibrato and detuning."""
    rel = 0.35
    total = dur_s + rel
    n = int(total * SR)
    t = np.linspace(0.0, total, n, endpoint=False)

    # Smooth bow envelope
    att = min(0.18, dur_s * 0.35)
    env = np.ones(n, dtype=np.float64)
    att_n = max(1, int(att * SR))
    env[:att_n] = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, att_n)))
    rel_start = int(dur_s * SR)
    if rel_start < n:
        rel_n = n - rel_start
        env[rel_start:] = 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, rel_n)))

    # Subtle delayed vibrato
    vib_depth = 0.0028 * np.minimum(t / 0.45, 1.0)
    vib_phase = 2.0 * np.pi * 4.8 * t

    sig = np.zeros(n, dtype=np.float64)
    detunes = (-0.0022, 0.0, 0.0022)
    for d in detunes:
        f_inst = freq * (1.0 + d + vib_depth * np.sin(vib_phase + (d * 300.0)))
        phase = 2.0 * np.pi * np.cumsum(f_inst) / SR
        p0 = rng.uniform(0, 2 * np.pi) if rng is not None else 0.0
        # Warm roll-off harmonics (mellow violin/viola/cello)
        voice = (
            0.62 * np.sin(phase + p0)
            + 0.24 * np.sin(2.0 * phase + p0)
            + 0.11 * np.sin(3.0 * phase + p0)
            + 0.05 * np.sin(4.0 * phase + p0)
            + 0.02 * np.sin(5.0 * phase + p0)
        )
        sig += voice / len(detunes)

    return sig * env * vel


def synth_sleigh_bell(vel: float, rng: np.random.Generator, accent: bool = False) -> np.ndarray:
    """Delicate, airy metallic sleigh bell jingle shake."""
    dur = 0.28 if accent else 0.20
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False)

    bell_freqs = [4150.0, 4680.0, 5240.0, 5790.0, 6380.0, 7020.0, 7690.0, 8420.0, 9150.0]
    jingle = np.zeros(n, dtype=np.float64)
    for bf in bell_freqs:
        f_j = bf * rng.uniform(0.985, 1.015)
        ph = rng.uniform(0.0, 2.0 * np.pi)
        dec = rng.uniform(12.0, 19.0) if accent else rng.uniform(16.0, 25.0)
        jingle += np.sin(2.0 * np.pi * f_j * t + ph) * np.exp(-t * dec)

    # Subtle band-passed metallic rattle shimmer for authentic sleigh-bell air
    noise = rng.standard_normal(n)
    sos_bp = butter(2, [5400.0, 9600.0], btype="band", fs=SR, output="sos")
    shimmer = sosfilt(sos_bp, noise) * 0.28

    # Double-tap micro-shake envelope
    env1 = np.minimum(t / 0.007, 1.0) * np.exp(-t * (10.5 if accent else 15.5))
    t2 = np.maximum(0.0, t - 0.036)
    m2 = (t >= 0.036).astype(np.float64)
    env2 = np.minimum(t2 / 0.008, 1.0) * np.exp(-t2 * 17.0) * m2 * 0.48
    env = env1 + env2

    return ((jingle / len(bell_freqs)) + shimmer) * env * vel


def apply_stereo_reverb(dry_l: np.ndarray, dry_r: np.ndarray, wet: float = 0.28) -> tuple[np.ndarray, np.ndarray]:
    """Warm stereo multi-tap + damped feedback comb reverb."""
    n = len(dry_l)
    wet_l = np.zeros(n, dtype=np.float64)
    wet_r = np.zeros(n, dtype=np.float64)

    # Early reflections for cozy living-room warmth
    early_l = [(0.017, 0.24), (0.031, 0.19), (0.047, 0.15), (0.068, 0.11)]
    early_r = [(0.021, 0.24), (0.037, 0.18), (0.053, 0.14), (0.074, 0.10)]
    for d_s, g in early_l:
        d = int(d_s * SR)
        if d < n:
            wet_l[d:] += dry_l[:-d] * g
            wet_r[d:] += dry_l[:-d] * (g * 0.35)
    for d_s, g in early_r:
        d = int(d_s * SR)
        if d < n:
            wet_r[d:] += dry_r[:-d] * g
            wet_l[d:] += dry_r[:-d] * (g * 0.35)

    # Diffuse warm tail via staggered damped echoes (fast, clean, zero-ringing)
    taps = [
        (0.095, 0.26, 0.18),
        (0.142, 0.21, 0.24),
        (0.203, 0.18, 0.15),
        (0.278, 0.14, 0.18),
        (0.369, 0.11, 0.12),
        (0.475, 0.085, 0.10),
        (0.602, 0.065, 0.075),
        (0.751, 0.048, 0.055),
        (0.920, 0.034, 0.038),
        (1.120, 0.022, 0.025),
        (1.360, 0.014, 0.016),
    ]
    mono = 0.5 * (dry_l + dry_r)
    sos_warm = butter(2, 3200.0, btype="low", fs=SR, output="sos")
    mono_warm = sosfilt(sos_warm, mono)

    for d_s, gl, gr in taps:
        d1 = int(d_s * SR)
        d2 = int((d_s + 0.013) * SR)
        if d1 < n:
            wet_l[d1:] += mono_warm[:-d1] * gl
        if d2 < n:
            wet_r[d2:] += mono_warm[:-d2] * gr

    out_l = dry_l * (1.0 - wet * 0.25) + wet_l * wet
    out_r = dry_r * (1.0 - wet * 0.25) + wet_r * wet
    return out_l, out_r


# Chord voicings (bass, harp arpeggio notes, warm string pad notes)
CHORDS = {
    "G":    ("G2",  ["G3", "B3", "D4", "G4"],       ["G3", "B3", "D4"]),
    "C":    ("C3",  ["C4", "E4", "G4", "C5"],       ["G3", "C4", "E4"]),
    "A7":   ("A2",  ["A3", "C#4", "E4", "G4"],      ["G3", "A3", "C#4", "E4"]),
    "D7":   ("D3",  ["D4", "F#4", "A4", "C5"],      ["F#3", "C4", "D4"]),
    "D":    ("D3",  ["D4", "F#4", "A4", "D5"],      ["F#3", "A3", "D4"]),
    "D/F#": ("F#2", ["D4", "F#4", "A4", "D5"],      ["F#3", "A3", "D4"]),
    "B7":   ("B2",  ["B3", "D#4", "F#4", "A4"],     ["F#3", "A3", "B3", "D#4"]),
    "Em":   ("E2",  ["E3", "G3", "B3", "E4"],       ["G3", "B3", "E4"]),
}


def build_track() -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(20261225)

    # Part 1: "Jingle Bells" (Chorus) - 16 bars of 4/4 at 112 BPM
    bpm_jb = 112.0
    beat_jb = 60.0 / bpm_jb
    jb_bars = 16
    jb_dur = jb_bars * 4.0 * beat_jb

    # Part 2: "We Wish You a Merry Christmas" - 16 bars of 3/4 at 120 BPM
    bpm_ww = 120.0
    beat_ww = 60.0 / bpm_ww
    ww_bars = 16
    ww_dur = ww_bars * 3.0 * beat_ww

    loop_dur = jb_dur + ww_dur
    tail_pad = 3.0
    total_n = int(round((loop_dur + tail_pad) * SR))
    loop_n = int(round(loop_dur * SR))

    buf_l = np.zeros(total_n, dtype=np.float64)
    buf_r = np.zeros(total_n, dtype=np.float64)

    # =========================================================================
    # PART 1: JINGLE BELLS (Chorus, 16 bars in 4/4, G major)
    # =========================================================================
    jb_chords = [
        "G", "G", "G", "G",
        "C", "G", "A7", "D7",
        "G", "G", "G", "G",
        "C", "G", "D7", "G",
    ]

    # Melody: (bar_0idx, beat_0idx, note, dur_beats, vel)
    jb_melody = [
        # Phrase 1 (bars 0-3)
        (0, 0.0, "B5", 1.0, 0.84), (0, 1.0, "B5", 1.0, 0.78), (0, 2.0, "B5", 2.0, 0.90),
        (1, 0.0, "B5", 1.0, 0.84), (1, 1.0, "B5", 1.0, 0.78), (1, 2.0, "B5", 2.0, 0.90),
        (2, 0.0, "B5", 1.0, 0.84), (2, 1.0, "D6", 1.0, 0.92), (2, 2.0, "G5", 1.5, 0.82), (2, 3.5, "A5", 0.5, 0.78),
        (3, 0.0, "B5", 3.6, 0.92),
        # Phrase 2 (bars 4-7)
        (4, 0.0, "C6", 1.0, 0.88), (4, 1.0, "C6", 1.0, 0.82), (4, 2.0, "C6", 1.5, 0.86), (4, 3.5, "C6", 0.5, 0.76),
        (5, 0.0, "C6", 1.0, 0.84), (5, 1.0, "B5", 1.0, 0.80), (5, 2.0, "B5", 1.0, 0.78), (5, 3.0, "B5", 0.5, 0.74), (5, 3.5, "B5", 0.5, 0.78),
        (6, 0.0, "B5", 1.0, 0.86), (6, 1.0, "A5", 1.0, 0.82), (6, 2.0, "A5", 1.0, 0.78), (6, 3.0, "B5", 1.0, 0.84),
        (7, 0.0, "A5", 2.0, 0.86), (7, 2.0, "D6", 2.0, 0.92),
        # Phrase 3 (bars 8-11) - brighter sparkle on second half
        (8, 0.0, "B5", 1.0, 0.88), (8, 1.0, "B5", 1.0, 0.82), (8, 2.0, "B5", 2.0, 0.94),
        (9, 0.0, "B5", 1.0, 0.88), (9, 1.0, "B5", 1.0, 0.82), (9, 2.0, "B5", 2.0, 0.94),
        (10, 0.0, "B5", 1.0, 0.88), (10, 1.0, "D6", 1.0, 0.95), (10, 2.0, "G5", 1.5, 0.84), (10, 3.5, "A5", 0.5, 0.80),
        (11, 0.0, "B5", 3.6, 0.94),
        # Phrase 4 (bars 12-15) + pickup D5 on beat 3 of bar 15 into We Wish You a Merry Christmas
        (12, 0.0, "C6", 1.0, 0.90), (12, 1.0, "C6", 1.0, 0.84), (12, 2.0, "C6", 1.5, 0.88), (12, 3.5, "C6", 0.5, 0.78),
        (13, 0.0, "C6", 1.0, 0.86), (13, 1.0, "B5", 1.0, 0.82), (13, 2.0, "B5", 1.0, 0.80), (13, 3.0, "B5", 0.5, 0.76), (13, 3.5, "B5", 0.5, 0.80),
        (14, 0.0, "D6", 1.0, 0.92), (14, 1.0, "D6", 1.0, 0.86), (14, 2.0, "C6", 1.0, 0.84), (14, 3.0, "A5", 1.0, 0.80),
        (15, 0.0, "G5", 2.8, 0.92),
        # Gentle pickup D5 into We Wish You a Merry Christmas!
        (15, 3.0, "D5", 1.0, 0.76),
    ]

    for bar in range(jb_bars):
        t_bar = bar * 4.0 * beat_jb
        chord = jb_chords[bar]
        bass_note, harp_notes, pad_notes = CHORDS[chord]

        # Warm pizzicato bass on beats 1 and 3
        add_stereo(buf_l, buf_r, t_bar, synth_pizz_bass(note_to_freq(bass_note), 1.8 * beat_jb, 0.52), pan=-0.18, gain=0.40)
        if bar != 15:
            fifth_note = harp_notes[2] if len(harp_notes) > 2 else bass_note
            add_stereo(
                buf_l, buf_r, t_bar + 2.0 * beat_jb,
                synth_pizz_bass(note_to_freq(fifth_note) * 0.5, 1.5 * beat_jb, 0.40),
                pan=-0.12, gain=0.34,
            )

        # Gentle harp eighth-note arpeggio (cozy music-box accompaniment)
        arp_pattern = [0, 1, 2, 3, 2, 1, 2, 1] if bar not in (3, 11, 15) else [0, 1, 2, 3, 2, 3]
        for step_idx, note_idx in enumerate(arp_pattern):
            t_arp = t_bar + step_idx * 0.5 * beat_jb + rng.uniform(-0.003, 0.003)
            h_note = harp_notes[note_idx % len(harp_notes)]
            vel_h = 0.44 if step_idx % 2 == 0 else 0.34
            pan_h = -0.32 + 0.16 * (note_idx % 4)
            add_stereo(buf_l, buf_r, t_arp, synth_harp(note_to_freq(h_note), 1.1 * beat_jb, vel_h), pan=pan_h, gain=0.25)

        # Warm legato strings pad
        pad_dur = 3.9 * beat_jb
        for idx_p, p_note in enumerate(pad_notes):
            pan_p = -0.38 + 0.38 * idx_p
            add_stereo(
                buf_l, buf_r, t_bar,
                synth_string_voice(note_to_freq(p_note), pad_dur, 0.26, rng),
                pan=np.clip(pan_p, -0.5, 0.5), gain=0.25,
            )

        # Delicate sleigh bells: crisp holiday pulse on every beat (stronger on 2 & 4, softer on 1 & 3)
        for b in range(4):
            if bar == 15 and b >= 2:
                continue
            t_bell = t_bar + b * beat_jb + rng.uniform(-0.004, 0.004)
            is_acc = b in (1, 3)
            vel_b = 0.28 if is_acc else 0.15
            if bar >= 8:
                vel_b *= 1.15
            add_stereo(buf_l, buf_r, t_bell, synth_sleigh_bell(vel_b, rng, accent=is_acc), pan=0.30 if is_acc else -0.25, gain=0.56)

    for bar, beat, note, dur_b, vel in jb_melody:
        t_note = (bar * 4.0 + beat) * beat_jb + rng.uniform(-0.003, 0.003)
        sparkle = bar >= 8 and not (bar == 15 and beat >= 3.0)
        sig = synth_celesta(note_to_freq(note), dur_b * beat_jb, vel, sparkle=sparkle)
        add_stereo(buf_l, buf_r, t_note, sig, pan=0.06, gain=0.46)

    # =========================================================================
    # PART 2: WE WISH YOU A MERRY CHRISTMAS (16 bars in 3/4 waltz, G major)
    # =========================================================================
    t_ww0 = jb_dur
    ww_chords = [
        ("G", None), ("C", None), ("A7", None), ("D7", None),
        ("B7", None), ("Em", None), ("C", "D7"), ("G", None),
        ("G", None), ("D/F#", None), ("Em", None), ("D", None),
        ("G", None), ("D/F#", None), ("C", "D7"), ("G", None),
    ]

    ww_melody = [
        # Bar 0-3: We wish you a merry Christmas, we wish you a merry Christmas
        (0, 0.0, "G5", 1.0, 0.88), (0, 1.0, "G5", 0.5, 0.80), (0, 1.5, "A5", 0.5, 0.82), (0, 2.0, "G5", 0.5, 0.80), (0, 2.5, "F#5", 0.5, 0.78),
        (1, 0.0, "E5", 1.0, 0.86), (1, 1.0, "E5", 1.0, 0.80), (1, 2.0, "E5", 1.0, 0.82),
        (2, 0.0, "A5", 1.0, 0.90), (2, 1.0, "A5", 0.5, 0.82), (2, 1.5, "B5", 0.5, 0.85), (2, 2.0, "A5", 0.5, 0.82), (2, 2.5, "G5", 0.5, 0.80),
        (3, 0.0, "F#5", 1.0, 0.86), (3, 1.0, "D5", 1.0, 0.78), (3, 2.0, "D5", 1.0, 0.80),
        # Bar 4-7: We wish you a merry Christmas and a happy new year!
        (4, 0.0, "B5", 1.0, 0.92), (4, 1.0, "B5", 0.5, 0.84), (4, 1.5, "C6", 0.5, 0.88), (4, 2.0, "B5", 0.5, 0.84), (4, 2.5, "A5", 0.5, 0.82),
        (5, 0.0, "G5", 1.0, 0.88), (5, 1.0, "E5", 1.0, 0.82), (5, 2.0, "D5", 0.5, 0.74), (5, 2.5, "D5", 0.5, 0.78),
        (6, 0.0, "E5", 1.0, 0.86), (6, 1.0, "A5", 1.0, 0.88), (6, 2.0, "F#5", 1.0, 0.86),
        (7, 0.0, "G5", 2.0, 0.92), (7, 2.0, "D5", 1.0, 0.78),
        # Bar 8-11: Good tidings we bring to you and your kin;
        (8, 0.0, "G5", 1.0, 0.86), (8, 1.0, "G5", 1.0, 0.82), (8, 2.0, "G5", 1.0, 0.84),
        (9, 0.0, "F#5", 2.0, 0.88), (9, 2.0, "F#5", 1.0, 0.80),
        (10, 0.0, "G5", 1.0, 0.86), (10, 1.0, "F#5", 1.0, 0.82), (10, 2.0, "E5", 1.0, 0.80),
        (11, 0.0, "D5", 2.0, 0.86), (11, 2.0, "A5", 1.0, 0.84),
        # Bar 12-15: Good tidings for Christmas and a happy new year!
        (12, 0.0, "B5", 1.0, 0.92), (12, 1.0, "A5", 1.0, 0.86), (12, 2.0, "G5", 1.0, 0.84),
        (13, 0.0, "D6", 1.0, 0.94), (13, 1.0, "D5", 1.0, 0.78), (13, 2.0, "D5", 0.5, 0.76), (13, 2.5, "D5", 0.5, 0.80),
        (14, 0.0, "E5", 1.0, 0.86), (14, 1.0, "A5", 1.0, 0.90), (14, 2.0, "F#5", 1.0, 0.88),
        (15, 0.0, "G5", 2.9, 0.94),
    ]

    for bar in range(ww_bars):
        t_bar = t_ww0 + bar * 3.0 * beat_ww
        c1, c2 = ww_chords[bar]
        bass_note, harp_notes, pad_notes = CHORDS[c1]

        # Waltz bass on beat 1
        add_stereo(buf_l, buf_r, t_bar, synth_pizz_bass(note_to_freq(bass_note), 2.2 * beat_ww, 0.54), pan=-0.18, gain=0.40)

        # Cozy waltz harp "oom-pah-pah" broken chords
        add_stereo(buf_l, buf_r, t_bar, synth_harp(note_to_freq(harp_notes[0]), 1.6 * beat_ww, 0.42), pan=-0.26, gain=0.25)
        add_stereo(buf_l, buf_r, t_bar + 1.0 * beat_ww, synth_harp(note_to_freq(harp_notes[1]), 1.2 * beat_ww, 0.38), pan=-0.05, gain=0.24)
        add_stereo(buf_l, buf_r, t_bar + 1.0 * beat_ww + 0.018, synth_harp(note_to_freq(harp_notes[2]), 1.2 * beat_ww, 0.36), pan=0.14, gain=0.24)

        if c2 is not None:
            bass2, harp2, pad2 = CHORDS[c2]
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww, synth_pizz_bass(note_to_freq(bass2), 1.0 * beat_ww, 0.46), pan=-0.15, gain=0.35)
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww, synth_harp(note_to_freq(harp2[1]), 1.1 * beat_ww, 0.38), pan=0.05, gain=0.24)
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww + 0.018, synth_harp(note_to_freq(harp2[2]), 1.1 * beat_ww, 0.36), pan=0.22, gain=0.24)
            # Split string pad
            for idx_p, p_note in enumerate(pad_notes):
                add_stereo(buf_l, buf_r, t_bar, synth_string_voice(note_to_freq(p_note), 1.9 * beat_ww, 0.26, rng), pan=-0.35 + 0.35 * idx_p, gain=0.25)
            for idx_p, p_note in enumerate(pad2):
                add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww, synth_string_voice(note_to_freq(p_note), 0.95 * beat_ww, 0.26, rng), pan=-0.35 + 0.35 * idx_p, gain=0.25)
        else:
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww, synth_harp(note_to_freq(harp_notes[2]), 1.1 * beat_ww, 0.36), pan=0.10, gain=0.23)
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww + 0.018, synth_harp(note_to_freq(harp_notes[3]), 1.1 * beat_ww, 0.34), pan=0.26, gain=0.23)
            for idx_p, p_note in enumerate(pad_notes):
                add_stereo(buf_l, buf_r, t_bar, synth_string_voice(note_to_freq(p_note), 2.9 * beat_ww, 0.26, rng), pan=np.clip(-0.38 + 0.38 * idx_p, -0.5, 0.5), gain=0.25)

        # Gentle waltz sleigh bells on beats 2 and 3 (light festive shimmer)
        if bar < 15:
            add_stereo(buf_l, buf_r, t_bar + 1.0 * beat_ww, synth_sleigh_bell(0.22, rng, accent=True), pan=0.28, gain=0.52)
            add_stereo(buf_l, buf_r, t_bar + 2.0 * beat_ww, synth_sleigh_bell(0.15, rng, accent=False), pan=-0.24, gain=0.48)
        else:
            # Final resolving bar: gentle sparkling ascending G-major harp flourish leading back to Jingle Bells
            flourish = ["G4", "B4", "D5", "G5", "B5"]
            for fi, fn in enumerate(flourish):
                add_stereo(buf_l, buf_r, t_bar + (0.6 + fi * 0.28) * beat_ww, synth_harp(note_to_freq(fn), 1.4 * beat_ww, 0.30), pan=-0.2 + 0.1 * fi, gain=0.22)
            add_stereo(buf_l, buf_r, t_bar + 0.05, synth_sleigh_bell(0.25, rng, accent=True), pan=0.22, gain=0.54)

    for bar, beat, note, dur_b, vel in ww_melody:
        t_note = t_ww0 + (bar * 3.0 + beat) * beat_ww + rng.uniform(-0.003, 0.003)
        sparkle = bar in (4, 12, 13, 15)
        sig = synth_celesta(note_to_freq(note), dur_b * beat_ww, vel, sparkle=sparkle)
        add_stereo(buf_l, buf_r, t_note, sig, pan=-0.05, gain=0.47)

    # Apply lush warm stereo reverb
    wet_l, wet_r = apply_stereo_reverb(buf_l, buf_r, wet=0.30)

    # Circular wrap of reverb tail back onto the start for 100% seamless loop
    tail_len = total_n - loop_n
    out_l = wet_l[:loop_n].copy()
    out_r = wet_r[:loop_n].copy()
    out_l[:tail_len] += wet_l[loop_n:]
    out_r[:tail_len] += wet_r[loop_n:]

    # Warmth polish: gentle high-shelf / soft roll-off above 10.5 kHz so bells are silky, never harsh
    sos_silk = butter(2, 10500.0, btype="low", fs=SR, output="sos")
    out_l = sosfilt(sos_silk, out_l)
    out_r = sosfilt(sos_silk, out_r)

    # Gentle soft limiting & normalization to -1.5 dBFS
    peak = max(np.max(np.abs(out_l)), np.max(np.abs(out_r)), 1e-6)
    target = 0.84
    out_l = np.tanh((out_l / peak) * 1.18) / np.tanh(1.18) * target
    out_r = np.tanh((out_r / peak) * 1.18) / np.tanh(1.18) * target

    # Tiny 8ms cross-edge smoothing to prevent any MP3 frame-boundary click
    fade_n = int(0.008 * SR)
    ramp = np.linspace(0.0, 1.0, fade_n)
    out_l[:fade_n] *= ramp
    out_r[:fade_n] *= ramp
    out_l[-fade_n:] *= ramp[::-1]
    out_r[-fade_n:] *= ramp[::-1]

    return out_l, out_r


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_mp3 = os.path.join(root, "assets", "audio", "bgm_christmas.mp3")
    os.makedirs(os.path.dirname(out_mp3), exist_ok=True)

    print("Synthesizing Christmas BGM medley (Jingle Bells + We Wish You a Merry Christmas)...")
    left, right = build_track()
    dur_s = len(left) / SR
    print(f"Rendered {dur_s:.2f}s stereo @ {SR} Hz")

    interleaved = np.empty((len(left) * 2,), dtype=np.int16)
    interleaved[0::2] = np.clip(left * 32767.0, -32768, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(right * 32767.0, -32768, 32767).astype(np.int16)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = tf.name

    try:
        with wave.open(tmp_wav, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(interleaved.tobytes())

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", tmp_wav,
                "-codec:a", "libmp3lame", "-b:a", "192k",
                "-ar", str(SR),
                out_mp3,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        size_kb = os.path.getsize(out_mp3) / 1024.0
        print(f"Wrote {out_mp3} ({size_kb:.1f} KB)")
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


if __name__ == "__main__":
    main()
