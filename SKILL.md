---
name: daihuo-fanpai
description: 复刻/仿拍爆款带货短视频（v3.0 精简现代版）—— 核心壁垒是高帧率视频反推与结构迁移：Seed 2.1 Pro 反推分镜 + 豆包 ASR 校准台词 → 资产规划与质检 → 现代多模态视频模型（LibTV：Seedance 2.5 / 2.5 Flash / Kling 4.0 / MAGI-2）生成 → 去停顿装配与剪映草稿交付。支持 A忠实复刻 / B跨类目迁移 / C模板直生 / D换头测试。
tags: [复刻, 仿拍, 带货视频, 短视频, seedance, libtv, 反推, 千川, 剪映草稿]
version: 3.0
status: verified
created: 2026-07-01
updated: 2026-12-10
---

# 带货短视频复刻 (`daihuo-fanpai` v3.0)

> **核心理念**：视频复刻真正拉开差距的不是单一模型，而是**高保真反推 + 资产锚定 + 少摩擦的现代生成管线**。v3.0 彻底移除了旧时代的补丁包袱（本地 CosyVoice/SeedVC/SyncNet/K3 双反推/H3 混拼/小云雀/深度图参考），聚焦「反推 → 规划 → 现代多模型音画同出 → 装配交付」。

---

## 一、四种模式

| 模式 | 适用场景 | 核心做法 |
|---|---|---|
| **A · 忠实复刻** | 原结构、原台词（或译文）换人/换场景重拍 | 反推 → 资产规划 → 生成 → 装配交付 |
| **B · 跨类目迁移** | 保留爆款说服结构，换成自己的产品与卖点 | 规划后按 `qianchuan/LOCALIZE.md` 改写 `segments.json` 台词，其余复用 A 管线 |
| **C · 模板直生** | 没有目标视频，只有产品图和一句话需求 | `cards/c_gen.py` 从例文卡库挑结构生成 `shotlist.json`，接 A 下游 |
| **D · 换头测试** | 只用 AI 生成 5～15 秒新开头，接已有老主体测 3 秒率 | 详见 `huantou/README.md`（`open_post.py` / `join_open.py` / `tighten.py`） |

> 注：原 **E 模式（AI 人设号运营复刻）** 已独立拆分为 `ai-persona` skill（见 `renshe/README.md`）。

---

## 二、开工前两步硬规

### 1. 环境体检（先确认通道通再干活）
```bash
python3 <engine>/doctor.py            # 快速体检（连通与凭证）
python3 <engine>/doctor.py --av-probe # 可选：合成 4 秒音画探针片，实测反推引擎短闪切与音频感知
```
检查核心四项：`ffmpeg`、豆包反推（Seed 2.1 Pro 探针）、豆包 ASR（台词真值）、视频生成腿（默认 **LibTV**，即梦 CLI 作备腿）。

### 2. 建立独立项目文件夹（禁止把产物写入 skill 目录）
```bash
python3 <engine>/project.py init "目标视频.mp4"
```
所有中间产物统一落在返回的 `RUN=<项目目录>` 中（`clips/ prompts/ assets/ 成片/`），入口脚本均带写入守卫。

---

## 三、现代主干管线（A 模式）

### Step 1 · 高精度反推（核心壁垒）
```bash
python3 <engine>/seed_reverse.py <target.mp4> --out run/shotlist.json
```
- **自适应高帧率**：≤30s 按 4fps、≤90s 按 2fps 采样，保证动作阶段、姿态、微表情、镜头硬切不丢失。
- **台词真值**：优先走豆包 ASR（`asr_volc.py`），Seed 负责把台词精确对齐到每个镜头；无人声的花字只进 `onscreen_text`。
- **切点复核**：若输出 `[闸②][存疑]`，人工看 `run/_cut_audit/` 对照图，剔除假切点后 `--cuts` 重跑。
- *(扩展位：后续可接入 Gemini 4 作为可选反推引擎，当前以 Seed 2.1 Pro 为稳定主干。)*

### Step 2 · 缺图清单与资产准备
```bash
python3 <engine>/needed_assets.py run/shotlist.json
```
- 按清单准备干净产品图（原片出现的所有形态都要有，如礼盒/内袋/裸品/剖面）并登记进 `run/assets.json`（或通过 `assets_lib.py` 引用 `@host:` / `@product:`）。
- **人物肖像合规铁律**：复刻他人视频时，人物锚图必须新生成（推荐直接在 LibTV 画布生成并审图），绝不截取原片真人人脸。
- **首帧重绘与场景去重**：在 LibTV 画布基于原片截帧生成独立首帧或无人空场景板时，遵循 [首帧重绘与去重守则](references/firstframe_guide.md)（保景别/自然朝向不强行扭头补脸、主品保真+非商品强反差重拍且不降商业质感、参考图剥离棚拍光与杂物、全景定锚但同场景≠同机位、光色相容预检）。

### Step 3 · 分段规划与提示词检查
```bash
python3 <engine>/plan_segments.py run/shotlist.json run/assets.json --out run/segments.json --min-dur 4 --hard-max-cuts 4
python3 <engine>/director.py run/segments.json
```
- 产出 `run/segments.json`、`run/segments.shotlist.json`（超长镜自动拆子段）和人审稿 `run/segments.md`。
- **现代经验（重要）**：
  - 优先采用**「分镜表独立首帧 + 整句切段」**，避免长片连续 3～4 段尾帧接力（容易逐段累积画面/脸部变脏）。
  - 口播段尽量按完整句子切分，不从半句话中间硬截；跨段台词只分配一次，由 `director.py` 机械查重。
  - 写 Seedance 提示词时遵循「按镜头写力学级动作和台词、不机械排秒数」，写清物品持有归属与交接，删掉空泛评价词（自然/真实/生动）后仍应能照着拍出原画面；纯净画面约束只在段落顶部统一声明一次，避免逐镜重复堆砌禁令。

### Step 4 · 多模型生成（LibTV 为主力）
```bash
python3 <engine>/gen_segments.py run/segments.json --clips run/clips \
  --mm-backend libtv_flash --i2v-backend libtv_flash --concurrency 3
```
支持的现代后端（通过 `libtv_gen.py` 统一调度，自带断点续跑与 `run_state.py` 账本防重复扣分）：
- `libtv_flash`：**Seedance 2.5 Flash**（主力性价比档，720p，最长 15s）
- `libtv25`：**Seedance 2.5**（复杂动作/长段，720p，最长 30s）
- `libtv`：**Seedance 2.0 VIP**（720p，最长 15s）
- `kling4`：**Kling 4.0**（口播/微表情活人感强，最长 30s）
- `magi2`：**MAGI-2**（仅 1080p，但积分单价低于 Seedance 720p，适合低成本试跑）
- `jimeng`：即梦 CLI（可选备腿，并发=1）

> **费用红线**：Seedance 系列统一最高 **720p、9:16**（1080p 太贵）；涉及真金白银/积分提交前先给用户报总时长和档位。

### Step 5 · 装配、去停顿与交付
```bash
python3 <engine>/assemble.py run/segments.json run/clips --out run/成片/FULL.mp4
python3 <engine>/deliver.py run/segments.json run/clips --mode draft   # 生成剪映草稿（或 --mode final 出成片）
```
- 口播成片去死停顿统一使用 `GAPMAX=0.45`（`huantou/tighten.py`）；空间与人脸微表情交由用户肉眼终审（或用 `judge.py` 做双片对比打分）。

---

## 四、规划中的下一代路线：Seed Audio 1.5 等长极速复刻（待实测）

对于需要**外语翻译配音 + 换人换场景**的复刻需求，下一步将验证并接入更短的快车道：
1. 原片整条送入即梦「视频翻译（Seed Audio 1.5）」→ 得到**与原片严格等长**的目标语配音视频，剥离音轨作为唯一音频真值；
2. 画面侧按原片硬切点分段换人/换场景生成（关闭视频生成声音以省费）；
3. 装配时把每段画面精确变速对齐回原片对应切点时长，直接铺上等长音轨。

---

## 五、目录速查

| 路径 | 职责 |
|---|---|
| `seed_reverse.py` / `asr_volc.py` / `shotlist.py` / `dualtext.py` | 反推与豆包 ASR 真值对齐 |
| `needed_assets.py` / `assets_lib.py` / `references/firstframe_guide.md` | 资产清单、资产库引用与画布首帧重绘守则 |
| `plan_segments.py` / `director.py` | 分段规划与提示词约束检查 |
| `libtv_gen.py` / `gen_segments.py` / `run_state.py` | LibTV 多模型生成与断点续跑账本 |
| `assemble.py` / `deliver.py` / `export_subs.py` / `judge.py` | 装配、字幕、剪映草稿交付与评委 |
| `localize_seed.py` / `localize_apply.py` | B 模式跨类目台词迁移 |
| `cards/` | C 模式例文卡库与模板直生（`cards/c_gen.py` 等） |
| `huantou/` | D 模式换头测试与 `tighten.py` 去停顿 |
| `config.py` / `doctor.py` / `project.py` | 配置、体检、项目目录守卫 |
