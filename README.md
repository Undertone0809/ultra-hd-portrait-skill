# Ultra-HD Portrait Skill

An agent skill for generating, restoring, and transferring wardrobes on portraits at true native ultra-high resolution—without fake upscaling, plastic smoothing, or coarse synthetic pores.

> **Technical Report:** [English](docs/technical-report.md) | [简体中文](docs/technical-report.zh-CN.md)

Works across **Claude Code**, **OpenAI Codex**, **Cursor**, **Gemini CLI**, **ChatGPT / GPT Image**, **Gemini Image**, and local image pipelines.

## Why This Skill Exists

Most "4K" AI portrait workflows fail in predictable ways:

- **Fake resolution:** resizing a soft image or spamming `8K, masterpiece, ultra realistic` adds harsh edge halos instead of real hair strands, eyelashes, or fabric weave.
- **Skin artifacts:** mixing facial makeup cues with body skin cues creates either cratered synthetic pores or waxy airbrushed plastic.
- **Thumbnail blindness:** reviewing a downscaled preview (<= 1024 px) hides facial drift, broken jewelry chains, and blurry garments.

This skill replaces guesswork with four concrete engineering rules:

1. **Native High-Resolution Parameters** — aspect-ratio sizing matrix (2K iteration / 4K final), lossless PNG delivery, headshot + headless 3-view turnaround sheet hygiene, and strict reference-role separation.
2. **8-Module Prompt System** — composable task spines (`Restore`, `Wardrobe`, `Portrait`, `Redraw`, `Region`), facial landmark anchors, separate face/body skin finish modules, and 11 material-specific micro-texture anchors.
3. **Regional Oversampling Coverage (`q >= 1.0`)** — practical single-pass vs. regional thresholds (`>= 350 px` face width single-pass native 4K; `< 220 px` semantic regional rebuild), 15%–25% overlap, and a quantitative coverage check `q = min(W_gen / W_crop, H_gen / H_crop) / S >= 1.0`.
4. **100% Native-Pixel Crop QA Gate** — a zero-dependency Python helper (`scripts/inspect_hd.py`) that probes exact decoded dimensions, extracts lossless 1:1 PNG crops, and optionally stitches a 2x2 native-pixel contact sheet for 8-zone visual verification before delivery.

## Technical Report

This repository ships with the full bilingual engineering report documenting the methodology, empirical 1:1 native-pixel comparisons, semantic tile partitioning and regional sampling coverage (`q`), local registration and Smoothstep blending parameters, positive vs. failure-mode skin prompt tests, field rules for native 4K full-body shoots and single-headshot plus headless 3-view character sheets, and the 12-item QA checklist with automatic-rejection red lines:

- **[English Technical Report](docs/technical-report.md)** — complete report with the full English figure set (`docs/assets/en/`).
- **[简体中文技术报告](docs/technical-report.zh-CN.md)** — 完整中文技术报告，附全套中文实测与架构配图（`docs/assets/zh/`）。

## Installation

### Option 1: One-Command Install via `skills` CLI (Recommended)

```bash
npx skills add Undertone0809/ultra-hd-portrait-skill
```

### Option 2: Manual Install (Claude Code / Codex / Universal `.agents`)

```bash
# Claude Code
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.claude/skills/ultra-hd-portrait

# OpenAI Codex
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.codex/skills/ultra-hd-portrait

# Shared agents directory
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git ~/.agents/skills/ultra-hd-portrait
```

### Option 3: Web Chat (ChatGPT / Gemini / Claude Web)

Upload `SKILL.md` together with `references/prompt-modules.md` and `references/regional-hd-and-qa.md` to your project or conversation instructions, then describe your portrait task.

## Quick Usage Examples

Once installed, prompt your agent naturally. The skill includes a lightweight intake with sensible defaults so it will not stall on trivial details:

- **Native photo restoration:**
  > Use `ultra-hd-portrait` to restore `portrait.png` at native 4K (`3:4`), keeping her exact expression, natural set-makeup skin finish, and knit sweater texture. Verify 100% pixel crops before delivering.
- **Reference wardrobe transfer:**
  > Use `ultra-hd-portrait` to put the silk blouse from `outfit.png` onto the subject in `subject.png` (`9:16`, 4K). Keep `subject.png`'s exact face, hands, and lighting, and inspect 100% crops of face, collar, and cuffs.
- **Editorial portrait generation:**
  > Use `ultra-hd-portrait` to generate a `2:3` editorial window-light portrait with bare natural skin texture and woven linen fabric detail, then run the 8-zone 100% QA check.
- **Pose / scene redraw:**
  > Use `ultra-hd-portrait` to redraw `subject.png` in a sunlit cafe setting while strictly preserving her facial landmarks, hair part side, and accessories.

## Local 100% Pixel QA Helper (`scripts/inspect_hd.py`)

Requires **Python 3.9+** and **`ffmpeg` / `ffprobe`** in `PATH` (zero third-party Python dependencies).

```bash
# 1. Inspect real decoded resolution, pixel format, and file size
python3 scripts/inspect_hd.py --file ./output.png

# 2. Extract lossless 1:1 PNG crops (768x768 default) and stitch a 2x2 QA contact sheet in one command
python3 scripts/inspect_hd.py --file ./output.png --out-dir ./qa_crops \
  --presets face,upper,lower,center --contact-sheet ./qa_crops/contact_sheet.png

# 3. Extract custom coordinates (WxH+X+Y), customize preset window size (512-1024 px), or output only a contact sheet
python3 scripts/inspect_hd.py --file ./output.png --window 1024 \
  --presets face,upper --rois 768x768+640+320 --contact-sheet ./qa_contact_sheet.png

# 4. Check regional oversampling coverage q = min(W_gen/W_crop, H_gen/H_crop) / S before compositing
python3 scripts/inspect_hd.py --coverage 900 1200 1536 2048 1.5
```

Example JSON output:

```json
{
  "coverage": {
    "w_crop": 900.0,
    "h_crop": 1200.0,
    "w_gen": 1536.0,
    "h_gen": 2048.0,
    "scale": 1.5,
    "q": 1.138,
    "meets_target_q_ge_1": true
  }
}
```

## Repository Structure

```text
ultra-hd-portrait-skill/
├── SKILL.md                         # Core skill instructions, Quick Intake & 5-step workflow
├── references/
│   ├── prompt-modules.md            # 8-module prompt library & 11 material anchors
│   └── regional-hd-and-qa.md        # Oversampling budget (q >= 1.0), blending & 8-zone QA rubric
├── scripts/
│   └── inspect_hd.py                # Zero-dependency ffprobe/ffmpeg 1:1 pixel QA helper
├── docs/
│   ├── technical-report.md          # Full English technical report
│   ├── technical-report.zh-CN.md    # Full Simplified Chinese technical report
│   └── assets/
│       ├── en/                      # 9 English high-res figures for technical-report.md
│       └── zh/                      # 9 Chinese high-res figures for technical-report.zh-CN.md
├── README.md
└── LICENSE                          # MIT
```

## License

MIT — see [LICENSE](LICENSE).

## Community

[![LINUX DO](https://img.shields.io/badge/LINUX_DO-Community-111827?style=flat-square)](https://linux.do) · [LINUX DO](https://linux.do)
