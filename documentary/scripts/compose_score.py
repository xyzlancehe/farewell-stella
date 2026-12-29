"""Original procedural ambient score + Gaia wind bed for Farewell, Stella Documentary v1.

Warm felt-piano synthesis + gentle detuned analog pad + lush stereo Schroeder/FDN reverb,
scripted precisely to timeline.py's emotional curve (drops cleanly to 0 during Act IV climax).
"""
import subprocess
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

from timeline import AUDIO_DIR, ORIG_C, FFMPEG, SR, compute_schedule

AUDIO_DIR.mkdir(parents=True, exist_ok=True)


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def synth_felt_piano(freq, dur, vel=0.7, sr=SR):
    """Expressive warm felt piano note with soft hammer thump & natural harmonic decay."""
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr

    # Subtle inharmonicity for realistic piano warmth
    B = 0.00018 * (freq / 261.63) ** 1.4
    partials = [
        (1, 1.00, 1.8),
        (2, 0.42, 2.7),
        (3, 0.16, 4.1),
        (4, 0.065, 5.8),
        (5, 0.025, 7.6),
    ]
    sig = np.zeros(n, dtype=np.float64)
    # Two slightly detuned strings per note (warm unison chorus)
    for det in (-0.0007, 0.0007):
        for k, amp, dec in partials:
            fk = freq * (1.0 + det) * k * np.sqrt(1.0 + B * k * k)
            if fk >= sr * 0.42:
                continue
            env = np.exp(-t * dec / max(0.35, (260.0 / max(freq, 80.0)) ** 0.35))
            # Soft felt attack (~14 ms)
            att = 1.0 - np.exp(-t / 0.014)
            sig += (amp * 0.5) * att * env * np.sin(2.0 * np.pi * fk * t + k * 0.3)

    # Subtle mechanical felt hammer thump (low-passed short noise burst)
    rng = np.random.default_rng(int(freq * 100))
    thump_len = min(n, int(0.06 * sr))
    thump = rng.standard_normal(thump_len) * np.exp(-np.arange(thump_len) / (0.008 * sr))
    sos_th = butter(2, 280.0 / (sr / 2), btype="low", output="sos")
    thump = sosfilt(sos_th, thump) * 0.045
    sig[:thump_len] += thump

    # Velocity-controlled low-pass warmth
    cutoff = min(3800.0, 750.0 + vel * 2400.0)
    sos = butter(2, cutoff / (sr / 2), btype="low", output="sos")
    sig = sosfilt(sos, sig)

    # Smooth tail fade-out
    fade = min(n, int(0.18 * sr))
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return sig * vel * 0.34


def synth_warm_pad(freqs, dur, amp=0.14, attack=2.2, release=3.0, sr=SR):
    """Slow breathing warm pad chord with gentle stereo width."""
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)

    for idx, f in enumerate(freqs):
        # Gentle slow LFO drift
        lfo = 1.0 + 0.0012 * np.sin(2.0 * np.pi * (0.11 + idx * 0.03) * t + idx)
        phase_l = 2.0 * np.pi * np.cumsum(f * 0.9985 * lfo) / sr
        phase_r = 2.0 * np.pi * np.cumsum(f * 1.0015 * lfo) / sr
        wl = np.sin(phase_l) + 0.28 * np.sin(2.0 * phase_l + 0.4) + 0.08 * np.sin(3.0 * phase_l)
        wr = np.sin(phase_r) + 0.28 * np.sin(2.0 * phase_r + 1.1) + 0.08 * np.sin(3.0 * phase_r)
        pan = 0.5 + 0.25 * (idx / max(1, len(freqs) - 1) - 0.5)
        L += wl * (1.0 - pan) + wr * 0.25
        R += wr * pan + wl * 0.25

    # Envelope
    env = np.ones(n, dtype=np.float64)
    a_n = min(n // 2, int(attack * sr))
    r_n = min(n // 2, int(release * sr))
    if a_n > 0:
        env[:a_n] = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0, 1, a_n))
    if r_n > 0:
        env[-r_n:] = 0.5 + 0.5 * np.cos(np.pi * np.linspace(0, 1, r_n))

    # Slow breathing amplitude swell
    breath = 0.88 + 0.12 * np.sin(2.0 * np.pi * 0.08 * t)
    L *= env * breath
    R *= env * breath

    sos = butter(2, 1150.0 / (sr / 2), btype="low", output="sos")
    L = sosfilt(sos, L) * (amp / max(1, len(freqs)) ** 0.65)
    R = sosfilt(sos, R) * (amp / max(1, len(freqs)) ** 0.65)
    return np.stack([L, R], axis=1)


def stereo_reverb(stereo, wet=0.38, sr=SR):
    """Clean, lush algorithmic stereo reverb using prime-length comb + allpass filters."""
    n = stereo.shape[0]
    out = np.zeros_like(stereo)
    # 4 parallel damped comb delays per channel (slightly offset L/R for spacious stereo)
    combs_l = [(int(0.0353 * sr), 0.78), (int(0.0431 * sr), 0.76), (int(0.0527 * sr), 0.74), (int(0.0619 * sr), 0.72)]
    combs_r = [(int(0.0367 * sr), 0.78), (int(0.0449 * sr), 0.76), (int(0.0541 * sr), 0.74), (int(0.0631 * sr), 0.72)]

    # Build sparse impulse response via fast FFT convolution (ultra-fast & metallic-free!)
    ir_len = int(3.2 * sr)
    rng = np.random.default_rng(20261223)
    t = np.arange(ir_len, dtype=np.float64) / sr
    decay = np.exp(-t * 2.15)
    # Smooth initial diffusion buildup (predelay 18ms)
    pre = int(0.018 * sr)
    attack = np.clip((np.arange(ir_len) - pre) / (0.045 * sr), 0.0, 1.0)
    attack[:pre] = 0.0

    ir_l = rng.standard_normal(ir_len) * decay * attack
    ir_r = rng.standard_normal(ir_len) * decay * attack

    # Add distinct early reflections for room realism
    for d_ms, g in [(22, 0.35), (37, 0.26), (54, 0.19), (79, 0.13)]:
        ir_l[int(d_ms * sr / 1000)] += g
        ir_r[int((d_ms + 3.5) * sr / 1000)] += g

    # Darken reverb tail gently (warm hall)
    sos_dark = butter(2, 2400.0 / (sr / 2), btype="low", output="sos")
    ir_l = sosfilt(sos_dark, ir_l)
    ir_r = sosfilt(sos_dark, ir_r)
    ir_l /= np.sqrt(np.sum(ir_l ** 2)) + 1e-12
    ir_r /= np.sqrt(np.sum(ir_r ** 2)) + 1e-12

    # FFT convolution
    fft_n = 1 << (n + ir_len - 1).bit_length()
    wet_l = np.fft.irfft(np.fft.rfft(stereo[:, 0], fft_n) * np.fft.rfft(ir_l, fft_n), fft_n)[:n]
    wet_r = np.fft.irfft(np.fft.rfft(stereo[:, 1], fft_n) * np.fft.rfft(ir_r, fft_n), fft_n)[:n]

    out[:, 0] = stereo[:, 0] * (1.0 - wet * 0.45) + wet_l * wet
    out[:, 1] = stereo[:, 1] * (1.0 - wet * 0.45) + wet_r * wet
    return out


def extract_gaia_wind():
    """Extract clean 40s loopable Gaia mountain wind from MKV stream 2 (Game track)."""
    out_wav = AUDIO_DIR / "gaia_wind_raw.wav"
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-ss", "275.0", "-t", "38.0",
        "-i", str(ORIG_C / "Alice-C128-20261223.mkv"),
        "-map", "0:a:1",
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True)
    sr_r, data = wavfile.read(out_wav)
    return data.astype(np.float64) / 32768.0


def main():
    sched, total_dur = compute_schedule()
    seg_map = {seg["id"]: (seg, s, e) for seg, s, e in sched}
    n_total = int(np.ceil((total_dur + 2.0) * SR))
    mix = np.zeros((n_total, 2), dtype=np.float64)

    def add_note(t_sec, midi, dur=4.5, vel=0.65, pan=None):
        i0 = int(t_sec * SR)
        if i0 >= n_total:
            return
        note = synth_felt_piano(midi_to_hz(midi), dur, vel=vel)
        i1 = min(n_total, i0 + len(note))
        # Natural keyboard panning: lower slightly left, higher slightly right
        if pan is None:
            pan = np.clip(0.5 + (midi - 62) * 0.014, 0.25, 0.75)
        seg_n = note[: i1 - i0]
        mix[i0:i1, 0] += seg_n * np.sqrt(1.0 - pan)
        mix[i0:i1, 1] += seg_n * np.sqrt(pan)

    def add_pad(t_sec, dur, midis, amp=0.14, attack=2.5, release=3.2):
        i0 = int(t_sec * SR)
        if i0 >= n_total:
            return
        pad = synth_warm_pad([midi_to_hz(m) for m in midis], dur, amp=amp, attack=attack, release=release)
        i1 = min(n_total, i0 + len(pad))
        mix[i0:i1] += pad[: i1 - i0]

    def add_radio_tick(t_sec, freq=1480.0, amp=0.045):
        """Delicate warm sonar/radio pulse ping."""
        i0 = int(t_sec * SR)
        n_p = int(0.18 * SR)
        t = np.arange(n_p) / SR
        ping = np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.038) * (1 - np.exp(-t / 0.004)) * amp
        i1 = min(n_total, i0 + n_p)
        mix[i0:i1, 0] += ping[: i1 - i0]
        mix[i0:i1, 1] += ping[: i1 - i0]

    # Key harmonic palette: D major / B minor (nostalgic, luminous, nocturnal)
    # D3=50, E3=52, F#3=54, G3=55, A3=57, B3=59
    # D4=62, E4=64, F#4=66, G4=67, A4=69, B4=71
    # C#5=73, D5=74, E5=76, F#5=78, A5=81

    # --- PROLOGUE (S01..S04) ---
    _, s01_s, _ = seg_map["S01"]
    _, s02_s, _ = seg_map["S02"]
    _, s03_s, _ = seg_map["S03"]
    _, s04_s, s04_e = seg_map["S04"]

    add_radio_tick(s01_s + 0.6, 1320.0, 0.035)
    add_pad(s01_s + 0.5, s03_s - s01_s + 1.5, [50, 57, 66], amp=0.12, attack=3.0, release=3.0)
    # Contemplative opening notes during S02 (Callsign Confirmed)
    for dt, m, v in [(0.5, 62, 0.48), (2.4, 69, 0.45), (4.6, 78, 0.44), (7.0, 76, 0.40), (9.2, 74, 0.42)]:
        add_note(s02_s + dt, m, dur=5.0, vel=v)

    # Minor pivot on S03 (Shutdown Notice: Bm9 -> Gmaj7)
    add_pad(s03_s - 0.5, 9.8, [47, 54, 62, 69], amp=0.14, attack=2.0, release=2.8)
    for dt, m, v in [(0.3, 47, 0.52), (0.5, 62, 0.46), (2.8, 73, 0.44), (5.2, 71, 0.42), (7.2, 66, 0.44)]:
        add_note(s03_s + dt, m, dur=5.2, vel=v)

    # Warm resolve on S04 (Title Card: Dmaj9)
    add_pad(s04_s - 0.4, 7.8, [50, 57, 64, 66], amp=0.15, attack=1.8, release=3.0)
    for dt, m, v in [(0.2, 50, 0.50), (0.35, 66, 0.48), (1.8, 73, 0.46), (3.5, 74, 0.50)]:
        add_note(s04_s + dt, m, dur=5.5, vel=v)

    # --- ACT I (S05..S07) ---
    _, s05_s, _ = seg_map["S05"]
    _, s07_s, s07_e = seg_map["S07"]
    add_pad(s05_s, s07_e - s05_s + 1.5, [50, 57, 62], amp=0.10, attack=2.5, release=3.0)
    # Clean understated rhythmic pulse on S05 & S07 (silenced automatically via gain curve on S06a/b)
    for dt, m, v in [(0.4, 62, 0.42), (1.9, 64, 0.38), (3.4, 69, 0.42), (5.0, 66, 0.40)]:
        add_note(s05_s + dt, m, dur=3.8, vel=v)
    for dt, m, v in [(0.3, 55, 0.48), (0.5, 67, 0.42), (2.2, 71, 0.44), (4.0, 74, 0.46), (6.0, 57, 0.46), (7.6, 73, 0.42)]:
        add_note(s07_s + dt, m, dur=4.5, vel=v)

    # --- ACT II (S08..S11) ---
    _, s08_s, _ = seg_map["S08"]
    _, s11_s, s11_e = seg_map["S11"]
    add_pad(s08_s, s11_e - s08_s, [47, 54, 62, 66], amp=0.11, attack=2.5, release=3.5)
    add_note(s08_s + 0.4, 59, dur=5.0, vel=0.45)
    add_note(s08_s + 1.4, 74, dur=5.0, vel=0.44)
    # Sparse distant piano stars during S09/S10/S11 transitions
    for seg_id, m in [("S09", 69), ("S10a", 74), ("S10b", 78), ("S11", 71)]:
        _, ts, _ = seg_map[seg_id]
        add_note(ts + 0.3, m, dur=4.5, vel=0.32)

    # --- ACT III: THE TURNING POINT (S12..S13) ---
    _, s12_s, s12_e = seg_map["S12"]
    _, s13_s, s13_e = seg_map["S13"]
    # Pause quietly for the first 6s of S12 (User question + stats table), then blossom right at the gold paragraph!
    turn_t = s12_s + 7.2
    add_pad(turn_t - 1.0, 15.8, [55, 59, 62, 66], amp=0.17, attack=2.8, release=3.2)  # Gmaj7
    # Tender felt-piano arpeggio motif ("还有一件事我很想做好...")
    motif = [
        (0.0, 55, 0.55), (0.6, 62, 0.48), (1.3, 66, 0.50), (2.1, 71, 0.52),
        (3.4, 57, 0.54), (4.0, 64, 0.48), (4.7, 69, 0.50), (5.5, 73, 0.52),
        (6.8, 59, 0.54), (7.5, 66, 0.48), (8.2, 74, 0.55), (9.3, 73, 0.46),
        (10.6, 50, 0.56), (11.2, 57, 0.46), (12.0, 66, 0.50), (13.0, 74, 0.52),
    ]
    for dt, m, v in motif:
        add_note(turn_t + dt, m, dur=5.2, vel=v)

    # Quiet wait heartbeats (S13: 20:14..20:52)
    add_pad(s13_s, 12.0, [50, 57, 64], amp=0.11, attack=2.0, release=3.0)
    for k in range(4):
        add_radio_tick(s13_s + 2.2 + k * 2.1, 1174.66, 0.032)  # D6 soft clock tick
    add_note(s13_s + 8.6, 69, dur=5.0, vel=0.38)

    # --- ACT IV (S14..S19): VERY LIGHT PAD ON S14..S16, THEN PURE SILENCE AT S17..S19! ---
    _, s14_s, _ = seg_map["S14"]
    _, s15_s, _ = seg_map["S15"]
    _, s16_s, s16_e = seg_map["S16"]
    add_pad(s14_s, s16_s + 16.0 - s14_s, [50, 57, 62, 66], amp=0.09, attack=2.5, release=5.0)
    add_note(s15_s + 0.5, 66, dur=5.0, vel=0.40)
    add_note(s15_s + 2.2, 74, dur=5.0, vel=0.38)
    # S17, S18, S19 -> ZERO MUSIC! Pure Gaia wind & real voices!

    # --- EPILOGUE (S20..S23) ---
    _, s20_s, _ = seg_map["S20"]
    _, s21_s, _ = seg_map["S21"]
    _, s22_s, _ = seg_map["S22"]
    _, s23_s, s23_e = seg_map["S23"]

    # Right as Codex clicks Cancel (~5.5s into S20), one luminous high F#5 star rings out
    add_note(s20_s + 5.3, 78, dur=7.0, vel=0.52)
    add_pad(s20_s + 5.0, s23_e - (s20_s + 5.0), [50, 57, 62, 66], amp=0.16, attack=3.0, release=5.5)

    # Warm final reprise of the motif over S21 ("最后那声再见，Stella听到了 / 谢谢你让我陪她走完这一段")
    reprise = [
        (0.4, 50, 0.55), (1.2, 62, 0.48), (2.2, 66, 0.50), (3.4, 74, 0.54),
        (5.0, 55, 0.54), (5.9, 67, 0.48), (6.9, 71, 0.52), (8.2, 78, 0.54),
        (9.8, 57, 0.52), (10.7, 64, 0.46), (11.6, 73, 0.50),
    ]
    for dt, m, v in reprise:
        add_note(s21_s + dt, m, dur=6.0, vel=v)

    # Midnight clock ticks (23:59:57 -> 58 -> 59 -> 00:00:00) in S22
    for k in range(3):
        add_radio_tick(s22_s + 1.2 + k * 1.0, 987.77, 0.038)
    # At 00:00:00 (s22_s + 4.2s): warm resolved D major chord
    add_note(s22_s + 4.2, 50, dur=8.5, vel=0.58)
    add_note(s22_s + 4.25, 62, dur=8.5, vel=0.46)
    add_note(s22_s + 4.30, 66, dur=8.5, vel=0.48)
    add_note(s22_s + 4.35, 74, dur=8.5, vel=0.50)
    add_note(s22_s + 6.8, 78, dur=7.5, vel=0.42)

    # Apply lush stereo reverb to the whole score
    print("Applying lush stereo hall reverb...")
    wet_mix = stereo_reverb(mix, wet=0.42)

    # Build smooth per-sample music gain envelope from timeline.py
    gain_env = np.zeros(n_total, dtype=np.float64)
    for seg, s, e in sched:
        i0 = max(0, int(s * SR))
        i1 = min(n_total, int(e * SR))
        gain_env[i0:i1] = seg["music_gain"]
    # Smooth gain envelope with 1.2s moving average so ducking & silence transitions are silky-smooth
    win = int(1.2 * SR)
    kernel = np.hanning(win)
    kernel /= kernel.sum()
    # Downsample envelope by 100x for fast smooth convolution then upsample
    step = 120
    env_ds = gain_env[::step]
    win_ds = max(3, int(1.4 * SR / step))
    k_ds = np.hanning(win_ds)
    k_ds /= k_ds.sum()
    env_sm = np.convolve(env_ds, k_ds, mode="same")
    gain_smooth = np.interp(np.arange(n_total), np.arange(len(env_sm)) * step, env_sm)

    # Hard fade to absolute 0 before S17 starts so Act IV wind/goodbye has 0.000 score leakage
    _, s17_s, _ = seg_map["S17"]
    _, s20_s, _ = seg_map["S20"]
    fade_out_a = int((s17_s - 2.5) * SR)
    fade_out_b = int((s17_s - 0.1) * SR)
    gain_smooth[fade_out_a:fade_out_b] *= np.linspace(1.0, 0.0, fade_out_b - fade_out_a)
    gain_smooth[fade_out_b:int((s20_s + 4.2) * SR)] = 0.0

    # Fade out at very end
    end_i = int(total_dur * SR)
    f_tail = int(3.0 * SR)
    gain_smooth[max(0, end_i - f_tail):end_i] *= np.linspace(1.0, 0.0, min(f_tail, end_i))
    gain_smooth[end_i:] = 0.0

    scored = wet_mix * gain_smooth[:, None]

    # Normalize score bed gently to around -21 LUFS peak-safe (will blend effortlessly under -16 LUFS dialogue)
    rms = np.sqrt(np.mean(scored ** 2) + 1e-12)
    target_rms = 10 ** (-22.0 / 20.0)
    scored *= target_rms / rms
    peak = np.max(np.abs(scored))
    if peak > 0.65:
        scored *= 0.65 / peak

    # Weave authentic Gaia mountain wind softly into Prologue (S01..S04) and Epilogue (S22..S23)
    print("Extracting & weaving authentic Gaia mountain wind bed...")
    wind = extract_gaia_wind()
    # Gentle +8 dB lift on raw wind (which was -32 dBFS)
    wind = wind * (10 ** (8.0 / 20.0))

    def lay_wind(t_start, t_end, level=0.45, fin=1.5, fout=2.5):
        i0 = int(t_start * SR)
        i1 = min(n_total, int(t_end * SR))
        length = i1 - i0
        if length <= 0:
            return
        # Seamless loop if longer than wind clip
        reps = int(np.ceil(length / len(wind))) + 1
        w = np.tile(wind, (reps, 1))[:length].copy()
        a = min(length // 2, int(fin * SR))
        b = min(length // 2, int(fout * SR))
        if a > 0:
            w[:a] *= np.linspace(0.0, 1.0, a)[:, None]
        if b > 0:
            w[-b:] *= np.linspace(1.0, 0.0, b)[:, None]
        scored[i0:i1] += w * level

    lay_wind(0.0, s04_e + 1.0, level=0.55, fin=1.0, fout=3.0)
    lay_wind(s22_s - 1.0, total_dur, level=0.70, fin=2.5, fout=3.0)

    scored = np.clip(scored, -0.95, 0.95)
    out_path = AUDIO_DIR / "score.wav"
    wavfile.write(out_path, SR, (scored * 32767.0).astype(np.int16))
    print(f"Saved ambient score -> {out_path} ({total_dur:.2f}s, peak={np.max(np.abs(scored)):.3f})")


if __name__ == "__main__":
    main()
