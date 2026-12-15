<p align="center"><img src="cover.png" width="760" alt="daihuo-fanpai"></p>
<p align="center"><b>中文</b> · <a href="README.en.md">English</a></p>

# daihuo-fanpai · AI 剧情与带货视频复刻制片管线 (v3.2)

覆盖从 **15s 爆款带货口播 / 换头测试** 到 **10 分钟多角色连续短剧 / 个人与家庭 IP 剧情片** 的全流程复刻生产：反推原片结构与情绪 → 迁移到你的角色、人设与商品 → 现代多模态视频模型（**HappyWan / MAGI-2 / Seedance 2.5 / Flash / Kling 4.0**）并发生成 → **原片分幕对位配乐精剪直出 MP4 或交付剪映草稿**。

这是一个面向 **AI Coding Agent**（Claude Code / Antigravity / Codex / Kimi Code 等）设计的视频复刻制片引擎（仓库与包名保持 `daihuo-fanpai` 向后兼容）。每一步只通过可读的 JSON / Markdown 文件交接，随时可审可改、可断点续跑。

> **核心理念**：AI 视频与短剧复刻真正拉开差距的，**不是盲抽生成模型，而是「高精度反推 → 全员角色/产品资产锚定 → 物理力学与微表情表演级提示词 → 原片情绪对位剪辑」的工程流程**。反推漏掉动作细节、角色或产品形态漏挂参考图、长片盲目尾帧接力，换再贵的模型都会翻车。

---

## v3.0 发生了什么变化？（根目录精简超 70%，轻装上阵）

模型迭代很快，几个月前为了治旧模型缺陷打的工程补丁，现在已经成了包袱。**v3.0 是一次彻底的现代化重构**：

- **移除 70+ 过时/冗余文件**：彻底删除本地 CosyVoice 配音、SeedVC 换声、SyncNet 口型检测、词级网格质检、Kimi K3 双反推、H3 混拼提示词机、小云雀、老数字人接口、本地网页审片台（现直接用 LibTV 画布审图审片）等历史包袱；根目录 `.py` 从 **77 个精简至 21 个核心脚本**。
- **`SKILL.md` 瘦身 91%**：从 85.7 KB 压到 7.3 KB，Agent 加载不再狂吃上下文，规则一目了然。
- **聚焦核心壁垒 — 反推层**：保留并打磨 **Seed 2.1 Pro 自适应高帧率反推 + 豆包 ASR 真实台词对齐**（架构可插拔，后续可直接接入 Gemini 等多模态反推引擎）。
- **生成层全面升级到现代多模型**：通过 `libtv_gen.py` 统一接入 **Seedance 2.5 Flash / Seedance 2.5 / Kling 4.0 / MAGI-2**（保留即梦 CLI 作备腿），支持现代原生音画同出与并发提交。
- **边界更干净**：原 E 模式（AI 人设号全流程运营）已独立拆分；清理了所有本机断链与私人业务样例。

---

## 四种核心模式

| 模式 | 适用场景 | 做法 |
|---|---|---|
| **A · 忠实复刻** | 原结构、原台词（或译文）换人/换场景重拍 | 反推 → 资产清单 → 规划 → 多模型生成 → 装配交付 |
| **B · 跨类目迁移** | 借他品类爆款结构，换成你的产品、卖点与价格机制 | 规划后按方法论改写 `segments.json` 台词，下游复用 A 管线 |
| **C · 模板直生** | 没有目标视频，只给产品图 + 一句话需求 | `cards/c_gen.py` 从例文卡库选结构生成 `shotlist.json`，直通下游 |
| **D · 换头测试** | 只用 AI 生成 5～15 秒新开头，接已有实拍老主体测 3 秒率 | 详见 [huantou/README.md](huantou/README.md)（含 `tighten.py` 去停顿） |

---

## 现代流水线总览

```text
0 环境体检 (doctor.py) + 建独立项目目录 (project.py init)
   ↓
1 高精度反推 (seed_reverse.py + asr_volc.py)
   → 自适应帧率(2~4fps) + 硬切投票 + 豆包 ASR 校准台词 → shotlist.json
   ↓
2 资产准备 (needed_assets.py + LibTV 画布)
   → 列出必交产品形态图，在 LibTV 画布生成合规人设与无人空场景板并审图
   ↓
3 分段规划与检查 (plan_segments.py → director.py)
   → 按硬切与完整句子分段，产出人审稿 segments.md（防漏动作/漏图）
   → [B 模式在此插入台词本地化]
   ↓
4 多模型生成 (gen_segments.py + libtv_gen.py + run_state.py)
   → LibTV 统一调度 Seedance 2.5 Flash / 2.5 / Kling 4.0 / MAGI-2
   → 账本断点续跑（不重复扣积分），失败单段可单独补抓
   ↓
5 装配、去停顿与交付 (assemble.py → huantou/tighten.py → deliver.py)
   → 输出中性主档 FULL.mp4（无字幕无 BGM）
   → 一键生成剪映草稿（五轨就位打开即剪）或烧字幕成片
```

> **近期实战沉淀的核心经验（v3.2 升级至 10 分钟大短剧 + 微表情表演精修闭环）**：
> 1. **双轨反推不强拧**：≤60s 带货/口播走 `seed_reverse.py` 抠细节；≥90s 多角色长短剧走独立 `juben-fantui`（`--target 35 --overlap 4`）+ `juben_bridge.py` 桥接。
> 2. **三/四视图定妆 + 全员锚图 0 遗漏**：主角与高频配角出 3K 16:9 多视图定妆表（不同场次换装分别定妆）；HappyWan 官方支持 50 图 + 10 音，画面出现的具名角色 100% 挂参考图防路人幻觉，LibTV 豪华 VIP 可开 5–6 并发提速一倍。
> 3. **关键特写微表情表演写词**：常规镜写简洁物理力学动作，情绪特写、品尝试吃、冲突反转与 3 秒开头按 `references/performance_guide.md` 换成具体五官肌肉信号（单镜限 1–2 个主导信号 + 身体因果配对 + 具象微音效），不往提示词里塞编剧打分或长负面清单。
> 4. **口播去停顿 vs 剧情保节奏 + 原片分幕对位配乐**：口播用 `GAPMAX=0.45` 去死停顿；剧情喜剧片保留动作间隙不盲切，且先用 `htdemucs` 拆解原片 BGM 情绪分幕与留白点，按原片曲线逐幕对位无词纯音乐（`-16 LUFS` 人声 / `-30.5 dB` 配乐 + 对白闪避）。
> 5. **免进剪映直出 + 静态粗体字幕**：支持克制电影级短剧暖黄粗体字幕（使用静态粗体防可变字体退化）或无框通透卖点大字，同步产出含配乐版、无 BGM 净声版与独立分幕 BGM 剪映备份草稿。

---

## 快速上手

### 1. 安装依赖与配置环境变量
基础依赖仅需 **Python 3.10+、`requests`、`ffmpeg/ffprobe`**。所有密钥均支持环境变量或写入 `~/.config/daihuo-fanpai/`（绝不硬编码）：

| 配置项 | 用途 | 环境变量 / 配置文件 |
|---|---|---|
| **火山方舟 Ark（必选）** | Seed 2.1 Pro 视频反推（支持套餐/按量自动路由） | `ARK_PLAN_KEY` 或 `ARK_API_KEY`（文件：`ark_plan_key` / `ark_key`） |
| **豆包 ASR（推荐）** | 精确台词真值识别 | `VOLC_ASR_KEY`（文件：`volc_asr_key`） |
| **LibTV CLI（主力生成）** | 统一调用 Seedance 2.5 / Flash / Kling 4.0 / MAGI-2 | 安装 `~/.libtv/libtv` 并 `libtv login web` |
| **即梦 CLI（可选备腿）** | 备用 Seedance 通道 | `dreamina login` |
| **剪映草稿（可选交付）** | `deliver.py --mode draft` | 安装 `pyJianYingDraft` 并设 `DAIHUO_JY_DRAFTS` |

### 2. 环境自检与立项
```bash
# 第一步：环境体检（含反推实测探针）
python3 doctor.py

# 第二步：为目标视频建独立项目文件夹（禁止把产物写进 skill 目录）
python3 project.py init "/path/to/target.mp4"
cd "/path/to/target_复刻"
```

### 3. 跑通主干管线
```bash
# 1) 反推分镜 + ASR 校准
python3 /path/to/daihuo-fanpai/seed_reverse.py src/target.mp4 --out shotlist.json

# 2) 查看所需产品图清单，准备好后填入 assets.json
python3 /path/to/daihuo-fanpai/needed_assets.py shotlist.json

# 3) 生成分段规划与人审稿 segments.md
python3 /path/to/daihuo-fanpai/plan_segments.py shotlist.json assets.json --out segments.json --min-dur 4 --hard-max-cuts 4
python3 /path/to/daihuo-fanpai/director.py segments.json

# 4) 调用 LibTV 生成（支持并发与断点续跑）
python3 /path/to/daihuo-fanpai/gen_segments.py segments.json --clips clips --mm-backend libtv_flash --i2v-backend libtv_flash --concurrency 3

# 5) 装配与交付（剪映草稿或成片）
python3 /path/to/daihuo-fanpai/assemble.py segments.json clips --out 成片/FULL.mp4
python3 /path/to/daihuo-fanpai/deliver.py segments.json clips --mode draft
```

---

## 核心脚本一览

| 模块 | 关键脚本 | 作用 |
|---|---|---|
| **入口与配置** | `doctor.py` · `config.py` · `project.py` | 环境体检（含 `--av-probe` 音画感知探针）、多通道路由、项目目录写入守卫 |
| **反推核心** | `seed_reverse.py` · `juben_bridge.py` · `asr_volc.py` · `ff_slot.py` · `shotlist.py` · `dualtext.py` | 双轨反推（高帧率细反推 + 长剧情 `juben-fantui` 桥接）、豆包 ASR 融合 |
| **资产与规划** | `needed_assets.py` · `assets_lib.py` · `plan_segments.py` · `director.py` | 产品清单、画布首帧重绘守则（`references/firstframe_guide.md`）、分段规划与约束检查 |
| **生成与续跑** | `libtv_gen.py` · `gen_segments.py` · `run_state.py` | LibTV 多模型统一后端（含 HappyWan 多音色锁声 / MAGI-2）、并发提交、账本断点续跑 |
| **装配与交付** | `assemble.py` · `cinema_edit.py` · `deliver.py` · `export_subs.py` · `judge.py` · `huantou/tighten.py` | 中性母带装配、口播去停顿（`GAPMAX=0.45`）、免进剪映剧情直出（无框字效+双段闪避配乐）、五轨剪映草稿与评委 |
| **B / C / D 扩展** | `localize_*.py` · `cards/` · `huantou/` | 跨类目台词迁移、例文卡模板直生、千川换头测试 |

> 完整数据契约与二次开发指南见 [DESIGN.md](DESIGN.md)，Agent 指令入口见 [SKILL.md](SKILL.md)。

---

## 下一步路线图

- [ ] **Seed Audio 1.5 等长极速复刻路线**：原片整条喂即梦「视频翻译」产出严格等长目标语配音 → 剥音轨 → 画面换人换场景按原片切点精确变速对齐，大幅砍掉多语种配音和人工断句摩擦。
- [ ] **反推引擎多模型扩展**：在保留 `Seed 2.1 Pro` 稳定主干的前提下，预留 `Gemini` 等强视频理解模型作为可选反推插件。
- [ ] **新视频模型评测与定档**：持续跟进最新视频生成模型（如 `MAGI-2` 纯图重建 / 原场景换人等低成本路线）。

---

## 关于作者

汪自立，2012 年入行电商，从淘宝时代一路干到抖音时代；2019 年扎进抖音直播，至今 7 年。操盘过**生鲜、珠宝玉石、烘焙甜品**等多个品类，习惯把实战中踩过的坑和跑通的流程沉淀成可复用的 Agent Skill。

- 更多电商与投流实战复盘：[5t9t.com](https://5t9t.com)
- **微信**：`hornonthebus`（交流带货视频复刻 / AI 短视频生产，加时备注来意）
- 欢迎提 [Issue](https://github.com/wangcanyu/daihuo-fanpai/issues) 或 PR 一起完善

## License

MIT · Copyright (c) 2026 wangcanyu
