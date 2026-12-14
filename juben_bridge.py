#!/usr/bin/env python3
"""
juben_bridge.py — 剧本反推(juben-fantui) → 带货翻拍(daihuo-fanpai) 轻量桥接器

定位:
  - ≤60s 常规带货/细节特写/口播片 → 用 seed_reverse.py(高帧率抠细节)
  - ≥90s 剧情带货/奇幻短剧/多角色对话片 → 调用独立 skill juben-fantui(--target 35 --overlap 4)
    出 script.json,再用本脚本转为 daihuo-fanpai 标准 shotlist.json,无缝接入下游资产规划与分段。

用法:
  1) 已有 script.json:
     python3 juben_bridge.py <script.json 或 juben_workdir> --out <项目>/shotlist.json
  2) 一键从长剧情视频出发(自动调 juben-fantui --target 35 --overlap 4):
     python3 juben_bridge.py --video <长剧情.mp4> --workdir <项目>/juben_work --out <项目>/shotlist.json
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

JUBEN_SKILL_CANDIDATES = [
    os.environ.get("JUBEN_FANTUI_DIR", ""),
    os.path.expanduser("~/.agents/skills/juben-fantui"),
    "/mnt/c/Users/Administrator/.agents/skills/juben-fantui",
    "/mnt/c/Users/Administrator/.kimi-code/skills/juben-fantui",
]


def find_juben_run():
    for d in JUBEN_SKILL_CANDIDATES:
        if d and os.path.exists(os.path.join(d, "run.py")):
            return os.path.join(d, "run.py")
    raise FileNotFoundError("找不到 juben-fantui/run.py,请确认已安装到 ~/.agents/skills/juben-fantui")


def t2s(t):
    if isinstance(t, (int, float)):
        return float(t)
    parts = str(t).strip().split(":")
    if len(parts) == 1:
        return float(parts[0] or 0)
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])


def _is_platform_endcard(scene):
    if scene.get("is_credits"):
        return True
    loc = str(scene.get("location", ""))
    if any(k in loc for k in ("片尾", "抖音", "平台标识", "字幕卡")):
        return True
    shots = scene.get("shots") or []
    if len(shots) == 1 and not (scene.get("dialogue") or []):
        desc = str(shots[0].get("visual_desc", ""))
        if any(k in desc for k in ("抖音", "TikTok", "LOGO", "黑屏片尾")):
            return True
    return False


def convert(script_data, keep_credits=False):
    import shotlist as _shotlist

    scenes = script_data.get("scenes") or []
    chars = script_data.get("characters") or []
    if isinstance(chars, dict):
        char_names = list(chars.keys())
    else:
        char_names = [c.get("name", "") for c in chars if isinstance(c, dict) and c.get("name")]

    # Pass 1: collect all kept shots so we can map 100% of dialogue reliably
    flat_shots = []
    for sc in scenes:
        if not keep_credits and _is_platform_endcard(sc):
            continue
        for idx, sh in enumerate(sc.get("shots") or []):
            st = round(t2s(sh.get("in", 0)), 2)
            en = round(t2s(sh.get("out", st + 1.0)), 2)
            if en <= st:
                en = round(st + 0.5, 2)
            raw_id = sh.get("shot_id", f"{sc.get('scene_id', 'S')}-{idx+1:02d}")
            flat_shots.append((sc, idx, sh, raw_id, st, en))

    # Map every dialogue line (global + per-scene) to its exact shot index:
    # prefer shot_ref ONLY if it exists AND its timestamp is within 4s of that shot;
    # otherwise match by maximum timestamp overlap / nearest shot (handles merge_script renumbered shot_refs!).
    id_to_idx = {raw_id: i for i, (_, _, _, raw_id, _, _) in enumerate(flat_shots)}
    all_dlgs = list(script_data.get("dialogue") or [])
    for sc in scenes:
        if not keep_credits and _is_platform_endcard(sc):
            continue
        all_dlgs.extend(sc.get("dialogue") or [])

    dlg_by_idx = {}
    for ln in all_dlgs:
        text = (ln.get("text") or "").strip()
        if not text:
            continue
        ls = t2s(ln.get("start", ln.get("at", -1)))
        le = t2s(ln.get("end", ls + 0.5)) if ln.get("end") is not None else (ls + 0.5)
        ref = ln.get("shot_ref")
        chosen = None
        if ref in id_to_idx:
            ci = id_to_idx[ref]
            _, _, _, _, st, en = flat_shots[ci]
            if ls < 0 or (st - 4.0 <= ls <= en + 4.0):
                chosen = ci
        if chosen is None and ls >= 0 and flat_shots:
            # Find shot with largest overlap, fallback to nearest boundary
            best_ov, best_i = -1.0, 0
            for i, (_, _, _, _, st, en) in enumerate(flat_shots):
                ov = min(le, en) - max(ls, st)
                if ov > best_ov:
                    best_ov, best_i = ov, i
            if best_ov > -0.5:
                chosen = best_i
            else:
                chosen = min(range(len(flat_shots)), key=lambda i: abs((flat_shots[i][4] + flat_shots[i][5]) / 2 - ls))
        if chosen is not None:
            dlg_by_idx.setdefault(chosen, []).append(ln)

    out_shots = []
    full_lines = []

    for i, (sc, idx, sh, raw_id, st, en) in enumerate(flat_shots):
        sid = i + 1
        loc = sc.get("location", "")
        mood = sc.get("mood", "")
        sound = sc.get("sound") or {}
        bgm = sound.get("bgm", "")
        sfx_all = [x.get("event", "") for x in (sound.get("sfx") or []) if isinstance(x, dict) and x.get("event")]
        lines = dlg_by_idx.get(i, [])
        if lines:
            lines.sort(key=lambda x: t2s(x.get("start", x.get("at", 0))))
        dlg_text = " ".join((x.get("text") or "").strip() for x in lines).strip()
        speakers = []
        for x in lines:
            sp = (x.get("speaker") or "").strip()
            if sp and sp not in speakers:
                speakers.append(sp)
        if dlg_text:
            full_lines.append(dlg_text)

        overlays = []
        for ov in (sh.get("overlay_text") or []):
            t_ov = (ov.get("text") or "").strip() if isinstance(ov, dict) else str(ov).strip()
            kind = ov.get("kind", "") if isinstance(ov, dict) else ""
            if not t_ov or kind == "台词字幕" or "抖音号" in t_ov:
                continue
            overlays.append(t_ov)

        on_screen = [x for x in (sh.get("on_screen") or []) if isinstance(x, str)]
        desc = (sh.get("visual_desc") or "").strip()
        has_person = bool(on_screen) and not sh.get("is_empty", False)

        item = {
            "shot_id": sid,
            "scene_id": sc.get("scene_id", ""),
            "orig_shot_id": raw_id,
            "start": st,
            "end": en,
            "is_opening_3s": st < 3.0,
            "shot_size": sh.get("shot_size", "中景"),
            "camera": sh.get("camera", "固定"),
            "subject": "、".join(on_screen) if on_screen else "画面主体",
            "action": desc,
            "scene": loc,
            "mood": mood,
            "person": "、".join(on_screen) if has_person else "无",
            "host_on_camera": has_person,
            "speaker": "、".join(speakers),
            "dialogue": dlg_text,
            "dialogue_lines": [
                {"speaker": x.get("speaker", ""), "type": x.get("type", "对白"),
                 "emotion": x.get("delivery", x.get("emotion", "")), "text": (x.get("text") or "").strip()}
                for x in lines
            ],
            "onscreen_text": "；".join(overlays) if overlays else "无",
            "transition": sh.get("transition_out", "硬切"),
            "audio_design": {
                "bgm": bgm or "无",
                "sfx": sfx_all if idx == 0 else [],
                "voice": "对白" if dlg_text else "无",
            },
        }
        out_shots.append(_shotlist.normalize_shot(item, "juben_bridge"))

    return {
        "source_engine": "juben-fantui",
        "overall": {
            "title": script_data.get("title", ""),
            "characters": char_names,
            "style": "剧情带货短片（来自 juben-fantui 场-镜-台词结构）",
            "full_transcript": "".join(full_lines),
        },
        "shots": out_shots,
    }


def main():
    ap = argparse.ArgumentParser(description="juben-fantui script.json → daihuo-fanpai shotlist.json 桥接器")
    ap.add_argument("input", nargs="?", help="script.json 路径或 juben-fantui workdir")
    ap.add_argument("--video", default=None, help="直接传入长剧情视频,自动调 juben-fantui(--target 35 --overlap 4)")
    ap.add_argument("--workdir", default=None, help="配合 --video 使用的 juben-fantui 工作目录")
    ap.add_argument("--type", dest="vtype", default="短片", help="配合 --video 的题材类型(短片|短剧|漫剧)")
    ap.add_argument("--target", type=int, default=35, help="juben-fantui 切段秒数(短片/剧情带货默认 35 防偷懒)")
    ap.add_argument("--overlap", type=int, default=4, help="juben-fantui 段间重叠秒数(默认 4)")
    ap.add_argument("--keep-credits", action="store_true", help="保留片尾平台 logo 场(默认剔除)")
    ap.add_argument("--out", required=True, help="输出 shotlist.json 路径")
    a = ap.parse_args()
    __import__("config").guard_args(a, "juben_bridge")

    if a.video:
        run_py = find_juben_run()
        wd = a.workdir or os.path.join(os.path.dirname(os.path.abspath(a.out)), "juben_work")
        cmd = [
            sys.executable, run_py, a.video,
            "--type", a.vtype, "--target", str(a.target), "--overlap", str(a.overlap),
            "--workdir", wd,
        ]
        print("[juben_bridge] 调用 juben-fantui:", " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True)
        script_path = os.path.join(wd, "script.json")
    else:
        if not a.input:
            ap.error("请提供 script.json/workdir 或 --video")
        script_path = os.path.join(a.input, "script.json") if os.path.isdir(a.input) else a.input

    data = json.load(open(script_path, encoding="utf-8"))
    out = convert(data, keep_credits=a.keep_credits)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    dlg_n = sum(1 for s in out["shots"] if s.get("dialogue"))
    print(f"[juben_bridge] 转换完成: {len(out['shots'])} 镜(含台词 {dlg_n} 镜) → {a.out}")


if __name__ == "__main__":
    main()
