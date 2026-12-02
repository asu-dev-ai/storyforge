"""
storyforge audio_score.py — synthesized music bed + SFX synth.

No downloads. All sounds generated from numpy oscillators and noise.
Writes a mono WAV at 48 kHz that mix_master.sh then ducks under the
voice track and loudnorms to -14 LUFS.

Usage:
    python3 audio_score.py <cues.json> <out.wav>

cues.json shape:
{
  "duration_s": 118.0,
  "bpm": 104,
  "key": "Am",                          // A minor; also 'Dm', 'Em', 'Gm'
  "progression": [["Am","F","Dm","E"]], // optional override
  "cuts_to_silence": [[42.5, 44.0]],    // low boom + mute for chapter cards
  "stings":   [93.2],                   // vibes+pluck chord on polaroid flash
  "whips":    [12.3, 28.1, 71.4],       // whoosh on camera whips
  "pops":     [[8.0, 340], [11.7, 420]],// (time, base_freq_hz) for pop-ins
  "thuds":    [53.5, 68.0],             // stamp slams
  "shots":    [69.2],                   // impact beats
  "ticks":    [[14.0, 20]],             // (start, count) ticking counter
  "paper":    [8.1, 29.3],              // paper rustle
  "steps":    [[45.6, 4]],              // (start, n_steps) walking footsteps
  "dings":    [16.4],                   // high ding on a sparkle
  "scribbles":[[92.0, 0.42]],           // (start, dur) marker-scribble
  "shutters": [92.0],                   // camera shutter on polaroid moment
  "engines":  [[65.0, 69.0]]            // vehicle putter range
}
"""
from __future__ import annotations
import sys, json, math
import numpy as np
import soundfile as sf

try:
    from scipy.signal import butter, lfilter
except ImportError:
    print("scipy is required. pip install scipy", file=sys.stderr)
    raise


SR = 48000
rng = np.random.default_rng(31)


# ---- DSP helpers ----------------------------------------------------------

def butter_lp(x, fc, order=2):
    b, a = butter(order, fc / (SR / 2), 'low')
    return lfilter(b, a, x)


def butter_hp(x, fc, order=2):
    b, a = butter(order, fc / (SR / 2), 'high')
    return lfilter(b, a, x)


def butter_bp(x, f1, f2, order=2):
    b, a = butter(order, [f1 / (SR / 2), f2 / (SR / 2)], 'band')
    return lfilter(b, a, x)


def midi_hz(n: int) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


# ---- instrument synths (fresh names + implementations) --------------------

def pluck_note(freq: float, dur: float = 0.34, amp: float = 0.5,
               decay: float = 10.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-t * decay) * (1 - np.exp(-t * 500))
    harm = (np.sin(2 * np.pi * freq * t)
            + 0.5 * np.sin(4 * np.pi * freq * t)
            + 0.22 * np.sin(6 * np.pi * freq * t)
            + 0.1 * np.sin(8 * np.pi * freq * t))
    return amp * env * harm


def walking_bass(freq: float, dur: float = 0.42,
                 amp: float = 0.6) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-t * 6) * (1 - np.exp(-t * 300))
    core = (np.sin(2 * np.pi * freq * t)
            + 0.6 * np.sin(4 * np.pi * freq * t)
            + 0.25 * np.sin(6 * np.pi * freq * t))
    return amp * env * butter_lp(core, 900)


def vibes_note(freq: float, dur: float = 0.9,
               amp: float = 0.2) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-t * 4.5) * (1 - np.exp(-t * 900))
    tone = (np.sin(2 * np.pi * freq * t)
            + 0.3 * np.sin(8 * np.pi * freq * t) * np.exp(-t * 14))
    tremolo = 1 + 0.25 * np.sin(2 * np.pi * 5.5 * t)
    return amp * env * tone * tremolo


def accordion_chord(freqs: list, dur: float, amp: float = 0.05) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for detune in (-1.8, 0, 2.1):
            freq = f + detune
            ph = (freq * t) % 1
            out += (2 * ph - 1) + 0.5 * np.sign(np.sin(2 * np.pi * freq * t))
    out = butter_bp(out, 300, 3200)
    env = (np.minimum(1, t / 0.12)
           * np.minimum(1, (dur - t) / 0.2)
           * (1 + 0.12 * np.sin(2 * np.pi * 5 * t)))
    return amp * out * env / max(len(freqs), 1)


def brush_hit(amp: float = 0.06, dur: float = 0.07) -> np.ndarray:
    n = int(dur * SR)
    return amp * butter_hp(rng.standard_normal(n), 5500) * np.exp(
        -np.arange(n) / SR * 55)


def kick(amp: float = 0.4) -> np.ndarray:
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    return amp * np.sin(2 * np.pi * (48 + 70 * np.exp(-t * 34)) * t) * np.exp(
        -t * 15)


def drone(freqs: list, dur: float, amp: float = 0.16) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = sum(np.sin(2 * np.pi * f * t) for f in freqs)
    out = butter_lp(out, 500)
    fade = np.minimum(1, t / 0.3) * np.minimum(1, (dur - t) / 0.3)
    return amp * out * fade / max(len(freqs), 1) * 1.5


# ---- SFX synths -----------------------------------------------------------

def whoosh(dur: float = 0.5) -> np.ndarray:
    n = int(dur * SR)
    x = rng.standard_normal(n)
    out = np.zeros(n)
    seg = 600
    for i in range(0, n, seg):
        u = i / n
        fc = 350 + 5200 * math.sin(math.pi * u) ** 1.3
        chunk = x[i:i + seg]
        y = butter_bp(chunk, max(fc * 0.55, 120), min(fc * 1.6, 16000))
        out[i:i + len(y)] = y
    env = np.sin(np.pi * np.arange(n) / n) ** 2 * 1.3
    return out * env


def pop(freq: float = 340) -> np.ndarray:
    n = int(0.13 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * (freq + 900 * np.exp(-t * 42)) * t)
            * np.exp(-t * 34) * 0.6)


def thud(big: bool = False) -> np.ndarray:
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    out = (np.sin(2 * np.pi * (42 + 95 * np.exp(-t * 26)) * t)
           * np.exp(-t * 8)
           + butter_lp(rng.standard_normal(n), 2800) * np.exp(-t * 38) * 0.7)
    if big:
        out += butter_hp(rng.standard_normal(n), 3500) * np.exp(-t * 7) * 0.22
    return out * 0.9


def shot_crack() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    return (rng.standard_normal(n) * np.exp(-t * 9)
            + 0.8 * np.sin(2 * np.pi * 55 * t) * np.exp(-t * 4))


def tick() -> np.ndarray:
    n = int(0.016 * SR)
    return butter_hp(rng.standard_normal(n), 2800) * np.exp(
        -np.arange(n) / SR * 280) * 0.5


def footstep() -> np.ndarray:
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    return (butter_lp(rng.standard_normal(n), 1400) * np.exp(-t * 60) * 0.8
            + np.sin(2 * np.pi * 150 * t) * np.exp(-t * 50) * 0.5)


def paper_rustle() -> np.ndarray:
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    env = np.sin(np.pi * t / 0.35) ** 2
    return butter_bp(rng.standard_normal(n), 900, 7000) * env * 0.35


def shutter_click() -> np.ndarray:
    out = np.zeros(int(0.45 * SR))
    a = tick() * 2.2
    out[:len(a)] += a
    k = int(0.07 * SR)
    out[k:k + len(a)] += a
    n = len(out)
    t = np.arange(n) / SR
    out += butter_hp(rng.standard_normal(n), 6000) * np.exp(-t * 12) * 0.12
    return out


def marker_scribble(dur: float = 0.42) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = (0.5 + 0.5 * np.sin(2 * np.pi * 13 * t))
    return butter_bp(rng.standard_normal(n), 1400, 5200) * env * 0.26


def ding() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    tone = (np.sin(2 * np.pi * 2637 * t)
            + 0.5 * np.sin(2 * np.pi * 3951 * t))
    return tone * np.exp(-t * 7) * 0.25


def low_boom() -> np.ndarray:
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 36 * t) * np.exp(-t * 2.4) * 0.8
            + butter_lp(rng.standard_normal(n), 180) * np.exp(-t * 3) * 0.4)


def engine_putter(dur: float) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 38 * t)
            * (np.sin(2 * np.pi * 9 * t) > 0).astype(np.float32) * 0.12)


# ---- compose music bed ----------------------------------------------------

# A minor progression chords: (root_midi, [chord_tones])
PROGRESSIONS = {
    "Am": [(45, [57, 60, 64]), (41, [53, 57, 60]),
           (38, [50, 53, 57]), (40, [52, 56, 59])],
    "Dm": [(50, [62, 65, 69]), (46, [58, 62, 65]),
           (43, [55, 58, 62]), (45, [57, 60, 64])],
}

WALK_PATTERNS = [
    [0, 3, 7, 3],
    [0, 4, 7, 4],
    [0, 3, 7, 10],
    [0, 4, 7, 11],
]

MOTIFS = [
    [76, None, 75, 76, None, 72, None, None],
    [None, 69, None, 72, 71, None, 69, None],
    [77, None, 76, 74, None, 72, None, 74],
    [None, 71, 72, None, 76, None, 80, None],
]


def place(buf: np.ndarray, x: np.ndarray, at: float,
          gain: float = 1.0):
    i = int(at * SR)
    if i < 0 or i >= len(buf):
        return
    j = min(i + len(x), len(buf))
    buf[i:j] += gain * x[:j - i]


def build_music(duration_s: float, bpm: int, progression: str = "Am",
                silence_ranges: list = None) -> np.ndarray:
    beat = 60.0 / bpm
    bar = 4 * beat
    e8 = beat / 2
    chords = PROGRESSIONS.get(progression, PROGRESSIONS["Am"])
    n = int(duration_s * SR) + SR
    music = np.zeros(n)
    bars_total = int(duration_s / bar) + 2
    for bi in range(bars_total):
        t = bi * bar
        if t >= duration_s:
            break
        root, chord = chords[bi % len(chords)]
        # skip bars that overlap a silence range
        skip = False
        for s_start, s_end in (silence_ranges or []):
            if t + bar / 2 > s_start and t < s_end:
                skip = True; break
        if skip:
            continue
        # accordion chord sustain
        place(music, accordion_chord(
            [midi_hz(n) for n in chord], bar * 0.98, 0.05), t)
        # walking bass
        for i, off in enumerate(WALK_PATTERNS[bi % len(WALK_PATTERNS)]):
            note = root - 12 + off + 12
            place(music, walking_bass(midi_hz(note), beat * 0.95, 0.55),
                  t + i * beat)
        # plucked off-beat chords
        for i in (1, 3):
            place(music,
                  pluck_note(midi_hz(chord[0] + 12), 0.2, 0.18)
                  + pluck_note(midi_hz(chord[1] + 12), 0.2, 0.18)
                  + pluck_note(midi_hz(chord[2] + 12), 0.2, 0.18),
                  t + i * beat)
        # vibes motif every other bar
        for i, note in enumerate(MOTIFS[bi % len(MOTIFS)]):
            if note is not None:
                place(music, vibes_note(midi_hz(note), 0.8, 0.15),
                      t + i * e8)
        # brushed hats
        for i in range(8):
            place(music, brush_hit(0.07 if i % 2 == 0 else 0.04),
                  t + i * e8 + (0.03 if i % 2 else 0))
        # soft kick on 1 and 3
        for i in (0, 2):
            place(music, kick(0.32), t + i * beat)
    return music[:int(duration_s * SR)]


# ---- main -----------------------------------------------------------------

def synthesize(cues: dict, out_path: str):
    duration = float(cues["duration_s"])
    n = int(duration * SR)

    # Music bed
    silence_ranges = cues.get("cuts_to_silence", [])
    music = build_music(duration,
                        bpm=int(cues.get("bpm", 104)),
                        progression=cues.get("key", "Am"),
                        silence_ranges=silence_ranges)

    # fade-in guard
    fade_in = np.minimum(1.0, np.arange(len(music)) / SR / 0.25)
    music *= fade_in

    # Silence cuts (hard mute + low boom at entry)
    sil_mask = np.ones(len(music))
    for s_start, s_end in silence_ranges:
        i0 = int(s_start * SR)
        i1 = min(len(music), int(s_end * SR))
        if i1 > i0:
            sil_mask[i0:i1] = 0
            # low boom right at the start
            place(music, low_boom(), s_start, 0.8)
    music *= sil_mask

    # Stings on polaroid flashes
    for tp in cues.get("stings", []):
        for note, amp in [(45, 0.22), (57, 0.25), (64, 0.25),
                          (68, 0.18), (72, 0.18)]:
            place(music,
                  vibes_note(midi_hz(note), 1.6, amp)
                  + pluck_note(midi_hz(note), 1.6, amp * 0.9, 4),
                  tp, 1.0)

    # Drone under chapter cards (fills the silence hole)
    for s_start, s_end in silence_ranges:
        dur = s_end - s_start
        if dur > 0.2:
            d = drone([55, 110.4, 164.8], dur, 0.16)
            place(music, d, s_start)

    # SFX bus
    sfx = np.zeros(n)

    for tp in cues.get("whips", []):
        place(sfx, whoosh(0.5), max(0, tp - 0.3), 0.5)

    for tp, freq in cues.get("pops", []):
        place(sfx, pop(freq), tp, 0.7)

    for tp in cues.get("thuds", []):
        place(sfx, thud(True), tp, 0.55)

    for tp in cues.get("shots", []):
        place(sfx, shot_crack(), tp, 0.55)

    for tp, count in cues.get("ticks", []):
        for i in range(int(count)):
            place(sfx, tick(), tp + i * 0.055, 0.55)

    for tp in cues.get("paper", []):
        place(sfx, paper_rustle(), tp, 0.6)

    for tp, n_steps in cues.get("steps", []):
        for i in range(int(n_steps)):
            place(sfx, footstep(), tp + i * 0.285, 0.55)

    for tp in cues.get("dings", []):
        place(sfx, ding(), tp, 0.65)

    for tp, dur in cues.get("scribbles", []):
        place(sfx, marker_scribble(dur), tp, 0.55)

    for tp in cues.get("shutters", []):
        place(sfx, shutter_click(), tp, 1.0)

    for s, e in cues.get("engines", []):
        place(sfx, engine_putter(e - s), s, 1.0)

    # faint room tone
    tone = butter_lp(rng.standard_normal(n), 400) * 0.004
    sfx += tone

    # Mix (bed + sfx only — voice is mixed in mix_master.sh)
    mix = music * 0.36 + sfx * 0.5
    peak = np.abs(mix).max()
    if peak > 0:
        mix = np.tanh(mix * 1.15) / np.tanh(1.15)

    # write
    sf.write(out_path, mix.astype(np.float32), SR)
    print(f"[storyforge] wrote {out_path} — {duration:.1f}s @ {SR} Hz mono, "
          f"peak {np.abs(mix).max():.3f}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: audio_score.py <cues.json> <out.wav>", file=sys.stderr)
        sys.exit(2)
    cues = json.load(open(sys.argv[1]))
    synthesize(cues, sys.argv[2])
