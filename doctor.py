#!/usr/bin/env python3
"""
doctor.py — daihuo-fanpai 现代环境体检(preflight)

只检查当前活跃核心链路:
  必选: ffmpeg/ffprobe · 火山 Seed 2.1 Pro 反推通道(含实测探针) · 至少一条视频生成腿(LibTV 主力 / 即梦备腿)
  推荐: 豆包 ASR 语音识别(反推台词真值)
  可选: 剪映草稿交付(pyJianYingDraft)

用法: python3 doctor.py
"""
import json, os, shutil, subprocess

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


def main():
    checks = [
        ("ffmpeg/ffprobe", check_ffmpeg(), True),
        ("豆包反推(Seed2.1Pro)", check_ark(), True),
        ("豆包 ASR(台词真值)", check_volc_asr(), False),
        ("LibTV(主力生成腿)", check_libtv(), False),
        ("即梦 CLI(可选备腿)", check_dreamina(), False),
        ("剪映草稿(可选交付)", check_jianying(), False),
    ]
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
