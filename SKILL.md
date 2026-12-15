---
name: daihuo-fanpai
description: AI 剧情与带货视频复刻制片管线（v3.2，包名沿用 daihuo-fanpai）—— 覆盖 15s 带货口播/换头测试至 10 分钟多角色连续短剧与个人/家庭 IP 剧情片。双轨反推（≤60s 用 Seed 2.1 Pro 高帧率精扣细节 + 豆包 ASR；≥90s 长剧情路由外部 juben-fantui 桥接）→ 资产规划与微表情表演精修 → 现代多模态视频模型（LibTV：HappyWan 50图+10音 / Seedance 2.5 / Flash / Kling 4.0 / MAGI-2）并发生成 → 原片分幕对位配乐精剪直出或五轨剪映草稿交付。支持 A忠实复刻 / B跨类目迁移 / C模板直生 / D换头测试。
tags: [复刻, 仿拍, 短剧, 剧情带货, 带货视频, 短视频, 个人IP, seedance, happywan, libtv, 反推, 千川, 剪映草稿]
version: 3.2
status: verified
created: 2026-07-01
updated: 2026-12-15
---

# AI 剧情与带货视频复刻制片管线 (`daihuo-fanpai` v3.2)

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

### Step 1 · 双轨反推（按片长与题材分流）
- **≤60s 常规带货 / 口播 / 强产品细节片**（默认主力）：
  ```bash
  python3 <engine>/seed_reverse.py <target.mp4> --out run/shotlist.json
  ```
  - **自适应高帧率**：≤30s 按 4fps、≤90s 按 2fps 采样，保证动作阶段、姿态、微表情、镜头硬切不丢失。
  - **台词真值**：优先走豆包 ASR（`asr_volc.py`），Seed 负责把台词精确对齐到每个镜头；无人声的花字只进 `onscreen_text`。
  - **切点复核**：若输出 `[闸②][存疑]`，人工看 `run/_cut_audit/` 对照图，剔除假切点后 `--cuts` 重跑。
- **≥90s 剧情带货 / 奇幻短剧 / 多角色对话片**（松耦合路由外部 `juben-fantui`）：
  ```bash
  python3 <engine>/juben_bridge.py --video <target.mp4> --workdir run/juben_work --out run/shotlist.json
  ```
  - 内部调用独立 skill `juben-fantui`（强制 `--target 35 --overlap 4`，防 `turbo` 单段过长偷懒）出“场-镜-台词”标准 `script.json`，自动剔除片尾平台标识场并 100% 保留台词映射到 `shotlist.json`，避免 `seed_reverse.py` 在长剧情里产出 10 万字冗余与单次上下文溢出的问题。
- *(扩展位：后续可接入 Gemini 4 作为可选反推引擎，当前以 Seed 2.1 Pro 为稳定主干。)*

### Step 2 · 缺图清单与资产准备
```bash
python3 <engine>/needed_assets.py run/shotlist.json
```
- 按清单准备干净产品图（原片出现的所有形态都要有，如礼盒/内袋/裸品/剖面）并登记进 `run/assets.json`（或通过 `assets_lib.py` 引用 `@host:` / `@product:`）。
- **人物肖像合规与多角色三视图**：复刻他人视频时，人物锚图必须新生成（推荐直接在 LibTV 画布生成并审图），绝不截取原片真人人脸。多角色剧情带货片优先为每位主角出 **3K 16:9 三视图定妆表（正/侧/背）** + 无人空场景板，横转竖/跨镜脸型服装一致性显著提升。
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
  - 写 Seedance / HappyWan 提示词时遵循「按镜头写力学级动作和台词、不机械排秒数」，写清物品持有归属与交接，删掉空泛评价词（自然/真实/生动）后仍应能照着拍出原画面；纯净画面约束只在段落顶部统一声明一次，避免逐镜重复堆砌禁令。
  - **关键情绪与品尝特写增强**：遇到**情绪特写、冲突对峙、反转破防、品尝试用、3 秒钩子开头或 C/D 模式直生**时，按 [镜头表演与微表情写词守则](references/performance_guide.md) 将抽象情绪词替换为具体五官肌肉信号（单镜限 1–2 个主导信号 + 身体因果配对 + 具象微音效），保持运镜克制且绝不往 prompt 里塞编剧打分标签或长负面清单。
  - **长剧全员锚图硬闸（防路人幻觉）**：HappyWan 官方支持高达 **50 张参考图 + 10 段干声音色**（切勿套用旧模型 ≤4 图上限）；凡出现在提示词画面中的所有具名角色与服装变体，必须 **100% 挂入 `image_refs` 并机械校验 0 遗漏**，避免模型凭空捏出陌生脸。

### Step 4 · 多模型生成（LibTV 为主力）
```bash
python3 <engine>/gen_segments.py run/segments.json --clips run/clips \
  --mm-backend libtv_flash --i2v-backend libtv_flash --concurrency 3
```
支持的现代后端（通过 `libtv_gen.py` 统一调度，自带断点续跑与 `run_state.py` 账本防重复扣分）：
- `happywan`：**HappyWan**（**剧情带货实测主力，14.4 积分/秒，720P 含音轨，最长 45s**；特写演技与情绪张力强，支持 `seg["audios"]` 多角色干声锚点锁音色；提示词用 `「 」` 包台词、`{ }` 包音效，且**必须显式写「严禁生成任何背景音乐/BGM」**防漏出底噪配乐）
- `magi2`：**MAGI-2**（仅 1080p，**12 积分/秒**，单价最低、场景切镜严格，适合低成本试跑）
- `libtv_flash`：**Seedance 2.5 Flash**（常规带货性价比档，720p，最长 15s）
- `libtv25`：**Seedance 2.5**（复杂动作/长段，720p，最长 30s，约 46 积分/秒）
- `libtv`：**Seedance 2.0 VIP**（720p，最长 15s）
- `kling4`：**Kling 4.0**（口播/微表情活人感强，最长 30s）
- `jimeng`：即梦 CLI（可选备腿，并发=1）

> **费用与提速红线**：Seedance / HappyWan 统一最高 **720p、9:16**（1080p 仅放行单价更低的 MAGI-2）；提交前先给用户报总时长和估算积分。长剧情片（8–15 段）在 LibTV 豪华 VIP 下建议开 `--concurrency 5`～`6`（可将总等待时间压半）。

### Step 5 · 装配、剪辑分流与交付
```bash
python3 <engine>/assemble.py run/segments.json run/clips --out run/成片/FULL.mp4
# 方式 A：交付五轨剪映草稿（继续人工精剪）
python3 <engine>/deliver.py run/segments.json run/clips --mode draft
# 方式 B：免进剪映一键直出成品（无框电影级卖点大字 + 双段自动闪避配乐 + 同步出无 BGM 净声版）
python3 <engine>/cinema_edit.py run/成片/FULL.mp4 --out run/成片/成品.mp4 \
  --callouts run/callouts.json --bgm act1.m4a --bgm2 act2.flac --bgm-split 89.8
```
- **口播片 vs 剧情喜剧片剪辑分流（实操铁律）**：
  - **口播带货片**：去死停顿统一使用 `GAPMAX=0.45`（`huantou/tighten.py` 或 `cinema_edit.py --tighten`）。
  - **剧情喜剧片**：**默认保留完整原节奏、不做盲目静音裁切**（纯动作喜剧间隙如物体砸头、传送穿越、闻香特写都会被语音停顿算法误切）；**配乐先用 `htdemucs` 拆解原片 BGM 的情绪分幕与静音留白点**，按原片情绪曲线逐幕对位无词纯音乐（人声 `-16 LUFS` / BGM `-30.5 dB` + 轻度对白闪避），同时交付无 BGM 纯净版与分幕剪映备份草稿。
  - **字幕与卖点花字美学**：短剧优先复刻原片克制风格（大号静态粗体暖黄字 + 粗黑描边，严禁依赖可变字体 VF 防止 libass 退化变细；底部配极小一行平台 AI 合规声明）；仅在有强转化节点需求时使用 `cinema_edit.py` 的**无框通透电影大字**，绝不压黑底实心矩形框或遮挡人脸。
- 空间与人脸微表情交由用户肉眼终审（或用 `judge.py` 做双片对比打分）。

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
| `seed_reverse.py` / `juben_bridge.py` / `asr_volc.py` / `shotlist.py` / `dualtext.py` | 双轨反推（高帧率细反推 + 长剧情 `juben-fantui` 桥接）与豆包 ASR 真值对齐 |
| `needed_assets.py` / `assets_lib.py` / `references/firstframe_guide.md` | 资产清单、资产库引用与画布首帧重绘守则 |
| `plan_segments.py` / `director.py` / `references/performance_guide.md` | 分段规划、提示词约束检查与关键特写表演微表情写词守则 |
| `libtv_gen.py` / `gen_segments.py` / `run_state.py` | LibTV 多模型生成（含 HappyWan 多音色锁声 / MAGI-2）与断点续跑账本 |
| `assemble.py` / `cinema_edit.py` / `deliver.py` / `export_subs.py` / `judge.py` | 装配、剧情直出精剪（无框字效+闪避配乐）、剪映草稿交付与评委 |
| `localize_seed.py` / `localize_apply.py` | B 模式跨类目台词迁移 |
| `cards/` | C 模式例文卡库与模板直生（`cards/c_gen.py` 等） |
| `huantou/` | D 模式换头测试与 `tighten.py` 去停顿 |
| `config.py` / `doctor.py` / `project.py` | 配置、体检、项目目录守卫 |
