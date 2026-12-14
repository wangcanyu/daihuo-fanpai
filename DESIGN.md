# DESIGN — `daihuo-fanpai` v3.1 架构与数据契约

> 给**二次开发或接手维护本 skill 的开发者 / Agent** 看。[SKILL.md](SKILL.md) 说明怎么用，本文说明为什么这么设计、模块间 JSON 契约，以及如何安全替换引擎组件。

---

## 1. 核心架构思想

复刻带货视频的最大失败点不是模型抽卡，而是**「反推 → 规划 → 生成」之间信息失真**：
1. **高帧率反推保真**：按片长自适应采样（≤30s 用 4fps、≤90s 用 2fps）+ 切点投票 + 豆包 ASR 真值台词对齐，确保动作阶段、持物归属、微表情起落与产品形态不丢失；支持 `doctor.py --av-probe` 通过 4 秒自研合成音画片实测新反推引擎的短闪切与听音能力。
2. **文件契约解耦**：每个阶段都是独立脚本，**只通过标准 JSON/目录交接**。换反推模型（如未来接 Gemini）、换视频后端（LibTV / 即梦 / 新平台）、换声音路线（如 Seed Audio 1.5），只需替换单个模块。
3. **项目目录隔离**：`config.guard_args` 强制拒绝把任何运行产物写入 skill 目录，所有中间文件与成片统一落在 `project.py init` 创建的独立项目文件夹中。

---

## 2. v3.1 数据流

```text
目标视频 ──┬─ ≤60s 带货/口播: seed_reverse.py (+ asr_volc.py) ──┐
          └─ ≥90s 剧情带货:   juben-fantui → juben_bridge.py  ──┴─▶ shotlist.json
                                                                         │
    ┌────────────────────────────────────────────────────────────────────┤
    ▼                                                                    ▼
needed_assets.py (+ LibTV 画布审图/三视图)                           plan_segments.py
    │ (人设三视图、无人场景板、全形态产品图、干声音色锚点)                  │ (硬切+整句分段)
    ▼                                                                    ▼
assets.json ───────────────────────────────────────────────────────▶ segments.json (+ segments.md 人审)
                                                                         │  [B模式: localize_*.py 改写 dialogue]
                                                                         ▼
                                                                   director.py (提示词约束闸)
                                                                         │
                                                                         ▼
                                                             gen_segments.py + libtv_gen.py (+ run_state.py)
                                                                         │ (LibTV: HappyWan / MAGI-2 / Seedance 2.5 / Flash / Kling 4.0)
                                                                         ▼
                                                                    clips/S*.mp4
                                                                         │
                                                                         ▼
                                                                   assemble.py (口播可选 tighten.py GAPMAX=0.45; 剧情默认保动作原节奏)
                                                                         │
                                                                         ▼
                                                                 成片/FULL.mp4 (中性主档：无字幕无BGM)
                                                                         │
                                                       ┌─────────────────┴─────────────────┐
                                                       ▼                                   ▼
                                                 deliver.py                          cinema_edit.py
                                               剪映草稿(五轨)                 无框字效 + 双段闪避BGM 成品/净声版
```

---

## 3. 核心数据契约（改造时须保持兼容）

### 3.1 `shotlist.json`（`seed_reverse.py` 产出，`shotlist.py` 统一读取）
```jsonc
{
  "overall": {
    "product": "产品形态与包装材质/颜色",
    "style": "整体色调与拍摄风格",
    "narrative_arc": "叙事/说服结构",
    "why_viral": "核心抓人点",
    "full_transcript": "完整校准台词"
  },
  "shots": [{
    "shot_id": 1,
    "start": 0.0,
    "end": 4.2,
    "is_opening_3s": true,
    "shot_size": "中景",
    "camera": "固定/缓推",
    "subject": "画面主体",
    "action": "具体力学级动作（下游原样保留，不概括）",
    "scene": "场景描述",
    "product_in_frame": "产品出现方式与占比",
    "product_role": "none|dynamic|hero_real|package_text",
    "onscreen_text": "纯画面花字（不混入台词）",
    "dialogue": "该镜对齐台词",
    "key_colors": "关键视觉锚色"
  }],
  "video_info": {"duration": 30.0, "width": 1080, "height": 1920},
  "cuts": [0.0, 4.2, 8.5]
}
```

### 3.2 `assets.json`（用户输入，经 `config.load_assets()` 解析 `@host:` / `@product:` 引用）
```jsonc
{
  "host_anchor": "assets/host.jpg",
  "host_desc": "主播外形与着装一句话锚定",
  "product_desc": "产品外观与包装特征",
  "products": {
    "hero": "assets/裸品正面.jpg",
    "hero_alt": "assets/剖面.jpg",
    "礼盒": "assets/礼盒.png"
  },
  "forms": {"hero": ["产品形态别名"]},
  "product_verbs": ["该品类的核心演示动作"]
}
```

### 3.3 `segments.json`（`plan_segments.py` 产出，生成与装配共用）
```jsonc
[{
  "seg": "S1",
  "type": "mm|i2v|t2v",
  "leg": "happywan|magi2|libtv_flash|libtv25|libtv|kling4|jimeng",
  "images": ["主播图", "产品图"],
  "audios": ["可选：多角色干声音色锚点 wav"],
  "anchor": "单图参考路径",
  "prompt": "完整生成提示词",
  "dialogue": "该段连续台词",
  "shots": [1, 2],
  "start": 0.0,
  "end": 8.5,
  "duration": 9,
  "opening_3s": true,
  "warns": []
}]
```

---

## 4. 生成后端插拔契约

新增任意视频生成后端只需实现一个轻量模块并满足两个接口（参见 `libtv_gen.py`）：
- `submit_mm(image_paths, audio_path, prompt, duration, resolution, ratio, videos=()) -> tid`
- `submit_i2v(image_path, prompt, duration, resolution, ratio) -> tid`
- `submit_t2v(prompt, duration, resolution, ratio) -> tid`
- `wait_download(tid, dst) -> (file_size_or_err_str, usage_dict)`

配合 `run_state.py` 段状态账本，所有后端自动获得断点续跑与防重复扣分保护。

---

## 5. 预留扩展点

1. **多引擎反推**：只要输出符合 `§3.1` 的 `shotlist.json`，即可在 `seed_reverse.py` 旁并行增加 Gemini 等反推引擎，下游零改动。
2. **Seed Audio 1.5 等长极速复刻**：规划在 `assemble.py` 增加「按 `segments.json` 规划跨度对生成画面精确变速对齐 + 铺整条等长翻译音轨」分支，实现翻译类复刻免人工断句与免 TTS。
3. **分镜表独立首帧模式**：对 45 秒以上的长片，建议用独立分镜首帧替代逐段尾帧接力，防止第 3～4 段后画面与人脸累积漂移；画布重绘首帧时的构图保真、反差去重与光色预检规范详见 [references/firstframe_guide.md](references/firstframe_guide.md)。
