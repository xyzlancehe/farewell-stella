"""Assemble & master Farewell-Stella-Documentary-v2.mp4 (1920x1080 30fps, zero A/V drift)."""
import subprocess
import sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent))
from timeline_v2 import (
    FFMPEG, FFPROBE, FPS, H, OUT_DIR, SR, V1_RENDERS, V2_AUDIO, V2_RENDERS, W, compute_schedule_v2,
)

OUT_DIR.mkdir(parents=True, exist_ok=True)
PREP_V2 = V2_RENDERS / "prep"
PREP_V2.mkdir(parents=True, exist_ok=True)
OV_V2 = V2_RENDERS / "overlays"
V1_WIND_OV = V1_RENDERS / "overlays" / "S17_wind_overlay.png"


def run(cmd, label=""):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"{label} failed:\n{res.stderr[-1500:]}")


def prepare_video_v2(seg):
    sid = seg["id"]
    kind = seg["kind"]
    out_v = PREP_V2 / f"{sid}_v.mp4"

    if kind == "proc_v2":
        return V2_RENDERS / f"{sid}.mp4"

    if kind == "reuse_video":
        # Strip any prototype audio cleanly so master score_v2.wav owns the continuous soundtrack!
        run([
            FFMPEG, "-y", "-v", "error",
            "-i", seg["reuse_path"],
            "-t", f"{seg['dur']:.3f}",
            "-an", "-c:v", "copy",
            str(out_v),
        ], f"reuse {sid}")
        print(f"  [reuse-vid] {sid} <- {Path(seg['reuse_path']).name}")
        return out_v

    if kind == "old2025_archival":
        # Pixel-exact crop of the 2544x1590 (16:10) game window at (640, 226) from 4K 60fps MKV -> ZERO wallpaper!
        ov_png = OV_V2 / f"{sid}_overlay.png"
        fc = (
            f"[0:v]crop=2544:1590:640:226,scale=1520:950:flags=lanczos,"
            f"pad={W}:{H}:200:62:color=#080f16,fps={FPS},format=yuv420p[bg];"
            f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
        )
        run([
            FFMPEG, "-y", "-v", "error",
            "-ss", f"{seg['ss']:.3f}", "-t", f"{seg['dur']:.3f}",
            "-i", seg["src"], "-i", str(ov_png),
            "-filter_complex", fc, "-map", "[v]", "-an",
            "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
            str(out_v),
        ], f"prep {sid}")
    elif kind == "archival":
        ov_png = OV_V2 / f"{sid}_overlay.png"
        fc = (
            f"[0:v]scale=1520:950:flags=lanczos,pad={W}:{H}:200:62:color=#080f16,"
            f"fps={FPS},format=yuv420p[bg];"
            f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
        )
        run([
            FFMPEG, "-y", "-v", "error",
            "-ss", f"{seg['ss']:.3f}", "-t", f"{seg['dur']:.3f}",
            "-i", seg["src"], "-i", str(ov_png),
            "-filter_complex", fc, "-map", "[v]", "-an",
            "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
            str(out_v),
        ], f"prep {sid}")
    elif kind == "fullbleed":
        run([
            FFMPEG, "-y", "-v", "error",
            "-ss", f"{seg['ss']:.3f}", "-t", f"{seg['dur']:.3f}",
            "-i", seg["src"],
            "-vf", f"scale=1920:1200:flags=lanczos,crop=1920:1080:0:45,fps={FPS},format=yuv420p",
            "-an", "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
            str(out_v),
        ], f"prep {sid}")
    elif kind == "wind_fullbleed":
        fc = (
            f"[0:v]crop=1920:1080:0:45,fps={FPS},format=yuv420p[bg];"
            f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
        )
        run([
            FFMPEG, "-y", "-v", "error",
            "-ss", f"{seg['ss']:.3f}", "-t", f"{seg['dur']:.3f}",
            "-i", seg["src"], "-i", str(V1_WIND_OV),
            "-filter_complex", fc, "-map", "[v]", "-an",
            "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
            str(out_v),
        ], f"prep {sid}")
    else:
        raise ValueError(kind)

    print(f"  [prep-vid]  {sid} -> {out_v.name}")
    return out_v


def extract_dialogue_audio(seg):
    if "src" not in seg:
        return None
    sid = seg["id"]
    out_wav = PREP_V2 / f"{sid}_a.wav"
    run([
        FFMPEG, "-y", "-v", "error",
        "-ss", f"{seg['ss']:.3f}", "-t", f"{seg['dur']:.3f}",
        "-i", seg["src"], "-map", seg.get("amap", "0:a:0"),
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
    ], f"aud {sid}")
    _, data = wavfile.read(out_wav)
    arr = data.astype(np.float64) / 32768.0
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)

    if seg["kind"] == "wind_fullbleed":
        arr *= 10 ** (seg.get("wind_boost_db", 9.0) / 20.0)
    elif sid == "V22":
        arr *= 10 ** (4.0 / 20.0)
    else:
        mono = np.mean(arr, axis=1)
        win = SR // 20
        nw = len(mono) // win
        if nw > 0:
            blk = mono[: nw * win].reshape(nw, win)
            blk_rms = np.sqrt(np.mean(blk ** 2, axis=1) + 1e-12)
            active = blk_rms[blk_rms > 0.008]
            ref_rms = float(np.median(active)) if len(active) > 2 else float(np.sqrt(np.mean(mono ** 2) + 1e-12))
            arr *= np.clip((10 ** (-17.5 / 20.0)) / max(ref_rms, 1e-4), 0.45, 3.2)

    pk = np.max(np.abs(arr))
    if pk > 0.84:
        arr *= 0.84 / pk
    fi = min(len(arr) // 4, int(0.06 * SR))
    fo = min(len(arr) // 4, int(0.10 * SR))
    if fi > 0:
        arr[:fi] *= np.linspace(0, 1, fi)[:, None]
    if fo > 0:
        arr[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return arr


def probe_schedule(sched, vid_paths):
    durs = []
    for p in vid_paths:
        d = float(subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(p)],
            capture_output=True, text=True, check=True,
        ).stdout.strip())
        durs.append(d)
    starts = [0.0]
    cur = durs[0]
    for i in range(1, len(vid_paths)):
        xf = sched[i][0]["xfade_in"]
        off = max(0.0, cur - xf) if xf > 0.01 else cur
        starts.append(off)
        cur = off + durs[i]
    return durs, starts, cur


def main():
    sched, planned = compute_schedule_v2()
    print(f"Assembling v2 documentary ({len(sched)} segments, planned {planned:.2f}s)...")
    vid_paths = [prepare_video_v2(seg) for seg, _, _ in sched]
    actual_durs, actual_starts, actual_total = probe_schedule(sched, vid_paths)
    print(f"Probed exact v2 timeline: {actual_total:.3f}s (drift vs plan: {actual_total - planned:+.3f}s)")

    # Mix score_v2.wav + sample-accurate aligned dialogue
    _, sc = wavfile.read(V2_AUDIO / "score_v2.wav")
    score = sc.astype(np.float64) / 32768.0
    n_tot = int(round(actual_total * SR))
    master = np.zeros((n_tot, 2), dtype=np.float64)
    master[: min(n_tot, len(score))] += score[: min(n_tot, len(score))]

    for (seg, _, _), st in zip(sched, actual_starts):
        arr = extract_dialogue_audio(seg)
        if arr is None:
            continue
        i0 = int(round(st * SR))
        i1 = min(n_tot, i0 + len(arr))
        if i1 > i0:
            master[i0:i1] += arr[: i1 - i0]
            print(f"  [mix-aud]   {seg['id']:5s} @ {st:6.3f}s (peak={np.max(np.abs(arr)):.2f})")

    thresh = 0.85
    over = np.abs(master) > thresh
    if np.any(over):
        master = np.where(over, np.sign(master) * (thresh + (1.0 - thresh) * np.tanh((np.abs(master) - thresh) / (1.0 - thresh))), master)
    master = np.clip(master, -0.92, 0.92)
    master_wav = V2_AUDIO / "master_audio_v2.wav"
    wavfile.write(master_wav, SR, (master * 32767.0).astype(np.int16))

    # Build xfade filter graph -> 1080p Native Final + 2K (2560x1440) High-Bitrate Platform Master
    out_1080 = OUT_DIR / "Farewell-Stella-Documentary-final-1080p.mp4"
    out_2k = OUT_DIR / "Farewell-Stella-Documentary-final-2K.mp4"
    cmd = [FFMPEG, "-y", "-v", "error"]
    for p in vid_paths:
        cmd += ["-i", str(p)]
    cmd += ["-i", str(master_wav)]
    a_idx = len(vid_paths)

    flts = [f"[{i}:v]settb=1/{FPS},fps={FPS},format=yuv420p[v{i}]" for i in range(len(vid_paths))]
    cur_lbl = "[v0]"
    cur_d = actual_durs[0]
    for i in range(1, len(vid_paths)):
        xf = sched[i][0]["xfade_in"]
        prev_act = sched[i - 1][0]["act"]
        curr_act = sched[i][0]["act"]
        trans = "fadeblack" if (curr_act != prev_act and xf >= 0.45) else "fade"
        off = max(0.0, cur_d - xf)
        nxt = f"[x{i}]" if i < len(vid_paths) - 1 else "[vout]"
        if xf > 0.01:
            flts.append(f"{cur_lbl}[v{i}]xfade=transition={trans}:duration={xf:.3f}:offset={off:.3f}{nxt}")
            cur_d = off + actual_durs[i]
        else:
            flts.append(f"{cur_lbl}[v{i}]concat=n=2:v=1:a=0{nxt}")
            cur_d += actual_durs[i]
        cur_lbl = nxt

    fc_file = PREP_V2 / "master_v2_fc.txt"
    fc_file.write_text(";\n".join(flts), encoding="utf-8")

    cmd += [
        "-filter_complex_script", str(fc_file),
        "-map", "[vout]", "-map", f"{a_idx}:a:0",
        "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.2",
        "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-ar", str(SR),
        "-movflags", "+faststart", "-shortest",
        str(out_1080),
    ]
    print(f"Encoding final 1080p master (~{cur_d:.2f}s) -> {out_1080} ...")
    run(cmd, "final 1080p master encode")
    print(f"SUCCESS! 1080p Final ready: {out_1080} ({out_1080.stat().st_size / 1e6:.2f} MB)")

    # Encode platform-optimized 2K (2560x1440) master with Lanczos + gentle CAS clarity + micro anti-banding dither!
    print(f"Encoding platform-optimized 2K (2560x1440) master -> {out_2k} ...")
    run([
        FFMPEG, "-y", "-v", "error",
        "-i", str(out_1080),
        "-vf", "scale=2560:1440:flags=lanczos+accurate_rnd,cas=strength=0.18,noise=alls=1.5:allf=t,format=yuv420p",
        "-c:v", "libx264", "-profile:v", "high", "-level:v", "5.1",
        "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(out_2k),
    ], "final 2K master encode")
    print(f"SUCCESS! 2K Final ready: {out_2k} ({out_2k.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
