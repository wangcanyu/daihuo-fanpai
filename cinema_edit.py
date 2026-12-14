#!/usr/bin/env python3
"""
cinema_edit.py — 剧情带货直出精剪模块(免进剪映一键交付)

设计原则(来自 2026-12-13 150s 剧情带货实操):
  1. 剧情喜剧片默认【不做】盲目 GAPMAX=0.45 静音裁切(纯动作喜剧间隙如砸头/穿越/闻鞋会被误删);
     纯口播片需要压停顿时显式传 --tighten(--gapmax 0.45)。
  2. 卖点花字采用【电影级无框通透大字】(纯白/香槟金 + 柔和暗投影 + 细分割线,绝不压黑底实心大框),
     支持按每条花字指定 y 坐标彻底避开人脸。
  3. 音频支持单段或两幕切换 BGM(--bgm / --bgm2 --bgm-split),人声触发 sidechaincompress 自动闪避,
     并同步产出含配乐成品版与无 BGM 净声版。

用法:
  python3 cinema_edit.py FULL.mp4 --out 成片/成品.mp4 [--callouts callouts.json]
                         [--bgm act1.m4a --bgm2 act2.flac --bgm-split 89.8]
                         [--fixes fixes.json] [--tighten]
"""
import argparse, json, os, re, subprocess, sys


def dur(f):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]
    ).decode().strip())


def ass_ts(sec):
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def split_clauses(text, custom_splits=None, max_len=16):
    t = text.strip()
    if custom_splits and t in custom_splits:
        v = custom_splits[t]
        return v if isinstance(v, list) else [v]
    raw = [p for p in re.split(r"(?<=[，。！？；])", t) if p.strip()]
    merged = []
    for part in raw:
        clean = part.rstrip("，。；")
        if not clean:
            continue
        if merged and (len(clean) <= 4 or len(merged[-1]) <= 3) and (len(merged[-1]) + len(clean) + 1 <= max_len):
            sep = " " if not merged[-1].endswith(("？", "！")) else ""
            merged[-1] = merged[-1] + sep + clean
        else:
            merged.append(clean)
    return [x.strip() for x in merged if x.strip()]


def _char_weight(s):
    return max(1, len(re.sub(r"[，。！？；、\s]", "", s)))


def build_ass(utts, total_dur, ass_path, callouts=None, custom_splits=None, font="Microsoft YaHei"):
    sub_events = []
    for u in utts:
        st, en = float(u["start"]), min(float(u["end"]), total_dur)
        clauses = split_clauses(u["text"], custom_splits=custom_splits)
        weights = [_char_weight(c) for c in clauses]
        wsum = sum(weights) or 1
        cur = st
        for c, w in zip(clauses, weights):
            nxt = min(en, cur + (en - st) * (w / wsum))
            sub_events.append((cur, nxt, c))
            cur = nxt

    for i in range(len(sub_events) - 1):
        s1, e1, t1 = sub_events[i]
        s2, _, _ = sub_events[i + 1]
        if 0 < s2 - e1 < 0.10:
            sub_events[i] = (s1, s2 - 0.02, t1)
        elif e1 > s2:
            sub_events[i] = (s1, max(s1 + 0.15, s2 - 0.02), t1)

    hairline = "m 0 0 l 200 0 l 200 2 l 0 2"
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 720",
        "PlayResY: 1280",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Dialogue,{font},36,&H00FFFFFF,&H0000FFFF,&H00101014,&H90000000,-1,0,0,0,100,100,1,0,1,2.6,1.8,2,42,42,195,1",
        f"Style: TvcStat,{font},66,&H00FFFFFF,&H00000000,&H55101820,&H70000000,-1,0,0,0,100,100,2,0,1,1.6,3.0,5,0,0,0,1",
        f"Style: TvcGold,{font},54,&H00C8ECFF,&H00000000,&H55181408,&H70000000,-1,0,0,0,100,100,3,0,1,1.6,3.0,5,0,0,0,1",
        f"Style: TvcFormula,{font},34,&H00FFFFFF,&H00000000,&H38FFCC44,&H60000000,-1,0,0,0,100,100,1,0,1,2.4,2.0,5,0,0,0,1",
        f"Style: TvcSub,{font},23,&H15FFFFFF,&H00000000,&H650C1018,&H75000000,0,0,0,0,100,100,2,0,1,1.4,1.6,5,0,0,0,1",
        f"Style: TvcLine,{font},20,&H45FFFFFF,&H00000000,&H90000000,&H00000000,0,0,0,0,100,100,0,0,1,0,1.0,5,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for st, en, txt in sub_events:
        safe = txt.replace("{", "（").replace("}", "）")
        lines.append(f"Dialogue: 2,{ass_ts(st)},{ass_ts(en)},Dialogue,,0,0,0,,{safe}")

    for item in (callouts or []):
        st = float(item["start"])
        en = min(float(item["end"]), total_dur)
        head = item["headline"]
        sub = item.get("subline", "")
        kind = item.get("style", "stat")
        y = int(item.get("y", 210 if kind != "formula" else 835))
        if kind == "formula":
            lines.append(f"Dialogue: 1,{ass_ts(st)},{ass_ts(en)},TvcFormula,,0,0,0,,{{\\an5\\pos(360,{y})\\blur2.0\\fad(200,220)}}{head}")
            if sub:
                lines.append(f"Dialogue: 1,{ass_ts(st)},{ass_ts(en)},TvcSub,,0,0,0,,{{\\an5\\pos(360,{y+43})\\blur0.6\\fad(200,220)}}{sub}")
        else:
            st_name = "TvcGold" if kind == "gold" else "TvcStat"
            lines.append(f"Dialogue: 1,{ass_ts(st)},{ass_ts(en)},{st_name},,0,0,0,,{{\\an5\\pos(360,{y})\\blur1.2\\fad(220,240)}}{head}")
            lines.append(f"Dialogue: 0,{ass_ts(st)},{ass_ts(en)},TvcLine,,0,0,0,,{{\\an5\\pos(360,{y+44})\\fad(220,240)\\p1}}{hairline}{{\\p0}}")
            if sub:
                lines.append(f"Dialogue: 1,{ass_ts(st)},{ass_ts(en)},TvcSub,,0,0,0,,{{\\an5\\pos(360,{y+68})\\blur0.6\\fad(220,240)}}{sub}")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(sub_events), len(callouts or [])


def build_bgm_wav(total_dur, out_wav, bgm1, bgm2=None, split_s=None, lufs=-32):
    if bgm2 and split_s and 2.0 < split_s < total_dur - 2.0:
        act2_dur = total_dur - split_s + 0.5
        fc = (
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"aloop=loop=-1:size=2e9,atrim=0:{split_s + 1.0:.2f},asetpts=PTS-STARTPTS,"
            f"loudnorm=I={lufs}:TP=-3:LRA=11,"
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(0, split_s - 0.6):.2f}:d=1.6[a1];"
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"aloop=loop=-1:size=2e9,atrim=0:{act2_dur:.2f},asetpts=PTS-STARTPTS,"
            f"loudnorm=I={lufs + 1}:TP=-3:LRA=11,"
            f"afade=t=in:st=0:d=1.5,afade=t=out:st={max(0, act2_dur - 3.0):.2f}:d=2.8,"
            f"adelay={int(split_s * 1000)}|{int(split_s * 1000)}[a2];"
            f"[a1][a2]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total_dur:.3f}[bgm]"
        )
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", bgm1, "-i", bgm2,
               "-filter_complex", fc, "-map", "[bgm]", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", out_wav]
    else:
        fc = (
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"aloop=loop=-1:size=2e9,atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"loudnorm=I={lufs}:TP=-3:LRA=11,"
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(0, total_dur - 2.8):.2f}:d=2.8[bgm]"
        )
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", bgm1,
               "-filter_complex", fc, "-map", "[bgm]", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", out_wav]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser(description="剧情带货直出精剪(无框极简字效 + 自动闪避双段配乐)")
    ap.add_argument("src", help="母带视频(如 成片/FULL.mp4)")
    ap.add_argument("--out", required=True, help="最终成品输出路径")
    ap.add_argument("--asr", default=None, help="ASR JSON 路径(默认自动调用 asr_volc.py)")
    ap.add_argument("--callouts", default=None, help="无框卖点花字 JSON 路径(可选)")
    ap.add_argument("--fixes", default=None, help="ASR 同音字/断句修正 JSON 路径(可选)")
    ap.add_argument("--bgm", default=None, help="BGM1 音频路径(可选)")
    ap.add_argument("--bgm2", default=None, help="可选第二幕 BGM2 路径(配合 --bgm-split)")
    ap.add_argument("--bgm-split", type=float, default=None, help="BGM1→BGM2 平滑切换秒数")
    ap.add_argument("--bgm-lufs", type=int, default=-32, help="配乐目标响度(默认 -32 LUFS,比 -16 LUFS 人声低 16dB)")
    ap.add_argument("--tighten", action="store_true", help="开启口播去停顿(剧情喜剧片默认关闭,防误删动作梗)")
    ap.add_argument("--gapmax", type=float, default=0.45, help="配合 --tighten 的最大允许静音秒数(默认 0.45)")
    ap.add_argument("--fontsdir", default="/mnt/c/Windows/Fonts", help="字体目录")
    a = ap.parse_args()
    __import__("config").guard_args(a, "cinema_edit")

    work_src = a.src
    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(a.out)[0]

    if a.tighten:
        tight_p = stem + "_tight.mp4"
        tighten_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "huantou", "tighten.py")
        subprocess.run([sys.executable, tighten_py, work_src, tight_p, "--max", str(a.gapmax), "--keep", "0.25"], check=True)
        work_src = tight_p

    asr_p = a.asr or (os.path.splitext(work_src)[0] + ".asr.json")
    if not os.path.exists(asr_p):
        asr_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "asr_volc.py")
        subprocess.run([sys.executable, asr_py, work_src, "--out", asr_p], check=True)

    utts = json.load(open(asr_p, encoding="utf-8"))
    if isinstance(utts, dict):
        utts = utts.get("utterances", [])
    callouts = json.load(open(a.callouts, encoding="utf-8")) if a.callouts else []
    fixes = json.load(open(a.fixes, encoding="utf-8")) if a.fixes else {}

    total_d = dur(work_src)
    ass_p = stem + ".ass"
    n_sub, n_cal = build_ass(utts, total_d, ass_p, callouts=callouts, custom_splits=fixes)
    print(f"[cinema_edit] ASS 已生成: {n_sub} 条字幕 + {n_cal} 处无框花字 → {ass_p}")

    ass_esc = ass_p.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    vf = f"ass='{ass_esc}'" + (f":fontsdir={a.fontsdir}" if os.path.isdir(a.fontsdir) else "")

    nobgm_out = (stem + "_无BGM版.mp4") if a.bgm else a.out
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", work_src, "-vf", vf,
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", nobgm_out
    ], check=True)
    print(f"[cinema_edit] 净声字幕版 → {nobgm_out} ({dur(nobgm_out):.2f}s)")

    if a.bgm:
        bgm_wav = stem + "_bgm_tmp.wav"
        build_bgm_wav(total_d, bgm_wav, a.bgm, a.bgm2, a.bgm_split, lufs=a.bgm_lufs)
        fc_mix = (
            "[0:a]asplit=2[sp_sc][sp_main];"
            "[1:a][sp_sc]sidechaincompress=threshold=0.035:ratio=3.2:attack=35:release=280:makeup=1[bgm_duck];"
            "[sp_main][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.95:attack=5:release=50[aout]"
        )
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", nobgm_out, "-i", bgm_wav,
            "-filter_complex", fc_mix, "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart", a.out
        ], check=True)
        os.remove(bgm_wav)
        print(f"[cinema_edit] 完整成品版 → {a.out} ({dur(a.out):.2f}s)")


if __name__ == "__main__":
    main()
