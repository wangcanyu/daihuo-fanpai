<p align="center"><img src="cover.png" width="760" alt="daihuo-fanpai"></p>
<p align="center"><a href="README.md">中文</a> · <b>English</b></p>

# daihuo-fanpai · AI Short-Drama & E-Commerce Video Replication Pipeline (v3.2)

End-to-end AI video replication and production pipeline covering **15s viral e-commerce clips & hook-swap tests** all the way up to **10-minute multi-character short dramas & personal/family IP narratives**: reverse-engineer structure & pacing → swap in your cast, IP, and product → generate with modern multimodal video models (**HappyWan / MAGI-2 / Seedance 2.5 / Flash / Kling 4.0**) → **deliver ready-to-publish MP4s with source-matched multi-act BGM or JianYing (CapCut CN) drafts**.

Built as a modular, **AI Agent-driven** pipeline (for Claude Code, Antigravity, Codex, Kimi Code, etc.; package slug kept as `daihuo-fanpai` for backward compatibility) where every stage exchanges clean, human-reviewable JSON/Markdown artifacts.

> **Core insight**: The real edge in AI video replication is **not chasing a single model, but the engineering workflow from high-FPS video reverse-engineering → asset anchoring → faithful prompt hand-off**.

---

## What's New in v3.0 (70%+ Lighter Root, Modernized)

Video models evolve rapidly, and workarounds built for last-generation limitations quickly become dead weight. **v3.0 strips away obsolete patches and focuses on what matters**:

- **Removed 70+ obsolete/redundant files**: retired local CosyVoice TTS, SeedVC voice conversion, SyncNet lip-sync offset checks, word-level grid QC, Kimi K3 dual reverse, legacy H3 mixed-leg prompt machinery, local web review board (replaced directly by LibTV canvas), and deprecated provider wrappers. Root `.py` files dropped from **77 → 21 core scripts** (with Mode C card tools neatly grouped under `cards/`).
- **91% slimmer `SKILL.md`**: trimmed from 85.7 KB down to 7.3 KB so agents load rules cleanly without burning context.
- **Stronger core reverse-engineering**: centered on **Volcano Seed 2.1 Pro adaptive high-FPS video analysis + Doubao ASR ground-truth alignment** (pluggable for future engines such as Gemini).
- **Modern multi-model generation via LibTV**: unified backend (`libtv_gen.py`) supporting **HappyWan (720P with multi-audio voice anchors), MAGI-2 (1080p budget tier), Seedance 2.5 Flash, Seedance 2.5, and Kling 4.0**, with Jimeng CLI kept as an optional fallback.
- **v3.1–v3.2 Full-Length Short-Drama, Micro-Expression Prompting & Source-Matched Multi-Act BGM**: `juben_bridge.py` bridges ≥90s narrative dramas (verified up to 10-minute / 43-segment family-cast dramas with 100% character anchoring on HappyWan's 50-image + 10-audio schema); `references/performance_guide.md` upgrades close-up emotion, tasting, and conflict prompts with concrete facial muscle signals (1–2 dominant signals/shot) while forbidding bloated meta-tags; and final delivery mirrors source drama BGM arcs via `htdemucs` analysis with sidechain-ducked instrumental tracks + clean static-bold subtitles + no-BGM & JianYing backup drafts.

---

## Four Modes

| Mode | Use Case | Workflow |
|---|---|---|
| **A · Faithful Replica** | Same structure & script (or translation), new host/scene | Reverse → Assets → Plan → Generate → Assemble & Deliver |
| **B · Cross-Category Migration** | Borrow a viral persuasion structure for a different product | Rewrite `segments.json` dialogue after planning, reuse Mode A downstream |
| **C · Template-First Generation** | No source video — only product photos + brief | `cards/c_gen.py` picks a proven structure card and builds `shotlist.json` |
| **D · Hook Swap Testing** | Generate 5–15s AI hooks spliced onto proven real-shot bodies | See `huantou/README.md` (includes `tighten.py` dead-pause trimming) |

---

## Pipeline Overview

```text
0 Preflight (doctor.py) + Project Isolation (project.py init)
   ↓
1 Video Reverse-Engineering (seed_reverse.py + asr_volc.py)
   → Adaptive 2–4 fps sampling + hard-cut voting + Doubao ASR → shotlist.json
   ↓
2 Asset Preparation (needed_assets.py + LibTV Canvas)
   → Exact product-form checklist + freshly generated compliant host & scene plates on LibTV canvas
   ↓
3 Segment Planning & Gate (plan_segments.py → director.py)
   → Cut-aligned & sentence-aligned segments + human-reviewable segments.md
   ↓
4 Multi-Model Generation (gen_segments.py + libtv_gen.py + run_state.py)
   → LibTV dispatch (Seedance 2.5 Flash / 2.5 / Kling 4.0 / MAGI-2)
   → Ledger-backed resumability (never double-charge completed clips)
   ↓
5 Assembly & Delivery (assemble.py → huantou/tighten.py → deliver.py)
   → Neutral master FULL.mp4 → JianYing 5-track draft or subtitled final cut
```

---

## Quick Start

Requirements: **Python 3.10+, `requests`, `ffmpeg`/`ffprobe`**. All keys are read from environment variables or `~/.config/daihuo-fanpai/`:

| Item | Purpose | Setup |
|---|---|---|
| **Volcano Ark (Required)** | Seed 2.1 Pro video analysis | `export ARK_PLAN_KEY=...` or `ARK_API_KEY=...` |
| **Doubao ASR (Recommended)** | Ground-truth transcript alignment | `export VOLC_ASR_KEY=...` |
| **LibTV CLI (Primary Gen)** | Seedance 2.5 / Flash / Kling 4.0 / MAGI-2 | Install `~/.libtv/libtv` and run `libtv login web` |
| **Jimeng CLI (Optional)** | Fallback Seedance backend | `dreamina login` |
| **pyJianYingDraft (Optional)** | JianYing draft export (`--mode draft`) | Set `DAIHUO_JY_DRAFTS` |

```bash
python3 doctor.py            # fast preflight (optional: --av-probe for synthetic A/V perception test)
python3 project.py init "/path/to/target.mp4"
cd "/path/to/target_复刻"

python3 /path/to/daihuo-fanpai/seed_reverse.py src/target.mp4 --out shotlist.json
python3 /path/to/daihuo-fanpai/needed_assets.py shotlist.json
python3 /path/to/daihuo-fanpai/plan_segments.py shotlist.json assets.json --out segments.json --min-dur 4 --hard-max-cuts 4
python3 /path/to/daihuo-fanpai/gen_segments.py segments.json --clips clips --mm-backend libtv_flash --i2v-backend libtv_flash --concurrency 3
python3 /path/to/daihuo-fanpai/assemble.py segments.json clips --out 成片/FULL.mp4
python3 /path/to/daihuo-fanpai/deliver.py segments.json clips --mode draft
```

See [DESIGN.md](DESIGN.md) for architecture & JSON data contracts, [references/firstframe_guide.md](references/firstframe_guide.md) for canvas first-frame redraw principles, and [SKILL.md](SKILL.md) for agent instructions.

---

## Roadmap

- [ ] **Seed Audio 1.5 Fast-Dub Pipeline**: translate full source video into duration-locked target-language audio, strip the audio track, and time-align regenerated visual segments to original cut boundaries.
- [ ] **Pluggable Reverse-Engineering Backends**: add Gemini as an optional video analysis engine alongside Seed 2.1 Pro.
- [ ] **New Video Model Benchmarks**: ongoing evaluation of cost-effective 1080p / character-swap routes (e.g., MAGI-2).

## License

MIT · Copyright (c) 2026 wangcanyu
