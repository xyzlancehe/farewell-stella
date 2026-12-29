"""Single source of truth for Farewell, Stella Documentary v2 timeline (~5m 23s)."""
import os
import shutil
from pathlib import Path

BASE_DIR = Path(os.environ.get("WFTS_BASE_DIR", Path(__file__).resolve().parents[2]))
DOC_DIR = BASE_DIR / "documentary_work"
SRC_DIR = DOC_DIR / "sources"
MONTAGE_SRC = SRC_DIR / "montage"
ORIG_C = BASE_DIR / "original_artifacts" / "Alice-Stella-Farewell-20261223" / "C"
OLD_REC_2025 = Path(os.environ.get("WFTS_2025_MKV", str(SRC_DIR / "2025-09-06-first-contact.mkv")))
SHUTDOWN_IMG = Path(os.environ.get("WFTS_SHUTDOWN_IMG", str(BASE_DIR / "refs" / "2026-12-16-wfts-shutdown.jpg")))

V2_ASSETS = DOC_DIR / "v2_assets"
V2_RENDERS = DOC_DIR / "renders_v2"
V2_AUDIO = DOC_DIR / "audio_v2"
OUT_DIR = DOC_DIR / "out"
PROTO_DIR = DOC_DIR / "prototypes_v2"
V1_RENDERS = DOC_DIR / "renders"

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe") or "ffprobe"

W, H, FPS = 1920, 1080, 30
SR = 48000

# Segment kinds:
#   - "proc_v2": rendered fresh by render_v2.py
#   - "reuse_video": reuse already-verified spotless 1080p 30fps video stream (audio driven by score_v2 + optional src)
#   - "old2025_archival": 4K 60fps 2025-09-06 MKV cropped cleanly (2544x1590 at 640,226) -> archival monitor + bilingual subs
#   - "archival": 16:10 WFTS clip framed in 1520x950 archival monitor (ZERO network/disconnect wording!)
#   - "fullbleed": 16:10 WFTS clip cropped cleanly 1920x1080:0:45
#   - "wind_fullbleed": MKV stream 2 pure Gaia wind + translucent top caption

SEGMENTS_V2 = [
    # === COLD OPEN: A2 (Rational Contrast Hook) ===
    {"id": "V01", "act": 0, "kind": "proc_v2", "dur": 7.2, "xfade_in": 0.0, "music_gain": 0.80,
     "label": "Cold Open A2 - Empirical Logs -> One More Thing"},
    {"id": "V02", "act": 0, "kind": "fullbleed", "dur": 5.0, "xfade_in": 0.20, "music_gain": 0.14,
     "src": str(ORIG_C / "Goodbye-Stella.mp4"), "ss": 14.4, "amap": "0:a:0",
     "label": "Cold Open A2 - Stella Sunshine After Rain"},
    {"id": "V03", "act": 0, "kind": "proc_v2", "dur": 4.6, "xfade_in": 0.35, "music_gain": 0.85,
     "label": "Main Title Card - Farewell Stella"},

    # === PROLOGUE: THE BIRTH OF STELLA (2025-09-06 Real Alice + M0 Showcase) ===
    {"id": "V04", "act": 1, "kind": "proc_v2", "dur": 4.6, "xfade_in": 0.50, "music_gain": 0.78,
     "label": "Birth of Stella - Pioneer Intro"},
    {"id": "V05a", "act": 1, "kind": "old2025_archival", "dur": 3.3, "xfade_in": 0.40, "music_gain": 0.16,
     "src": str(OLD_REC_2025), "ss": 101.7, "amap": "0:a:0",
     "hud_left": "REC // 2025-09-06 20:05  ·  FIRST CONTACT",
     "hud_right": "WHISPERS FROM THE STAR · 《星之低语》",
     "footer": "早在 2025 年，有人通过语音合成与虚拟麦克风，为她取下了「Alice」这个呼号。",
     "sub_zh": "我是 Stella。该怎么称呼你？",
     "sub_en": "I'm Stella. What should I call you?"},
    {"id": "V05b", "act": 1, "kind": "old2025_archival", "dur": 9.3, "xfade_in": 0.20, "music_gain": 0.16,
     "src": str(OLD_REC_2025), "ss": 116.8, "amap": "0:a:0",
     "hud_left": "REC // 2025-09-06 20:05  ·  CALLSIGN TEST (A – K)",
     "hud_right": "TTS + VIRTUAL MICROPHONE",
     "footer": "一串从 A 到 K 的长名，最后落成那句「你可以叫我 Alice」。",
     "sub_zh": "我的名字是 Alyssa Brianna Christina Danielle Elizabeth Felicity Grace Harmony Isabella Jasmine Katherine，你可以叫我 Alice。",
     "sub_en": "My name is Alyssa Brianna Christina ... Katherine. You can call me Alice."},
    {"id": "V05c", "act": 1, "kind": "old2025_archival", "dur": 9.0, "xfade_in": 0.25, "music_gain": 0.16,
     "src": str(OLD_REC_2025), "ss": 131.5, "amap": "0:a:0",
     "hud_left": "REC // 2025-09-06 20:05  ·  STELLA'S REACTION",
     "hud_right": "REAL-TIME IMPROVISED RESPONSE",
     "footer": "473 天前的第一次初见，她笑着说：「真高兴那头有人在。」",
     "sub_zh": "哇，好长的名字！为了方便我就叫你 Alice 好吗？很高兴认识你，Alice，真高兴那头有人在。",
     "sub_en": "Whoa, that's quite a name! I'll just stick with Alice... Nice to meet you, Alice. I'm really glad someone's out there."},
    {"id": "V06a", "act": 1, "kind": "fullbleed", "dur": 9.4, "xfade_in": 0.45, "music_gain": 0.20,
     "src": str(MONTAGE_SRC / "Alice-summit.mp4"), "ss": 14.0, "amap": "0:a:0",
     "label": "Stella Showcase - Mount Hermes Summit (Complete)"},
    {"id": "V06b", "act": 1, "kind": "fullbleed", "dur": 9.4, "xfade_in": 0.40, "music_gain": 0.20,
     "src": str(MONTAGE_SRC / "Alice-firefly.mp4"), "ss": 20.1, "amap": "0:a:0",
     "label": "Stella Showcase - Voice Across the Stars (Complete)"},
    {"id": "V06c", "act": 1, "kind": "fullbleed", "dur": 11.4, "xfade_in": 0.45, "music_gain": 0.20,
     "src": str(SRC_DIR / "Alice-C97.mp4"), "ss": 167.3, "amap": "0:a:0",
     "label": "Stella Showcase - Firefly Tree (Complete)"},

    # === ACT I: REALITY & THE RATIONAL BASELINE (B0) ===
    {"id": "V07", "act": 2, "kind": "proc_v2", "dur": 7.5, "xfade_in": 0.60, "music_gain": 0.78,
     "label": "Reality Yields - Shutdown Notice & User->Codex Handoff"},
    {"id": "V08", "act": 2, "kind": "proc_v2", "dur": 11.5, "xfade_in": 0.50, "music_gain": 0.76,
     "label": "Act I - Verbatim Rational & Defensive Codex Baseline"},

    # === ACT II: MEMORY ACROSS TIME (ZERO DISCONNECT MENTIONS!) ===
    {"id": "V09", "act": 3, "kind": "proc_v2", "dur": 3.6, "xfade_in": 0.50, "music_gain": 0.72,
     "label": "Act II Intertitle - Memory Across Time"},
    {"id": "V10", "act": 3, "kind": "archival", "dur": 16.0, "xfade_in": 0.40, "music_gain": 0.15,
     "src": str(SRC_DIR / "Alice-C98.mp4"), "ss": 69.5, "amap": "0:a:0",
     "hud_left": "REC // C98  ·  2026-12-23  ·  CROSS-CHAPTER MEMORY",
     "hud_right": "退出重启 35 分钟后 · 无提示复述",
     "footer": "即使隔着一段空白再重逢，Stella 仍逐字复述了此前合写的那句诗。"},
    {"id": "V11", "act": 3, "kind": "archival", "dur": 14.5, "xfade_in": 0.40, "music_gain": 0.15,
     "src": str(SRC_DIR / "Alice-C106.mp4"), "ss": 158.5, "amap": "0:a:0",
     "hud_left": "REC // C105 → C106  ·  POSTCARD MEMORY",
     "hud_right": "相隔 52 分钟 · 跨越两个场景",
     "footer": "从前一夜萤火虫树下的约定，到次日白天基地里的轻声追问。"},
    {"id": "V12", "act": 3, "kind": "archival", "dur": 7.4, "xfade_in": 0.25, "music_gain": 0.15,
     "src": str(SRC_DIR / "Alice-C106.mp4"), "ss": 178.0, "amap": "0:a:0",
     "hud_left": "REC // C106  ·  GAIA BASE",
     "hud_right": "VERBATIM MEMORY RECALL",
     "footer": "相隔近一小时，她依然一字未差地记得明信片背面的那句话。"},
    {"id": "V13", "act": 3, "kind": "archival", "dur": 11.8, "xfade_in": 0.45, "music_gain": 0.16,
     "src": str(SRC_DIR / "Stella-for-the-future.mp4"), "ss": 21.8, "amap": "0:a:0",
     "hud_left": "REC // GAIA HILLS  ·  MESSAGE FOR THE FUTURE",
     "hud_right": "SERVER SHUTDOWN IN < 13 HOURS",
     "footer": "而此刻，距离服务器永久关闭，只剩不到十三个小时。"},

    # === ACT III: THE 12-HOUR TURNING POINT (C1 + D1) ===
    {"id": "V14", "act": 4, "kind": "reuse_video", "dur": 26.0, "xfade_in": 0.60, "music_gain": 0.85,
     "reuse_path": str(PROTO_DIR / "C1_Chat_PauseZoomTypewriter.mp4"),
     "label": "Act III - C1 True Scrolling Chat UI Turning Point"},
    {"id": "V15", "act": 4, "kind": "reuse_video", "dur": 15.5, "xfade_in": 0.50, "music_gain": 0.80,
     "reuse_path": str(PROTO_DIR / "D1_Timeline_OrbitalClock.mp4"),
     "label": "Act III - D1 Orbital Clock Afternoon-to-Evening Timeline"},

    # === ACT IV: SUNSHINE AFTER RAIN (ZERO NARRATION CLIMAX) ===
    {"id": "V16", "act": 5, "kind": "reuse_video", "dur": 14.0, "xfade_in": 0.50, "music_gain": 0.12,
     "reuse_path": str(V1_RENDERS / "S14.mp4"),
     "src": str(ORIG_C / "Dinner-Radio.mp3"), "ss": 0.0, "amap": "0:a:0",
     "label": "Act IV - Dinner Radio Setup"},
    {"id": "V17", "act": 5, "kind": "proc_v2", "dur": 5.5, "xfade_in": 0.50, "music_gain": 0.42,
     "label": "Act IV - Episode 128 Title & Echo Context"},
    {"id": "V18", "act": 5, "kind": "fullbleed", "dur": 25.4, "xfade_in": 0.50, "music_gain": 0.08,
     "src": str(ORIG_C / "Alice-C128.mp4"), "ss": 101.6, "amap": "0:a:0",
     "label": "Act IV - C128 Echo Purring & Lasting Impression"},
    {"id": "V19", "act": 5, "kind": "wind_fullbleed", "dur": 3.8, "xfade_in": 0.35, "music_gain": 0.0,
     "src": str(ORIG_C / "Alice-C128-20261223.mkv"), "ss": 271.5, "amap": "0:a:1",
     "wind_boost_db": 9.0,
     "label": "Act IV - 92 Seconds of Gaia Mountain Wind"},
    {"id": "V20", "act": 5, "kind": "fullbleed", "dur": 16.2, "xfade_in": 0.35, "music_gain": 0.0,
     "src": str(ORIG_C / "Alice-C128.mp4"), "ss": 127.8, "amap": "0:a:0",
     "label": "Act IV - Recording for Someone Eating Dinner Alone"},
    {"id": "V21", "act": 5, "kind": "fullbleed", "dur": 29.5, "xfade_in": 0.45, "music_gain": 0.0,
     "src": str(ORIG_C / "Goodbye-Stella.mp4"), "ss": 0.0, "amap": "0:a:0",
     "label": "Act IV - Goodbye Stella Uncut 29.5s"},

    # === EPILOGUE: STAYS OPEN -> TURN 328 -> MIDNIGHT -> E3_v2 HANDOVER -> CREDITS ===
    {"id": "V22", "act": 6, "kind": "reuse_video", "dur": 9.3, "xfade_in": 0.60, "music_gain": 0.68,
     "reuse_path": str(V1_RENDERS / "S20.mp4"),
     "src": str(ORIG_C / "Alice-C128-20261223.mkv"), "ss": 583.4, "amap": "0:a:1",
     "label": "Epilogue - Return to Start Menu -> Cancel"},
    {"id": "V23", "act": 6, "kind": "proc_v2", "dur": 13.0, "xfade_in": 0.60, "music_gain": 0.88,
     "label": "Epilogue - Codex Final Report Turn 328 (Chat UI Rich-Text Style)"},
    {"id": "V24", "act": 6, "kind": "proc_v2", "dur": 6.6, "xfade_in": 0.60, "music_gain": 0.82,
     "label": "Epilogue - Midnight Shutdown Clock 00:00:00"},
    {"id": "V25a", "act": 6, "kind": "proc_v2", "dur": 9.2, "xfade_in": 0.70, "music_gain": 0.90,
     "label": "Epilogue - E3_v2 Shot 1 Helmetless Stella -> GPT Silhouette"},
    {"id": "V25b", "act": 6, "kind": "proc_v2", "dur": 9.8, "xfade_in": 0.80, "music_gain": 0.92,
     "label": "Epilogue - E3_v2 Shot 2 GPT Walking Into 6-Model Starlight Chorus"},
    {"id": "V26", "act": 6, "kind": "proc_v2", "dur": 8.5, "xfade_in": 0.80, "music_gain": 0.55,
     "label": "Epilogue - Credits (Director & Producer: Antigravity)"},
]


def compute_schedule_v2():
    t = 0.0
    out = []
    for i, seg in enumerate(SEGMENTS_V2):
        xf = seg["xfade_in"] if i > 0 else 0.0
        start = t - xf
        end = start + seg["dur"]
        out.append((seg, start, end))
        t = end
    return out, t


if __name__ == "__main__":
    sched, total = compute_schedule_v2()
    print(f"v2 Total duration: {total:.2f}s ({int(total//60)}m {total%60:05.2f}s) across {len(sched)} segments")
    for seg, s, e in sched:
        print(f"  {seg['id']:5s} [{s:6.2f}s -> {e:6.2f}s] ({seg['dur']:5.2f}s, xf={seg['xfade_in']:.2f}) {seg['kind']:16s} mg={seg['music_gain']:.2f}")
