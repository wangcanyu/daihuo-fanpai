#!/usr/bin/env python3
"""
doctor.py — daihuo-fanpai 现代环境体检(preflight)

只检查当前活跃核心链路:
  必选: ffmpeg/ffprobe · 火山 Seed 2.1 Pro 反推通道(含实测探针) · 至少一条视频生成腿(LibTV 主力 / 即梦备腿)
  推荐: 豆包 ASR 语音识别(反推台词真值)
  可选: 剪映草稿交付(pyJianYingDraft)

用法:
  python3 doctor.py            # 快速体检(连通与凭证)
  python3 doctor.py --av-probe # 追加 4 秒自研合成音画探针,实测反推模型对短闪切与音频的真实感知
"""
import argparse, base64, json, os, shutil, subprocess, tempfile

OK, WARN, BAD = "✓", "!", "✗"


def sh(cmd, env=None, timeout=30):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    except Exception:
        return None


def check_ffmpeg():
    have = shutil.which("ffmpeg") and shutil.which("ffprobe")
    return (OK, "已装") if have else (BAD, "缺失 → 可自动装: apt/brew install ffmpeg")


def check_ark():
    import config
    try:
        base, key, how = config.ark_endpoint()
    except Exception as e:
        return BAD, f"反推 key 缺失 → 设 ARK_PLAN_KEY / ARK_API_KEY ({e})"
    info = f"走 {how} · 模型 {config.ARK_SEED_MODEL}"
    try:
        import requests
        r = requests.post(
            base.rstrip("/") + "/responses",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": config.ARK_SEED_MODEL,
                "max_output_tokens": 16,
                "input": [{"role": "user", "content": [{"type": "input_text", "text": "OK"}]}],
            },
            proxies={"http": None, "https": None},
            timeout=60,
        )
        if r.status_code != 200:
            code = (r.json().get("error") or {}).get("code", "") if r.headers.get(
                "content-type", "").startswith("application/json") else ""
            hint = {
                "AuthenticationError": "key 无效或已轮换作废",
                "InvalidSubscription": "套餐过期或未订阅",
            }.get(code, r.text[:80])
            fb = " → 临时切按量: export DAIHUO_ARK_PLAN=0" if "plan" in how else ""
            return BAD, f"{info} | 探针 HTTP {r.status_code}: {hint}{fb}"
        return OK, f"{info} | 探针通过"
    except Exception as e:
        return WARN, f"{info} | 探针网络异常({type(e).__name__})"


def check_volc_asr():
    k = os.environ.get("VOLC_ASR_KEY")
    p = os.path.expanduser("~/.config/daihuo-fanpai/volc_asr_key")
    if (k and k.strip()) or (os.path.exists(p) and open(p).read().strip()):
        return OK, "豆包 ASR key 就位(反推台词真值)"
    return WARN, "未配 ~/.config/daihuo-fanpai/volc_asr_key(反推将退回模型转写)"


def check_libtv():
    cli = os.path.expanduser("~/.libtv/libtv")
    if not os.path.exists(cli):
        return WARN, "CLI 未装(~/.libtv/libtv)"
    env = dict(os.environ)
    env["NO_PROXY"] = env["no_proxy"] = "liblib.art,liblib.tv,liblib.cloud," + env.get("NO_PROXY", "")
    try:
        r = sh([cli, "account", "list"], env=env, timeout=30)
        if not r or r.returncode != 0:
            return WARN, "未登录或网络超时 → libtv login web"
        a = next(x for x in json.loads(r.stdout.strip().splitlines()[-1])["accounts"] if x.get("isActive"))
        m = a.get("memberAccount") or {}
        return OK, f"{a.get('accountName')} · {m.get('memberName', '非会员')}(主力生成腿,支持 Seedance 2.5 / Flash / Kling 4.0 / MAGI-2)"
    except Exception as e:
        return WARN, f"登录态查不到({type(e).__name__}) → libtv login web"


def check_dreamina():
    b = os.path.expanduser("~/.local/bin/dreamina")
    if not (shutil.which("dreamina") or os.path.exists(b)):
        return WARN, "未装(可选备腿;若走 Seed Audio 1.5 视频翻译可用即梦画布/CLI)"
    r = sh([b if os.path.exists(b) else "dreamina", "user_credit"])
    if not r or r.returncode != 0 or "total_credit" not in (r.stdout or ""):
        return WARN, "未登录/会员失效(可选备腿)"
    try:
        j = json.loads(r.stdout[r.stdout.index("{"):r.stdout.rindex("}") + 1])
        return OK, f"已登录({j.get('vip_level', '')}),积分 {j.get('total_credit', 0)}"
    except Exception:
        return WARN, "已登录,积分解析失败"


def check_jianying():
    import config
    ok_lib = os.path.exists(config.JY_PYTHON) and sh(
        [config.JY_PYTHON, "-c", "import pyJianYingDraft"]
    )
    if not ok_lib or ok_lib.returncode != 0:
        return WARN, "pyJianYingDraft 未装(可选,缺则交付 MP4 成片)"
    from deliver import to_wsl
    d = config.JY_DRAFTS_DIR
    if not d or not os.path.isdir(to_wsl(d)):
        return WARN, "库已装,草稿目录未配(设 DAIHUO_JY_DRAFTS)"
    return OK, f"剪映草稿交付就位({d})"


def check_av_probe():
    """现场用 ffmpeg 生成 4 秒极小合成音画测试片(零字体/零二进制依赖),
    实测反推模型是否真正看清 0.25s 短闪切、持续位移及两声纯音提示。"""
    if not shutil.which("ffmpeg"):
        return BAD, "缺少 ffmpeg,无法生成合成探针片"
    import config, requests
    try:
        base, key, how = config.ark_endpoint()
    except Exception as e:
        return BAD, f"反推 key 缺失({e})"

    # 基准真相:
    #   画面(4.0s, 320x568, 25fps): 0-1.5s 暗绿 → 1.5-1.75s 橙色闪切(0.25s) → 1.75-2.8s 暗绿 → 2.8-4.0s 深紫
    #                              + 下方白色方块连续向右移动
    #   音频(4.0s): 0.6-0.8s 440Hz(低短) + 2.4-3.0s 1320Hz(高长), 无人声
    vf = (
        "color=c=#145A32:s=320x568:r=25:d=1.50[v0];"
        "color=c=#E67E22:s=320x568:r=25:d=0.25[v1];"
        "color=c=#145A32:s=320x568:r=25:d=1.05[v2];"
        "color=c=#4A235A:s=320x568:r=25:d=1.20[v3];"
        "[v0][v1][v2][v3]concat=n=4:v=1:a=0[bg];"
        "color=c=white:s=40x40:r=25:d=4.0[dot];"
        "[bg][dot]overlay=x='20+240*t/4':y=470:shortest=1[v]"
    )
    af = (
        "aevalsrc="
        "'0.4*sin(2*PI*440*t)*between(t,0.6,0.8)+"
        "0.4*sin(2*PI*1320*t)*between(t,2.4,3.0)'"
        ":s=44100:d=4.0[a]"
    )
    with tempfile.TemporaryDirectory(prefix="daihuo_avprobe_") as td:
        mp4 = os.path.join(td, "probe.mp4")
        r = sh([
            "ffmpeg", "-y", "-filter_complex", f"{vf};{af}",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28",
            "-c:a", "aac", "-b:a", "64k", "-shortest", mp4, "-loglevel", "error",
        ], timeout=30)
        if not r or r.returncode != 0 or not os.path.exists(mp4):
            return BAD, "合成探针片生成失败"
        b64 = base64.b64encode(open(mp4, "rb").read()).decode()

    prompt = (
        "请仔细观看并收听这段约4秒的测试视频，只按实际观察返回单个JSON对象（不要markdown围栏）：\n"
        '{"colors":["按时间顺序出现的背景颜色"],'
        '"brief_flash":true或false,'
        '"moving_object":"是否看到持续移动的小图形及其移动方向",'
        '"beep_count":整数,'
        '"beep_desc":"提示音高低长短顺序描述",'
        '"has_speech":true或false}'
    )
    try:
        resp = requests.post(
            base.rstrip("/") + "/responses",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": config.ARK_SEED_MODEL,
                "thinking": {"type": "disabled"},
                "max_output_tokens": 512,
                "input": [{"role": "user", "content": [
                    {"type": "input_video", "video_url": f"data:video/mp4;base64,{b64}", "fps": 4},
                    {"type": "input_text", "text": prompt},
                ]}],
            },
            proxies={"http": None, "https": None},
            timeout=90,
        )
        if resp.status_code != 200:
            return BAD, f"HTTP {resp.status_code}: {resp.text[:100]}"
        out_txt = ""
        for item in resp.json().get("output") or []:
            if item.get("type") == "message":
                for c in item.get("content") or []:
                    if c.get("type") in ("output_text", "text"):
                        out_txt += c.get("text", "")
        a, b = out_txt.find("{"), out_txt.rfind("}")
        obs = json.loads(out_txt[a:b + 1]) if a >= 0 and b > a else {}
    except Exception as e:
        return WARN, f"音画探针调用/解析异常({type(e).__name__}: {str(e)[:60]})"

    colors_str = "".join(str(x) for x in (obs.get("colors") or []))
    hit_flash = bool(obs.get("brief_flash")) or any(k in colors_str for k in ("橙", "橘", "黄", "orange", "amber"))
    hit_purple = any(k in colors_str for k in ("紫", "purple", "violet"))
    hit_beeps = obs.get("beep_count") == 2
    no_speech = obs.get("has_speech") is False
    summary = (f"色序={obs.get('colors')} | 0.25s闪切={'命中' if hit_flash else '漏检'} | "
               f"提示音={obs.get('beep_count')}次(无对白={no_speech})")
    if hit_flash and hit_purple and hit_beeps and no_speech:
        return OK, f"感知全通({how}) · {summary}"
    return WARN, f"部分漏检({how}) · {summary}"


def main():
    ap = argparse.ArgumentParser(description="daihuo-fanpai 环境体检")
    ap.add_argument("--av-probe", action="store_true",
                    help="生成 4 秒合成音画片，实测反推模型对短闪切和音频的真实感知能力")
    args = ap.parse_args()

    checks = [
        ("ffmpeg/ffprobe", check_ffmpeg(), True),
        ("豆包反推(Seed2.1Pro)", check_ark(), True),
        ("豆包 ASR(台词真值)", check_volc_asr(), False),
        ("LibTV(主力生成腿)", check_libtv(), False),
        ("即梦 CLI(可选备腿)", check_dreamina(), False),
        ("剪映草稿(可选交付)", check_jianying(), False),
    ]
    if args.av_probe:
        checks.insert(2, ("音画感知探针(4s合成)", check_av_probe(), False))
    print("=== daihuo-fanpai 环境体检 ===")
    core_ok = True
    gen_ok = False
    for name, (st, msg), req in checks:
        print(f"  [{st}] {name:<22s} {msg}")
        if req and st == BAD:
            core_ok = False
        if name.startswith(("LibTV", "即梦")) and st == OK:
            gen_ok = True
    print()
    if core_ok and gen_ok:
        print("结论: 核心链路(反推 + 生成 + 装配)全部就绪,可立即开工。")
    elif core_ok:
        print("结论: 反推与装配就绪;但视频生成腿未就绪,请先登录 LibTV 或即梦 CLI。")
    else:
        print("结论: 存在必选缺失项 [✗],请先修复后再跑。")


if __name__ == "__main__":
    main()
