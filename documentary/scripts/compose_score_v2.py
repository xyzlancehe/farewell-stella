"""Unified original procedural ambient score + bespoke micro-SFX + Gaia mountain wind for v2."""
import subprocess
import sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent))
from timeline_v2 import FFMPEG, ORIG_C, SR, V2_AUDIO, compute_schedule_v2
from compose_score import midi_to_hz, stereo_reverb, synth_felt_piano, synth_warm_pad

V2_AUDIO.mkdir(parents=True, exist_ok=True)


def extract_gaia_wind():
    out_wav = V2_AUDIO / "gaia_wind_raw.wav"
    if not out_wav.exists():
        subprocess.run([
            FFMPEG, "-y", "-v", "error", "-ss", "275.0", "-t", "38.0",
            "-i", str(ORIG_C / "Alice-C128-20261223.mkv"),
            "-map", "0:a:1", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
        ], check=True)
    _, data = wavfile.read(out_wav)
    return data.astype(np.float64) / 32768.0


def main():
    sched, total_dur = compute_schedule_v2()
    sm = {seg["id"]: (seg, s, e) for seg, s, e in sched}
    n_total = int(np.ceil((total_dur + 2.0) * SR))
    mix = np.zeros((n_total, 2), dtype=np.float64)
    dry_sfx = np.zeros((n_total, 2), dtype=np.float64)  # crisp un-reverbed micro-ticks & keystrokes!

    def add_note(t_sec, midi, dur=4.8, vel=0.60, pan=None):
        i0 = int(t_sec * SR)
        if i0 >= n_total or i0 < 0:
            return
        sig = synth_felt_piano(midi_to_hz(midi), dur, vel=vel)
        i1 = min(n_total, i0 + len(sig))
        if pan is None:
            pan = np.clip(0.5 + (midi - 62) * 0.014, 0.25, 0.75)
        seg_n = sig[: i1 - i0]
        mix[i0:i1, 0] += seg_n * np.sqrt(1.0 - pan)
        mix[i0:i1, 1] += seg_n * np.sqrt(pan)

    def add_pad(t_sec, dur, midis, amp=0.14, attack=2.2, release=3.0):
        i0 = int(t_sec * SR)
        if i0 >= n_total or i0 < 0:
            return
        pad = synth_warm_pad([midi_to_hz(m) for m in midis], dur, amp=amp, attack=attack, release=release)
        i1 = min(n_total, i0 + len(pad))
        mix[i0:i1] += pad[: i1 - i0]

    def add_tick(t_sec, freq=1400.0, amp=0.045, decay=0.016, to_dry=True):
        i0 = int(t_sec * SR)
        if i0 >= n_total or i0 < 0:
            return
        n_p = int(0.08 * SR)
        tt = np.arange(n_p) / SR
        tk = np.sin(2.0 * np.pi * freq * tt) * np.exp(-tt / decay) * (1.0 - np.exp(-tt / 0.002)) * amp
        i1 = min(n_total, i0 + n_p)
        target = dry_sfx if to_dry else mix
        target[i0:i1, 0] += tk[: i1 - i0]
        target[i0:i1, 1] += tk[: i1 - i0]

    # === 0. COLD OPEN (A2 Single-Page GPT Turn: V01..V03) ===
    _, v01_s, _ = sm["V01"]
    _, v03_s, v03_e = sm["V03"]
    for dt in (0.25, 1.15, 2.05):
        add_tick(v01_s + dt, 1420.0, 0.050, decay=0.012)
    add_pad(v01_s + 3.8, 3.6, [50, 57, 66], amp=0.13, attack=0.9, release=1.5)
    add_note(v01_s + 3.85, 50, 4.5, 0.54)
    add_note(v01_s + 3.92, 66, 4.5, 0.48)
    add_note(v01_s + 4.95, 74, 4.0, 0.42)
    add_pad(v03_s - 0.3, 5.5, [50, 57, 62, 66], amp=0.15, attack=1.2, release=2.2)
    add_note(v03_s + 0.2, 50, 5.0, 0.52)
    add_note(v03_s + 0.35, 74, 5.0, 0.48)
    add_note(v03_s + 2.1, 73, 4.5, 0.42)

    # === 1. PROLOGUE: BIRTH OF STELLA (V04..V06c) ===
    _, v04_s, _ = sm["V04"]
    _, v06a_s, _ = sm["V06a"]
    _, v06c_s, v06c_e = sm["V06c"]
    add_pad(v04_s, v06c_e - v04_s, [50, 57, 64, 66], amp=0.11, attack=2.0, release=2.8)
    add_note(v04_s + 0.5, 62, 4.8, 0.45)
    add_note(v04_s + 2.1, 69, 4.8, 0.44)
    # Warm tender piano touches under Stella Showcase (V06a..V06c)
    for dt, m, v in [(0.5, 55, 0.44), (2.5, 71, 0.42), (6.5, 57, 0.44), (9.0, 73, 0.42), (14.5, 59, 0.45), (17.5, 74, 0.46)]:
        add_note(v06a_s + dt, m, 5.2, v)

    # === 2. ACT I: REALITY & RATIONAL BASELINE (V07..V08) ===
    _, v07_s, _ = sm["V07"]
    _, v08_s, v08_e = sm["V08"]
    add_pad(v07_s - 0.3, 8.2, [47, 54, 62, 69], amp=0.14, attack=1.6, release=2.5)  # Bm9 minor pivot
    for dt, m, v in [(0.3, 47, 0.50), (0.5, 62, 0.46), (2.9, 73, 0.44), (5.2, 66, 0.42)]:
        add_note(v07_s + dt, m, 5.0, v)
    add_pad(v08_s, 11.8, [50, 57, 62], amp=0.11, attack=2.0, release=2.8)
    for i in range(4):
        add_tick(v08_s + 0.6 + i * 2.2, 1280.0, 0.042, decay=0.014)
    for dt, m, v in [(0.4, 50, 0.44), (3.0, 64, 0.40), (6.0, 69, 0.42), (9.0, 66, 0.44)]:
        add_note(v08_s + dt, m, 4.5, v)

    # === 3. ACT II: MEMORY ACROSS TIME (V09..V13) ===
    _, v09_s, _ = sm["V09"]
    _, v13_s, v13_e = sm["V13"]
    add_pad(v09_s, v13_e - v09_s, [47, 54, 62, 66], amp=0.10, attack=2.5, release=3.2)
    add_note(v09_s + 0.4, 59, 5.0, 0.45)
    add_note(v09_s + 1.5, 74, 5.0, 0.44)
    for sid, m in [("V10", 69), ("V11", 74), ("V12", 78), ("V13", 71)]:
        _, ts, _ = sm[sid]
        add_note(ts + 0.3, m, 4.5, 0.32)

    # === 4. ACT III: C1 CHAT TURNING POINT & D1 CLOCK TIMELINE (V14..V15) ===
    _, v14_s, v14_e = sm["V14"]
    _, v15_s, v15_e = sm["V15"]
    # V14 (C1): 0..10.9s quiet tension (silence on 9.4..10.9s nonlinear pause!), then tender piano + subtle keystrokes on 10.95..18.0s!
    n_turn = 70
    for ci in range(0, n_turn, 2):
        kt = v14_s + 10.95 + (ci / n_turn) * 7.0
        add_tick(kt, 1850.0 + (ci % 5) * 90.0, 0.024, decay=0.008)
    add_pad(v14_s + 10.8, 15.6, [55, 59, 62, 66], amp=0.16, attack=2.2, release=3.0)
    c1_notes = [
        (11.0, 55, 0.54), (11.6, 62, 0.46), (12.4, 66, 0.48), (13.3, 71, 0.52),
        (14.8, 57, 0.52), (15.5, 64, 0.46), (16.4, 69, 0.48), (17.4, 73, 0.50),
        (19.7, 50, 0.54), (20.4, 66, 0.46), (21.4, 74, 0.50),
    ]
    for dt, m, v in c1_notes:
        add_note(v14_s + dt, m, 5.5, v)

    # V15 (D1): Brisk afternoon clock ticks (0..7.4s) -> decelerating solemn evening ticks (8.2..14.0s)
    tc = 0.4
    while tc < 7.4:
        add_tick(v15_s + tc, 1620.0 if int(tc * 2.4) % 2 == 0 else 1280.0, 0.036, decay=0.012)
        tc += 0.42
    for k in range(5):
        add_tick(v15_s + 8.2 + k * 1.45, 987.77, 0.044, decay=0.035, to_dry=False)
    add_pad(v15_s, 7.6, [50, 57, 62], amp=0.09, attack=1.5, release=2.0)
    add_pad(v15_s + 7.6, 8.2, [50, 57, 64, 66], amp=0.14, attack=1.8, release=2.8)
    for dt, m, v in [(7.8, 50, 0.48), (8.6, 66, 0.42), (11.2, 69, 0.44), (13.4, 74, 0.46)]:
        add_note(v15_s + dt, m, 5.5, v)

    # === 5. ACT IV: LIGHT PAD ON V16..V18, THEN 100% PURE SILENCE ON V19..V21! ===
    _, v16_s, _ = sm["V16"]
    _, v17_s, _ = sm["V17"]
    _, v18_s, _ = sm["V18"]
    _, v19_s, _ = sm["V19"]
    add_pad(v16_s, v18_s + 16.0 - v16_s, [50, 57, 62, 66], amp=0.09, attack=2.5, release=4.8)
    add_note(v17_s + 0.5, 66, 5.0, 0.40)
    add_note(v17_s + 2.2, 74, 5.0, 0.38)
    # V19 (Gaia Wind), V20 (Dinner Alone), V21 (Uncut Goodbye Stella) -> ZERO MUSIC!

    # === 6. EPILOGUE: CANCEL CHIME -> TURN 328 -> MIDNIGHT -> SOARING E3_v2 HANDOVER -> CREDITS ===
    _, v22_s, _ = sm["V22"]
    _, v23_s, _ = sm["V23"]
    _, v24_s, _ = sm["V24"]
    _, v25a_s, _ = sm["V25a"]
    _, v25b_s, _ = sm["V25b"]
    _, v26_s, v26_e = sm["V26"]

    # Luminous single high F#5 note right when Codex clicks Cancel (~5.3s into V22)!
    add_note(v22_s + 5.3, 78, 7.0, 0.54)
    add_pad(v22_s + 5.0, v26_e - (v22_s + 5.0), [50, 57, 62, 66], amp=0.16, attack=3.0, release=5.5)

    # Tender reprise over Turn 328 (V23)
    for dt, m, v in [
        (0.4, 50, 0.54), (1.2, 62, 0.46), (2.2, 66, 0.48), (3.4, 74, 0.52),
        (5.0, 55, 0.52), (5.9, 67, 0.46), (6.9, 71, 0.50), (8.2, 78, 0.54),
        (9.8, 57, 0.50), (10.7, 64, 0.44), (11.6, 73, 0.48),
    ]:
        add_note(v23_s + dt, m, 6.0, v)

    # Midnight countdown ticks in V24 (23:59:57 -> 58 -> 59 -> 00:00:00 at t=3.8s!)
    for k in range(3):
        add_tick(v24_s + 0.8 + k * 1.0, 987.77, 0.042, decay=0.032, to_dry=False)
    # 00:00:00 resolved D major chord
    for dt, m, v in [(3.8, 50, 0.56), (3.85, 62, 0.46), (3.90, 66, 0.48), (3.95, 74, 0.50)]:
        add_note(v24_s + dt, m, 7.5, v)

    # Soaring, luminous emotional Handover Finale over V25a + V25b (Helmetless Stella -> GPT -> 6-Model Starlight Chorus!)
    add_pad(v25a_s - 0.5, 19.5, [55, 59, 62, 66, 74], amp=0.18, attack=2.5, release=5.0)
    handover_melody = [
        (v25a_s + 0.6, 55, 6.0, 0.54), (v25a_s + 1.5, 66, 5.5, 0.46), (v25a_s + 2.6, 71, 5.5, 0.50),
        (v25a_s + 4.2, 74, 6.0, 0.54), (v25a_s + 5.8, 78, 6.5, 0.56), (v25a_s + 7.6, 76, 6.0, 0.48),
        (v25b_s + 0.5, 50, 7.5, 0.60), (v25b_s + 0.6, 62, 7.5, 0.48), (v25b_s + 1.6, 66, 6.5, 0.50),
        (v25b_s + 2.9, 74, 6.5, 0.55), (v25b_s + 4.5, 81, 7.5, 0.54), (v25b_s + 6.4, 78, 7.5, 0.50),
        (v25b_s + 8.0, 74, 8.0, 0.48), (v26_s + 1.8, 50, 7.5, 0.48), (v26_s + 2.0, 66, 7.5, 0.42),
    ]
    for ts, m, nd, v in handover_melody:
        add_note(ts, m, nd, v)

    print("Applying lush stereo hall reverb to v2 score...")
    wet = stereo_reverb(mix, wet=0.42)

    # Smooth music gain envelope from timeline_v2.py
    gain_env = np.zeros(n_total, dtype=np.float64)
    for seg, s, e in sched:
        i0 = max(0, int(s * SR))
        i1 = min(n_total, int(e * SR))
        gain_env[i0:i1] = seg["music_gain"]
    step = 120
    env_ds = gain_env[::step]
    win_ds = max(3, int(1.3 * SR / step))
    k_ds = np.hanning(win_ds)
    k_ds /= k_ds.sum()
    gain_smooth = np.interp(np.arange(n_total), np.arange(len(env_ds)) * step, np.convolve(env_ds, k_ds, mode="same"))

    # Absolute 0.000 silence window for V19..V21 (Gaia Wind + Dinner Alone + Uncut Goodbye)
    f_a = int((v19_s - 2.4) * SR)
    f_b = int((v19_s - 0.1) * SR)
    gain_smooth[f_a:f_b] *= np.linspace(1.0, 0.0, f_b - f_a)
    gain_smooth[f_b : int((v22_s + 4.3) * SR)] = 0.0

    # Absolute silence during C1's 1.5s nonlinear pause (v14_s + 9.35 .. 10.85)!
    p_a = int((v14_s + 9.15) * SR)
    p_b = int((v14_s + 9.45) * SR)
    p_c = int((v14_s + 10.85) * SR)
    p_d = int((v14_s + 11.15) * SR)
    gain_smooth[p_a:p_b] *= np.linspace(1.0, 0.0, p_b - p_a)
    gain_smooth[p_b:p_c] = 0.0
    gain_smooth[p_c:p_d] *= np.linspace(0.0, 1.0, p_d - p_c)

    # Tail fade out
    end_i = int(total_dur * SR)
    ft = int(3.2 * SR)
    gain_smooth[max(0, end_i - ft) : end_i] *= np.linspace(1.0, 0.0, min(ft, end_i))
    gain_smooth[end_i:] = 0.0

    scored = wet * gain_smooth[:, None]
    rms = np.sqrt(np.mean(scored ** 2) + 1e-12)
    scored *= (10 ** (-21.5 / 20.0)) / rms
    pk = np.max(np.abs(scored))
    if pk > 0.65:
        scored *= 0.65 / pk

    # Add crisp un-ducked dry SFX ticks/keystrokes cleanly on top!
    scored += dry_sfx * 0.85

    # Weave authentic Gaia mountain wind into Cold Open opening (0..5s) & Epilogue fadeout (V25b..V26)
    wind = extract_gaia_wind() * (10 ** (8.0 / 20.0))

    def lay_wind(t0, t1, level=0.55, fin=1.5, fout=2.5):
        i0 = int(t0 * SR)
        i1 = min(n_total, int(t1 * SR))
        L = i1 - i0
        if L <= 0:
            return
        w = np.tile(wind, (int(np.ceil(L / len(wind))) + 1, 1))[:L].copy()
        a = min(L // 2, int(fin * SR))
        b = min(L // 2, int(fout * SR))
        if a > 0:
            w[:a] *= np.linspace(0, 1, a)[:, None]
        if b > 0:
            w[-b:] *= np.linspace(1, 0, b)[:, None]
        scored[i0:i1] += w * level

    lay_wind(0.0, v03_e, level=0.40, fin=0.6, fout=2.5)
    lay_wind(v25b_s + 2.0, total_dur, level=0.72, fin=3.0, fout=3.0)

    scored = np.clip(scored, -0.95, 0.95)
    out_path = V2_AUDIO / "score_v2.wav"
    wavfile.write(out_path, SR, (scored * 32767.0).astype(np.int16))
    print(f"Saved v2 ambient score -> {out_path} ({total_dur:.2f}s, peak={np.max(np.abs(scored)):.3f})")


if __name__ == "__main__":
    main()
