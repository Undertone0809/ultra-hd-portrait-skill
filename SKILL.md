---
name: ultra-hd-portrait
description: "Generate, restore, retouch, and transfer wardrobes on portraits at true native ultra-high resolution without fake upscaling, plastic smoothing, or coarse synthetic pores. Provides lightweight intake defaults, native 2K/4K output sizing, an 8-module prompt system, regional oversampling budgets (q >= 1.0), and a mandatory 100% native-pixel crop QA workflow."
---

# Ultra-HD Portrait Workflow

Produce native high-resolution portraits, restorations, and wardrobe transfers with strict facial identity preservation, realistic skin and fabric micro-detail, and 100% pixel-level quality verification. Designed to work across any modern image-capable model or tool (OpenAI GPT Image / ChatGPT, Gemini Image, Flux, local pipelines, or MCP image servers).

## 0. Quick Intake (Lightweight & Non-Blocking)

Before prompting, check whether the user already specified these five items. If anything is missing and the intent is ambiguous, ask **at most one brief question**; otherwise apply the smart defaults below and proceed without stalling:

| Item | Options | Smart Default |
|---|---|---|
| **Task mode** | `Restore` (native high-res repair) · `Wardrobe` (reference outfit transfer) · `Portrait` (single-subject editorial) · `Redraw` (identity-preserving pose/scene change) | Infer from inputs (`Restore` for one photo to sharpen/clean; `Wardrobe` for subject + outfit reference; `Portrait` for text-to-image) |
| **Reference asset type** | `Single portrait` · `Headshot + headless turnaround sheet` | `Single portrait`; for multi-angle character consistency, use a left-side high-res front headshot paired with deliberately headless front/side/back full-body views on the right |
| **Skin finish** | `Natural set makeup` (finely milled translucent setting powder over even foundation) vs `Bare natural skin` (unretouched natural texture) | Match the source image; default to `Natural set makeup` if unspecified |
| **Aspect ratio & tier** | `9:16`, `3:4`, `2:3`, `1:1`, `16:9` at `2K` (fast iteration) or `4K` (final delivery) | Keep source aspect ratio (or `3:4` for new portraits) at the highest native resolution supported by the active backend |
| **Image backend** | Any connected image generation/editing tool, API, or local workflow | Auto-detect the active tool; if none is available, output the assembled prompt, sizing plan, and 100% QA checklist ready to run |

## 1. Quality Priority Hierarchy

| Priority | Goal | Hard Standard |
|---|---|---|
| **P0** | Identity & content fidelity | Face geometry, eye spacing, eyelid folds, nose, lips, expression, and gaze must not drift; unaltered clothing, framing, and pose stay intact |
| **P1** | True effective resolution & global sync | 100% zoom reveals real, continuous structure (hair strands, lashes, lip lines, fabric weave, stitching); **never** fake sharpness with bicubic resizing or aggressive unsharp masks; hair, hands, and garments must not look noticeably softer than the face |
| **P1** | Natural skin finish | Keep face and body skin controls separate: avoid enlarged pores, artificial stippled grain, greasy shine, and waxy airbrushed blur |
| **P2** | Photographic coherence | Light direction, optical depth of field, contact shadows, and garment tension folds match the scene physically |
| **P3** | Delivery spec | Deliver a single standalone lossless PNG (never a collage); never pad bit depth, inject noise, or inflate pixel dimensions artificially |

## 2. Native High-Resolution Parameters & Reference Hygiene

### Output Settings (Backend-Agnostic)

- Request the highest native quality setting available in the active backend (`high` / `max`, lossless PNG export, `count = 1` per inspection pass).
- Avoid chained lossy JPEG re-saves between passes.
- Align target width and height to multiples of 16 when required by the model or pipeline, staying within the backend's native pixel ceiling:

| Aspect Ratio | 2K Draft / Fast Iteration | 4K Native Final (Recommended) | Typical Use |
|---|---|---|---|
| `9:16` | `1152x2048` | `2160x3840` | Full-body vertical portrait / video keyframe |
| `3:4` | `1536x2048` | `2480x3312` | Social vertical portrait / lookbook |
| `2:3` | `1360x2048` | `2336x3520` | Editorial half-body or full-body portrait |
| `1:1` | `2048x2048` | `2880x2880` | Avatar / regional crop / 2x2 styling study |
| `16:9` | `2048x1152` | `3840x2160` | Widescreen still / character turnaround |

> If your active model uses fixed resolution tiers instead of arbitrary dimensions, choose the closest native high-resolution tier with matching orientation—do not upscale a low-resolution output afterward and label it 4K.

#### File-Size Shorthand (`~10 MB` / `~20–30 MB`)

When a user asks for a `~10 MB`, `~15–20 MB`, or `~25–30 MB` lossless PNG, treat it as an **effective detail-density target**, never a byte-padding quota:

- **`~10 MB` lossless PNG** -> single-pass native 4K (`2160x3840` / `2480x3312`) when face width `>= 350 px`.
- **`~15–20 MB` lossless PNG** -> semantic regional oversampling (`q >= 1.0`) with local registration and Smoothstep blending for low-res sources (`< 220 px` face width).
- **`~25–30 MB` lossless PNG** -> finer multi-tile regional oversampling maintaining `q >= 1.0` at a higher target canvas scale.
- **Never** fake file size via bicubic upscaling, synthetic noise injection, or 16-bit padding (consistent with P3).

### Reference Image Hygiene

1. **Assign explicit roles at the start of the prompt** so outfit or style references never overwrite facial geometry.
2. **Always source from original lossless files** rather than compressed chat thumbnails or failed prior generations.
3. **Character turnaround best practice (Headshot + Headless 3-View Turnaround)**: when creating or feeding multi-angle character sheets, place **one high-resolution front headshot on the left** and **deliberately headless front/side/back full-body views on the right**. Removing the tiny heads from the full-body turnaround panels prevents the model from averaging down facial detail and keeps its facial sampling weight concentrated on the headshot.

## 3. End-to-End 5-Step Workflow

### Step 1 · Classify the Task & Lock Reference Roles

- **Restore**: Single-image native recovery. Resolve optically plausible detail only inside the focal plane; preserve framing, proportions, expression, and background bokeh. Trim only explicit solid-black screenshot borders—never crop a full-body photo into a close-up.
- **Wardrobe (two-stage recommended)**: Lock garment cut, neckline, length, drape, and contact shadows first (Stage 1); if 100% inspection shows soft fabric or facial detail, run a high-res restoration pass or regional reconstruction (Stage 2). Explicitly define `Reference 1 = identity, pose, hands, lighting, environment` and `Reference 2 = garment cut, color, and fabric only`.
- **Portrait / Redraw**: Lock identity landmarks, camera perspective, and lighting geometry first, then refine skin and textile micro-structure.

### Step 2 · Assemble the Modular Prompt

Read [references/prompt-modules.md](references/prompt-modules.md) and combine **only the modules that actually appear in the image**. Do **not** dump every material keyword into one prompt, and do **not** pad prompts with vague quality spam (`8K, masterpiece, ultra realistic, hyper detailed`) that triggers over-sharpening and noisy pores:

1. **Task spine** (pick one: `Restore`, `Wardrobe`, `Portrait`, `Redraw`, or `Region`)
2. **Facial landmark anchors** (visually inspect the source first and name drift-prone traits: hair clips, part side, eyelid crease, lip shape, closed-mouth vs tooth exposure)
3. **Skin, eye, and hair modules** (select set-makeup vs bare-skin face finish, keep body skin separate, enforce scene-consistent catchlights)
4. **Visible material anchors only** (cotton, silk/chiffon, satin, jacquard, knit/mohair, lace, denim, pearls/jewelry, leather, sequins, hands & held objects)

### Step 3 · Generate at Native High Resolution

1. Run a single generation (`count = 1`) at the target native resolution and high-quality tier.
2. Wait for completion and inspect the **actual decoded file dimensions and byte size** on disk. If a job status is uncertain, check its status before retrying—never spam duplicate generations blindly.

### Step 4 · Single-Pass Native 4K vs. Regional Rebuild Decision

Use the face width in pixels as the primary decision threshold before committing to multi-tile compositing:

| Condition | Recommended Path | Why |
|---|---|---|
| **Face width `>= 350 px`** (e.g., half-body/medium portraits or native 4K `9:16` full-body where the face spans ~400 px) | **Single-pass native high-res** | Enough native pixel budget for crisp facial micro-detail while avoiding compositing seams and extra generation cost |
| **Face width `< 220 px`** (e.g., low-res legacy restoration or distant full-body mirror shots) | **Semantic regional oversampling** (`q >= 1.0`) | Single-pass pixel budget cannot resolve coherent lashes, hair strands, and fabric weave simultaneously |
| **Borderline `220–349 px`** | **Single-pass native 4K first** | Escalate to regional reconstruction only if 100% pixel crops fail sharpness checks |

When regional reconstruction is triggered, follow [references/regional-hd-and-qa.md](references/regional-hd-and-qa.md):

- Split by photographic semantics (Head / Neck & Jewelry / Upper / Hands / Lower / Accessories) with **15%–25% overlap**—never cut through hands, necklaces, or hairlines.
- Maintain regional sampling coverage `q = min(W_gen / W_crop, H_gen / H_crop) / S >= 1.0`.
- Register each pass strictly to the original image geometry, match local color/exposure, and feather-blend along low-texture seams.

### Step 5 · Mandatory 100% Native-Pixel Crop QA Gate

Standard chat previews and thumbnails (typically <= 1024 px on the long edge) hide softening, halos, and pore artifacts and **cannot substitute for 100% pixel inspection**. Extract native 1:1 PNG crops (512–1024 px) — and optionally stitch them into a single 1:1 contact sheet — using `scripts/inspect_hd.py`:

```bash
# Probe exact pixel dimensions & size, extract 1:1 preset crops, and build a 2x2 QA contact sheet
python3 scripts/inspect_hd.py --file /path/to/output.png --out-dir /tmp/hd_qa \
  --presets face,upper,lower,center --contact-sheet /tmp/hd_qa/qa_contact_sheet.png

# Or inspect exact coordinates (WxH+X+Y) and verify regional coverage q
python3 scripts/inspect_hd.py --file /path/to/output.png --out-dir /tmp/hd_qa \
  --rois 768x768+640+320 768x768+580+1120 \
  --contact-sheet /tmp/hd_qa/qa_contact_sheet.png \
  --coverage 900 1200 1536 2048 1.5
```

Inspect every crop visually against the 8-zone rubric and veto triggers in [references/regional-hd-and-qa.md](references/regional-hd-and-qa.md):

- **Hard veto triggers**: identity drift, shifted gaze or smile, altered garment cut, extra/fused fingers, coarse artificial pores, waxy smoothing, white hair halos, broken jewelry strands, or visible composite seams.
- **Rework rule**: always rework from the **original source image or raw source crop**—never feed a drifted or blurry generation back into another pass.
- **Honesty cap**: if drift persists after 2 rework rounds, stop and report the exact residual discrepancy rather than presenting a compromised result as clean.

## 4. Delivery Checklist

- Deliver a standalone lossless PNG (no watermarks, collages, or accidental downscaling).
- Report concisely:
  - Measured dimensions (`WxH`) and file size (`MB`)
  - Backend / model, quality tier, and whether single-pass or regional compositing was used
  - 100% crop QA result across core zones (explicitly naming any minor residual flaw and its location)
- Delete temporary QA crop directories after review.
