# Technical Report: Scaling AI Portrait Restoration & Generation Past 4K

> **Language:** **English** | [简体中文](technical-report.zh-CN.md) · [← Back to Repository README](../README.md)

This report documents the methodology, empirical measurements, failure analysis, and quality-assurance boundaries behind [`ultra-hd-portrait-skill`](../README.md), including how semantic regional oversampling (`q >= 1.0`) breaks past single-pass 4K model ceilings to scale portraits on demand to **4K (`~10 MB`), 8K (`~30 MB`), and 16K (`~100 MB+`)** lossless PNGs.

![Full portrait on the left with 3-tier facial skin and eyelash progression on the right: 1.84 MB original, 10.85 MB single-pass native 4K, and 28.11 MB semantic regional oversampling master](assets/en/fig0_tier_progression.png)
*Hero Figure: Same source photograph (`1189 × 2077`, `1.84 MB` JPEG) scaled across three real measured detail tiers: **1.84 MB Original** → **10.85 MB Single-Pass Native 4K** (`2176 × 3808`) → **28.11 MB 3-Tile Semantic Regional Oversampling Master** (`3680 × 6432`, face coverage `q = 1.16`, shown at 1:1 native pixels). Full tile coordinates and registration residuals are documented in Section 2 (Case C).*

A while back, I needed to restore a vertical mirror selfie. The original file was `706 × 1536`, and after cropping the top and bottom black bars, the usable frame was only `706 × 1254`. On the first pass, I took a shortcut: I ran a single full-frame AI pass at `850 × 1850`, interpolated it up to `3529 × 7680`, and saved a `16.7 MB` PNG. The file size looked convincing and the thumbnail looked sharp, until I opened it at 100% zoom and saw the eyelashes and iris still collapsed into a soft blur.

After running dozens of 4K full-body portrait shoots and batch wardrobe-replacement pipelines since then, the pattern is clear. When AI portrait restoration fails, either zooming in exposes a giant blurry upscale, aggressive prompts leave sandpaper skin and coarse pores, or the output quietly turns into a different person. Almost every failure traces back to skipping a few concrete engineering steps: mistaking interpolated pixels for real structure, dumping `8K / hyper detailed` into prompts, trusting previews compressed down to `1024 px`, and failing to separate cases where a single native 4K pass is enough from cases that require semantic tile reconstruction.

![100% native-pixel 3-way comparison of the same eye and beauty-mark region: downsampled input, 4x Bicubic interpolation, and native high-pixel reconstruction](assets/en/fig1_strategy_compare.png)
*Figure 1: 100% native-pixel three-way comparison of the same eye and beauty-mark region (from a `640 × 640` crop of a `2176 × 3808` portrait photograph).*

Figure 1 shows the gap at 1:1 native pixels. Downsampling to `160 × 160` on the left reduces the eyelashes, iris, and beauty mark to flat color blocks. Upscaling back to `640 × 640` with standard `4× Bicubic` in the middle multiplies the pixel count by 16 and inflates the file size, yet the lashes and iris stay smeared. Only the native high-pixel or regional reconstruction on the right resolves individual tapered eyelashes, radial iris fibers, a crisp beauty mark, and fine soft-matte setting-powder microtexture at 100% zoom.

One boundary has to be stated up front: AI reconstructs visually and optically plausible structure. You can never prove that every reconstructed hair strand matches the exact configuration at the moment the shutter clicked.

After that first blurry upscale, I rebuilt old-photo restoration as an engineering pipeline: generate a full-frame base pass to anchor global lighting, crop by semantic body regions for independent reconstruction, align each tile via local registration and low-frequency color matching, feather the blend boundaries, and inspect 1:1 native-pixel slices. That restoration run took 7 minutes 31 seconds and produced two deliverables that hold up at 100% zoom:

- **Mirror selfie**: `706 × 1254` usable original to `2118 × 3762` final output (`17.77 MB` PNG)
- **Seated dining-table portrait**: `1024 × 1536` original to `2240 × 3360` final output (`16.42 MB` PNG)

To be equally candid about their scope: both deliverables are regional generation plus local compositing results. Non-core background areas still undergo resampling, so they should not be labeled as single-pass native full-frame 4K outputs. Even so, for restoring low-resolution portraits without drifting the subject's face into a stranger, this pipeline is far more reliable than forcing an 8K upscale.

The sections below lay out the full method alongside lessons from recent 4K full-body shoots and multi-angle identity-lock runs: semantic crop coordinates, the pixel-budget formula, registration and blending parameters, tested English prompt modules with failure counterexamples, a local 1:1 QA script, and the open-source skill packaged in this repository.

---

## 1. Quality Priorities: Defining Pass Criteria Before Running Models

Most people start tweaking parameters, swapping models, or stacking prompt keywords before defining what counts as a passing image. Without a fixed evaluation order, running ten blind retries still leaves you guessing which output is safe to ship.

In production, I rank portrait quality strictly from P0 to P3. If an earlier tier fails, nothing below it can save the image:

| Priority | Core Objective | Hard Acceptance Requirement |
| --- | --- | --- |
| P0 | Facial identity | Facial features, expression, face shape, gaze direction, smile, and tooth exposure cannot visibly drift |
| P0 | Content fidelity | Garment design, pose, body proportions, and framing remain intact (unless wardrobe replacement is explicitly requested) |
| P1 | Effective resolution | Coherent structural detail holds up at 100% zoom, with no inflated empty pixels |
| P1 | Layered natural skin texture | Powdered makeup on the face shows fine setting-powder texture, while neck, arms, and body retain natural skin grain |
| P1 | Global sharpness coherence | Hair, fabric weave, hands, and accessories cannot lag visibly behind the sharpness of the face |
| P2 | Photographic realism | Original lighting direction, depth-of-field falloff, and physical material reflections remain intact |
| P3 | File specification | Standalone lossless PNG by default (`~9–11 MB` for single-pass native 4K, `~15–20 MB` for restored low-res photos, `~25–35 MB` for 8K-class regional masters, `~100 MB+` for 16K fine-tile archival masters); strictly real `q >= 1.0` structural detail, never collages or artificial byte padding |

Global sharpness coherence is the tier people overlook most often. Many one-click enhancers focus almost exclusively on the face. Viewed on a large monitor, the face looks like it came from a full-frame camera while hair tips, jewelry, and the collar still look like a fifth-generation compressed repost.

One rule overrides everything else: any sharpness gained by quietly swapping the subject's face is a failed run.

---

## 2. Semantic Tile Partitioning and Regional Sampling Coverage `q`

When a single full-frame generation cannot sustain local detail (typical for low-resolution old photos or wide selfies), you have to reconstruct by tiles. The worst way to tile a portrait is a mechanical 3×3 grid script. Hard grid cuts slice right through an eye, split a bag chain in two, and offset raised fingers across tile seams so no downstream blend can hide the artifact.

Partition by semantic object and photographic structure instead:

- `Head`: complete hairstyle, face, ears, chin, and upper neck (if a hand rests near the face, include the hand in the same tile)
- `Neck`: necklace, collarbone, neckline, and adjacent shoulder area
- `Upper`: shoulders, arms, and primary garment body
- `Hands`: full fingers and their exact contact with held objects
- `Lower`: waist, garment folds, skirt hem, and legs
- `Accessories`: handbags, shoes, jewelry, and other high-frequency details
- `Background`: original depth-of-field continuity and environmental fill as needed

Leave a default `15%–25%` overlap between adjacent tiles. Whenever a boundary approaches hands, necklaces, necklines, or continuous fabric patterns, widen the overlap rather than cutting through an intact element. The rule is simple: **the same eye, the same hand, and the same bag chain must belong wholly to one tile, with blend seams pushed out to smooth, low-texture surfaces.**

![Semantic tile partitioning on a 4K full-body portrait with 22%-25% overlap bands and three 100% native-pixel crops on the right](assets/en/fig2_tile_partition.png)
*Figure 2: Semantic tile partitioning on a `2160 × 3840` 4K full-body photograph, showing `22%–25%` overlap bands and three 100% native-pixel close-ups on the right.*

Figure 2 illustrates semantic partitioning on a `2160 × 3840` 4K full-body shot:

- **A1 `Head & Hand` (blue box)**: encloses the full face, both ears, the backlit hairline, and all five fingers of the raised right hand brushing the hair. The blend seam clears eyelashes, the beauty mark, and fingertips, retreating into the low-texture neck and shoulder area.
- **A2 `Upper & Knit` (green box)**: shares roughly `22%` (`240 px`) of vertical overlap with A1 across the low-texture neck and shoulder zone to eliminate luminance steps near the neckline and collarbone. It keeps the baroque pearl pendant necklace, cream spaghetti straps, continuous yarn loops of the light-gray ribbed knit, and matte four-hole buttons intact inside one tile.
- **A3 `Lower & Bag` (orange box)**: shares roughly `25%` (`300 px`) overlap with A2 across the waist and wrist, keeping the cream pleated skirt hem, all five fingers of the left hand, and the quilted pearl-chain bag inside a single tile without cutting across the wrist, fingers, or chain.

Figure 2 demonstrates the partitioning rule visually. The two tables below give the exact crop coordinates and pixel budgets from my two restored low-resolution portraits (coordinates follow top-left origin `x, y, width, height`).

**Case A: Full-body mirror selfie** (usable original `706 × 1254`, final deliverable `2118 × 3762`, scale `S = 3×`)

| Region | Source Crop (`x, y, w, h`) | Actual Model Output | Engineering Role |
| --- | --- | --- | --- |
| Full canvas | `0, 0, 706, 1254` | `941 × 1672` | Anchors global lighting, color balance, and overall framing |
| A1 Head, phone, necklace | `220, 221, 280, 336` | `1145 × 1374` | Occupies only `840 × 1008` in the final canvas, gaining downsampling sharpness |
| A2 Upper body, garment, hands | `131, 414, 442, 544` | `1131 × 1391` | Preserves arm anatomy and upper-garment structure |
| A3 Lower body, skirt hem | `182, 744, 408, 510` | `1122 × 1402` | Overlaps A2 by `214` source pixels so the hand holding the skirt stays unbroken |

**Case B: Seated dining-table portrait** (original `1024 × 1536`, final deliverable `2240 × 3360`, scale `S ≈ 2.19×`)

| Region | Source Crop (`x, y, w, h`) | Actual Model Output |
| --- | --- | --- |
| Full canvas | `0, 0, 1024, 1536` | `1024 × 1536` |
| B1 Hair, face, hand, necklace | `312, 312, 464, 696` | `1024 × 1536` |
| B2 Arms, dress | `256, 800, 640, 560` | `1341 × 1173` |
| B3 White clutch bag | `0, 1136, 460, 400` | `1345 × 1169` |

Row A1 in Case A explains why tiling works. The source crop is only `280 × 336`, yet the model generates `1145 × 1374` for that region alone. Placed back onto the `3×` target canvas, the head occupies only `840 × 1008`. Instead of being stretched, it gets downsampled with headroom to spare.

To replace guesswork about target scale and crop size, I track a simple metric called **regional sampling coverage** $q_i$:

$$
q_i = \frac{\min(W_{gen}/W_{crop},\; H_{gen}/H_{crop})}{S}
$$

Here $W_{gen}$ and $H_{gen}$ are the width and height returned by the model for tile $i$, $W_{crop}$ and $H_{crop}$ are the width and height of the source crop box, and $S$ is the final output scale relative to the original image.

The engineering threshold is straightforward: **keep $q_i \ge 1.0$ (or very close to `1.0`) for every priority region.** Plugging the mirror selfie numbers into the formula makes the failure mode obvious:

![Regional sampling coverage q comparison for the mirror selfie at 3.0x reasonable scale versus 5.9x forced overscaling](assets/en/fig3_pixel_budget.png)
*Figure 3: Regional sampling coverage $q$ on the mirror selfie comparing a `3.0×` target (`2118 × 3762`) against a forced `5.9×` upscale (`4165 × 7399`).*

At a balanced `3.0×` output (`2118 × 3762`), A1 Head hits $q = 1.36\times$, A2 Upper reaches `0.85×`, and A3 Skirt reaches `0.92×`. The core subject clears the detail bar while the `0.44×` full canvas handles only global lighting and background fill. Push the same tiles to `5.9×` (`4165 × 7399`) and the full canvas drops to `0.23×`, A1 Head falls to `0.69×`, A2 drops to `0.43×`, and A3 falls to `0.47×`. Every tile sinks below `1.0`, guaranteeing a massive, soft file.

When $q_i$ comes out too low on a key region, there are only two real fixes: tighten the crop box around that region, or reduce the final output scale $S$. Keep one caveat in mind: $q_i$ only tells you whether the pixel budget is sufficient. Sufficient pixels do not guarantee that facial identity held or that textures look optically real.

### Breaking the 4K Ceiling: Empirical 3-Tier Benchmark (Case C) and Scaling to 8K / 16K

The same $q_i \ge 1.0$ inequality explains why single-pass 4K is **not** a hard ceiling. Once you control semantic partitioning and tile coverage, resolution becomes an on-demand dial: to reach a higher canvas scale $S$ (such as an `~30 MB` 8K-class master or a `~100 MB+` 16K archival master), tighten each semantic source crop $(W_{crop}, H_{crop})$ so that every tile still receives a full native 4K generation budget with $q_i \ge 1.0$.

To verify that this produces genuine optical micro-detail rather than inflated pixels, we ran a controlled three-tier benchmark on the exact same `1189 × 2077` (`1.84 MiB` JPEG) portrait (visualized at 1:1 native pixels in the Hero Figure at the top of this report):

- **Tier 1 · Original**: `1189 × 2077` JPEG (`1.84 MiB`). Looks clean at standard screen size, yet lashes, iris fibers, and cheek texture soften immediately under close magnification.
- **Tier 2 · Single-Pass Native 4K**: `2176 × 3808` RGB24 lossless PNG (`10.85 MiB`, scale `S = 1.83×`). Clean single-pass jump in clarity with zero compositing seams, though zooming further (`1.69×`) still reveals slight 4K-ceiling softness in the iris and skin micro-grain.
- **Tier 3 · 3-Tile Semantic Regional Oversampling Master (8K Class)**: `3680 × 6432` RGB24 lossless PNG (`28.11 MiB` / `29.47 MB` SI, scale `S = 3.10×`, 5-level Laplacian Pyramid Smoothstep blending). Every semantic tile was generated independently from the original `1.84 MiB` source at `quality="max"` (`gpt-image-2.6-sunburst`), exceeding $q \ge 1.0$ across all foreground zones:

**Case C: Three-Tile Regional Oversampling Past 4K** (source `1189 × 2077`, final deliverable `3680 × 6432`, `28.11 MiB` lossless PNG, `S = 3.10×`)

| Region | Source Crop (`x, y, w, h`) | Native Model Output | Coverage $q_i$ | Registration Residual |
| --- | --- | --- | --- | --- |
| C1 Head, eyes, beauty mark, earrings, backlit hair | `306, 188, 749, 856` | `2688 × 3072` (`10.84 MiB`) | **`1.16`** | `(0.08, 0.66) px` (`corr = 0.9895`) |
| C2 Neck, intact baroque pearls, straps, hand & cuff (`167 px` overlap with C1) | `0, 877, 1088, 703` | `3568 × 2304` (`11.91 MiB`) | **`1.06`** | `(2.16, 1.81) px` |
| C3 Lower ribbed knit cardigan & arms (`222 px` overlap with C2) | `0, 1358, 1088, 719` | `3536 × 2336` (`13.64 MiB`) | **`1.05`** | `(0.26, 0.01) px` |

At 1:1 native pixels on the `28.11 MiB` master, radial amber iris fibers, individual upper and lower lash roots, fine matte-makeup skin microtexture around the beauty mark, and sunlit stray hair strands separate cleanly beyond what single-pass 4K can resolve, with zero plastic glare and zero visible neck or knit seams. Extending the exact same rule to finer overlapping tiles (for example `6–9` semantic tiles at `S ≈ 6×`, keeping every tile at $q_i \ge 1.0$) scales cleanly to **`16K` (`~100 MB+`)** print and archival canvases without ever resorting to bicubic inflation or synthetic grain.

---

## 3. Local Registration, Low-Frequency Color Matching, and Feathered Blending

Generating crisp tiles is only half the work. Compositing independently generated crops back onto a full canvas usually breaks in one of three ways: slight geometric drift makes the face feel subtly off, tile borders show a faint brightness or tint step, or overlapping hair produces ghosting along the seam.

Before touching compositing code, define how much freedom the model is allowed at each facial layer:

| Control Layer | Covered Elements | Permitted Variation |
| --- | --- | --- |
| Geometry | Face contour, eye spacing, nostril width, chin, relative feature placement | Very low |
| Expression | Gaze direction, eyelid opening, smile curvature, degree of tooth exposure | Very low |
| Micro-texture | Eyelashes, individual hair strands, lip lines, fine foundation/powder grain | Plausible reconstruction allowed |

One practical safeguard for dual-reference wardrobe swaps: explicitly lock the authority of each reference image in the prompt so the garment model's face and body proportions never bleed into the target subject. If the original face is already sharp, the safest path is to keep the original face pixels directly and redraw only the garment and occlusion boundaries.

The complete compositing pipeline I use to stitch reconstructed tiles back into the base canvas looks like this:

![End-to-end engineering pipeline for semantic tiling, local registration, low-frequency color matching, blending, and 100% QA](assets/en/fig4_registration_pipeline.png)
*Figure 4: Complete production pipeline from semantic tile reconstruction through local registration, low-frequency color matching, feathered blending, and 100% QA.*

In pseudocode, the core routine comes down to four operations:

```text
reference = original_crop
candidate = generated_crop

flow = estimate_local_displacement(reference, candidate)
aligned = warp(candidate, flow)

color_delta = lowpass(reference - aligned)
corrected = aligned + color_delta

result = mask * corrected + (1 - mask) * previous_canvas
```

In my local C++ compositing tool, the following parameter set has proven stable across portraits without needing per-image retuning:

- **Luminance weights**: `0.27R + 0.61G + 0.12B`
- **Multi-scale blur radii**: `6, 3, 2, 1, 0` (4 iterations per standard scale, 2 iterations at the finest scale) for coarse-to-fine local optical flow estimation
- **Minimum local window radius**: `5` for facial regions, `8` for body and garment regions
- **Low-frequency luminance and color-matching radius**: `6–7` for the face, `10` for other regions, with a wide-area color correction radius of `21` (aligns broad exposure and tint shifts without touching high-frequency texture)
- **Final resampling and mask transition**: `Bicubic` resampling with `Smoothstep` feathering

Two hard red lines apply here:

First, local registration is strictly for fixing few-pixel micro-offsets. If visual inspection shows that eye shape, mouth corners, nose bridge, or jawline drifted noticeably in a generated tile, discard that tile and re-crop or regenerate. **Never try to warp a drifted face back into alignment.** Aggressive warping produces obvious liquify distortion.

Second, always rework from the original source crop. Never feed a failed generation back into the model for a second or third repair pass. Chained re-generations rapidly collapse skin and hair into synthetic plastic.

Once registration and low-frequency color matching pass, the final step removes tile borders using a Smoothstep blend weight:

$$
t = \text{clamp}\left(\frac{d - a}{b - a},\; 0,\; 1\right), \quad M = t^2(3 - 2t), \quad I_{out} = M \cdot I_{tile} + (1 - M) \cdot I_{base}
$$

Here $d$ is the distance from the current pixel to the tile boundary, and $[a, b]$ defines the transition band. A typical feather width sits around `32 px`, tuned slightly according to local texture density and nearby edges. Too narrow, and the seam reads like a pasted patch; too wide, and micro-structures from the base canvas and the new tile overlap into faint ghosting.

![Smoothstep blending weight curve and typical 32 px feather transition band](assets/en/fig5_smoothstep_blend.png)
*Figure 5: Smoothstep feathering weight curve and typical `32 px` transition band.*

If you want to push a local compositor one step further, upgrade single-band alpha feathering to **Laplacian Pyramid Blending**. Separating the blend by frequency lets low frequencies handle exposure, color temperature, and global lighting transitions, mid frequencies align facial contours and fabric folds, and high frequencies merge hair strands, weave, and specular glints cleanly without double edges.

---

## 4. Why `8K, masterpiece` Fails: Empirical Counterexamples and Modular Prompts

Engineering handles pixel budget and alignment, while prompts govern micro-texture and optical realism. Many workflows still append a string like `8K, masterpiece, ultra realistic, hyper detailed, sharp focus` at the end of a prompt, assuming stronger adjectives yield cleaner detail. Others swing the opposite way to avoid rough skin and add `beauty filter, porcelain smooth, glossy dewy shine`.

I ran both bad prompt patterns on the same high-resolution reference image and compared them at 100% native pixels against layered material control:

![Four-quadrant 100% native-pixel test of skin texture and specular control on the same subject](assets/en/fig6_skin_quadrant.png)
*Figure 6: Four-quadrant 100% native-pixel skin and specular comparison on the same subject. Top row: positive layered control (setting-powder face vs. natural neck skin). Bottom row: two common failure modes triggered on the same reference image.*

The bottom row of Figure 6 makes the trade-off concrete:

- **Bottom-left (oversharpened gritty grain)**: stacking `8K, masterpiece, ultra realistic, hyper detailed, sharp focus` gives the model no physical material constraint. It compensates by boosting local micro-contrast everywhere, turning fine foundation and setting powder into noisy grit and exaggerated pores.
- **Bottom-right (greasy waxy plastic)**: adding `beauty filter, porcelain smooth, glossy dewy shine` flattens skin microtexture across the board and paints artificial mirror-like specular sheen onto the cheekbones and nose bridge, producing a wax-figure finish.

In the passing top row, real photographic skin is **layered by anatomy**. The powdered face (top-left) retains subtle soft-matte powder microtexture under grazing light, delicate under-eye folds, and the real beauty mark, with restrained highlights. Below the jawline, the neck, collarbone, and arms (top-right) preserve natural bare skin grain and tonal transitions rather than carrying facial makeup smoothness across the body.

Reliable prompts follow an **eight-module structure** that explicitly separates task, reference authority, identity lock, geometry, material physics, lighting optics, artifact prevention, and output constraints:

```text
TASK
+ REFERENCE AUTHORITY
+ IDENTITY PRESERVATION
+ GEOMETRIC CONSTRAINTS
+ MATERIAL-SPECIFIC DETAIL
+ LIGHTING AND OPTICS
+ ARTIFACT PREVENTION
+ OUTPUT REQUIREMENTS
```

The English prompt blocks below are tested production templates ready to copy into your workflow and trim to match the frame.

### 1. Facial Identity Baseline Template

```text
Perform faithful photographic restoration of this
exact reference image.

Preserve the original person's identity, facial
geometry and natural asymmetries.

Match the exact face width, cheek fullness,
jawline, chin length, eye spacing, eyelid folds,
eyebrow shape, nose bridge, nostril width,
lip contours and mouth corners.

Preserve the original gaze direction, head angle,
expression, smile and degree of tooth exposure.

Do not enlarge the eyes, narrow the jaw,
reshape the nose, alter the age or apply
beautification filters.

Maintain the existing camera perspective,
framing, lighting direction and depth of field.
```

Before running any job, spend ten seconds studying the source photo to identify one or two fragile anchors and append them explicitly. If the subject has a small under-eye beauty mark, or is slightly squinting at a phone in a mirror with a relaxed smile showing a hint of upper teeth, state those exact details. Never paste smile cues onto a neutral closed-mouth studio portrait, or the model will force a smile onto the result.

### 2. Layered Skin Texture Templates: Powdered Face vs. Natural Body Skin

**Powdered face template:**

```text
Finely milled translucent setting powder over
a thin, natural layer of foundation.

Soft satin-matte skin finish with delicate
tonal variation visible through the makeup.

Extremely subtle natural skin microtexture
visible under grazing light.

Retain delicate under-eye folds, fine lip
lines and natural transitions around the
nose and cheeks.

Soft restrained highlights, realistic
subsurface color variation and smooth
tonal roll-off.

No enlarged pores, no artificial stippling,
no coarse grain, no greasy specular glare,
no waxy skin, no porcelain smoothing,
no invented freckles or blemishes.
```

**Body skin template (neck, collarbone, arms, shoulders, hands):**

```text
Natural fine skin texture on the neck,
collarbone, arms, shoulders and hands, with
subtle variations in skin tone and realistic
light response.

Preserve delicate skin folds around joints
and natural anatomical transitions.

No exaggerated pores, no artificial grain,
no excessive skin smoothing.
```

### 3. Eyes, Eyelashes, Eyebrows, and Hair Template

```text
Preserve the exact original iris diameter,
pupil position and gaze direction.

Retain physically coherent catchlights
matching the existing light sources.

Resolve individual tapered eyelashes with
natural variation in length, spacing and
direction.

Fine eyebrow hairs following their existing
growth pattern.

Resolve grouped hair strands with individual
fine flyaways, original hairline, natural
strand separation and realistic focus falloff.

No glassy eyes, duplicated catchlights,
artificially thick lashes, wire-like hair
or sharpening halos.
```

Avoid asking for "bright catchlights" by default. In dim indoor candids where no ring light or window sits in front of the subject, injecting two bright artificial specular dots breaks the scene's optical logic and immediately signals an AI edit.

### 4. Garment and Accessory Material Vocabulary (Select Only What Is Present)

Models readily hallucinate fabric physics, turning woven jacquard into flat prints or ribbed knitwear into moiré noise. Only include anchors for materials actually visible in the frame so unrelated texture cues never cross-contaminate:

| Material | Positive Anchors | Distortions to Block |
| --- | --- | --- |
| Cotton | `fine woven cotton, visible warp and weft` | Sandpaper-like coarse grain |
| Silk | `directional soft sheen, flowing folds` | Plastic glare |
| Satin | `anisotropic highlights, smooth satin weave` | Metallic sheen |
| Jacquard | `tone-on-tone woven motifs, subtle relief` | Flat printed patterns replacing woven relief |
| Knit | `connected yarn loops, consistent gauge` | Moiré artifacts, broken stitch loops |
| Lace | `continuous openwork pattern, stitched edges` | Random perforations, removed inner lining |
| Pearl | `soft nacreous reflection, contact shadows` | Duplicated/fused beads, broken strands |
| Leather | `natural fine grain, precise stitching` | Exaggerated cracked grain |
| Sequins | `individually attached sequins` | Global glitter noise |

Four complex materials fail most frequently in practice. Use these tested blocks directly when they appear in the shot:

**Floral jacquard dress:**

```text
Resolve the original ivory-on-ivory floral jacquard woven texture.
Preserve the exact motif scale, fabric weight, seam placement, folds and silhouette.
The woven pattern follows the curvature and tension of the fabric.
Subtle directional sheen reveals the weave without introducing printed patterns, extra embroidery, sequins or decorations.
```

**Lace:**

```text
Preserve the exact lace motif, openwork geometry, scalloped edges, stitching, underlying lining and original opacity.
The lace pattern must remain continuous across folds and curved surfaces.
Do not invent new openings, remove existing backing or alter the garment construction.
```

**Knitwear:**

```text
Resolve individual connected yarn loops with consistent stitch size, rib direction and realistic textile thickness.
The knit stretches naturally along actual tension points and compresses at folds.
No disconnected stitches, repeated artificial texture, moiré or oversharpened fibers.
```

**Pearls:**

```text
Preserve the exact number of strands, bead arrangement, clasp and pendant geometry.
Individual pearls show subtle nacreous reflections and small highlights consistent with the existing light sources.
Natural contact shadows between adjacent pearls, without duplication or deformation.
```

---

## 5. Decoupling Generation from QA: Local 1:1 Native-Pixel Inspection

Approving a portrait from a phone screen or an AI chat window guarantees missed defects.

There is a hidden trap most people overlook: **nearly all AI chat interfaces and multimodal vision APIs downsample large images to a long edge of `≤ 1024 px` before displaying or evaluating them.** At thumbnail resolution, mild waxy smoothing, hairline sharpening halos, broken knit loops, and clipped pearl bag handles vanish completely. The image looks clean in chat and falls apart the moment it opens on a 4K display or reaches a client.

Reliable QA separates generation from inspection and slices `512–1024 px` native 1:1 crops directly from the local file, checking three viewing scales:

1. **Fit to screen**: verify overall likeness at first glance, checking pose, garment silhouette, and global lighting coherence.
2. **100% native pixels (1 image pixel = 1 display pixel)**: inspect makeup finish, beauty marks, eyelashes, hairline, fabric weave, hand-object contact, and blend seams tile by tile. If you run a multimodal model for automated QA, feed it these local 1:1 crops rather than the full downscaled image.
3. **200% diagnostic zoom**: catch subtle defects easy to miss at 100%, including faint ghosting, bright hairline halos, and periodic repeating artifacts.

![Local scripts/inspect_hd.py 100% native-pixel QA slices: full thumbnail on the left and four 560x420 1:1 crops on the right](assets/en/fig_qa_slices.png)
*Figure 7: Local [`scripts/inspect_hd.py`](../scripts/inspect_hd.py) run on a `2160 × 3840` (`10.32 MB` lossless PNG), extracting four `560 × 420` 1:1 native-pixel QA slices.*

I packaged this inspection step into [`scripts/inspect_hd.py`](../scripts/inspect_hd.py) inside this repository. Four commands cover preset crops, custom ROI coordinates, lossless 2×2 contact sheets, and coverage $q$ checks:

```bash
# Extract 1:1 native-pixel QA crops using preset regions
python3 scripts/inspect_hd.py --file final.png --out-dir /tmp/hd_qa --presets face,upper,lower

# Extract exact regions of interest (format: WxH+X+Y)
python3 scripts/inspect_hd.py --file final.png --out-dir /tmp/hd_qa --rois 560x420+840+330 560x420+880+1040

# Combine four 1:1 native-pixel crops into a lossless 2x2 QA contact sheet
python3 scripts/inspect_hd.py --file final.png --presets face,upper,lower,center --contact-sheet /tmp/qa_sheet.png

# Compute regional sampling coverage q for a single tile
python3 scripts/inspect_hd.py --coverage 900 1200 1536 2048 1.5
```

Every deliverable goes through this **12-item mandatory QA checklist**:

1. **Facial feature fidelity**: check face shape, eye spacing, nostril width, mouth corners, and chin for any geometric drift
2. **Expression and gaze**: verify eyelid opening, gaze target, smile curvature, and tooth exposure
3. **Facial makeup finish**: check for coarse pores, waxy plastic texture, or unnatural oil glare
4. **Eyes and eyelashes**: check for doubled irises, duplicated catchlights, or clumped lashes
5. **Hair and hairline**: verify natural strand grouping with no wire-like edges or sharpening halos
6. **Body skin texture**: verify natural skin grain on neck, shoulders, and arms with no plastic smoothing
7. **Hands and interaction**: verify finger count, nail geometry, grip physics, and foreground/background occlusion
8. **Garment construction**: check neckline, sleeve length, hem length, seams, and fold direction
9. **Fabric and accessories**: check weave continuity and verify pearls, buttons, and pendants have no deformation or broken chains
10. **Blend zones**: inspect transition bands for hard seams, ghosting, local color shifts, or sudden sharpness drops
11. **Background and framing**: verify natural depth-of-field transition, subject framing, and spatial perspective
12. **Final deliverable file**: reopen the exact file intended for delivery and confirm resolution, file size, and 100% clarity firsthand

The **7 automatic-rejection red lines** below allow zero exceptions. Hitting any single one fails the image regardless of how good the rest of the frame looks:

- Visible identity drift, or unintended changes to smile, gaze direction, or mouth opening
- Unrequested alterations to garment design, neckline, lining, or sleeve length
- Fused, clipped, or extra fingers, or broken structure on pearls, necklaces, or earrings
- Visible sharpening halos along hair edges, or a sharp face paired with blurry hair and garments
- Artificial coarse grain or greasy waxy skin finish
- Visible tile seams or local ghosting
- Doubled pixel dimensions and file size with no corresponding gain in coherent 100% detail

---

## 6. Four Field-Tested Lessons for Production Workflows

Semantic tiling and local registration are heavy machinery built for low-resolution restoration. For fresh generation, 4K full-body wardrobe shoots, and video production, slicing every shot into three tiles wastes time and money. The four rules below came directly from production runs and cut wasted generations in half.

### 1. When a Single Native 4K Pass Is Enough vs. When Tiling Is Mandatory

Not every high-resolution portrait needs tiling. The decision comes down to **how many effective pixels are allocated across the width of the face**.

In vertical 9:16 full-body framing, the face often takes up only `~12%` of total image height. Dropping one full-frame resolution tier cuts facial pixel area by 4×:

- **`720P` video plate**: face width drops to `~135 px`; eyeliner softens, beauty marks nearly disappear, and identity begins to drift.
- **`2K (1152 × 2048)` full frame**: face width sits around `~215 px`; thumbnails look crisp, yet eyelashes and lip lines soften immediately at 100% zoom.
- **Native `4K (2160 × 3840)` full frame**: face width reaches `~400 px`, delivering 4× the facial pixel area of 2K. Paired with modular prompts, a single pass locks the beauty mark, individual lashes, hairline flyaways, and garment weave cleanly.

That draws a clear operational boundary:

- **Default to a single native 4K pass (`~10 MB`)**: for fresh generation, half-body or medium portraits, or full-body shots where native 4K gives the target face a width of `≥ 350 px` (typically `350–500 px`) and daily lookbook sharpness is sufficient. You avoid compositing seam risk completely.
- **Switch to semantic tile oversampling (`~20–30 MB` 8K class, or `~100 MB+` 16K class)**: either when restoring low-resolution / `720p` portraits where the original face is `< 220 px` wide, **or when you intentionally want to break past the single-pass 4K ceiling** for microscopic skin/iris/fabric clarity on large monitors, print masters, or heavy crops (as verified in Case C). Keep $q \ge 1.0$ on every core tile.

### 2. Multi-Angle Identity Lock: One High-Res Frontal Headshot + Headless 3-View Sheet

For multi-outfit lookbooks or character-consistent short videos, the standard workflow starts with a character turnaround sheet: a portrait headshot on the left next to front, side, and back full-body views on the right.

In testing, **including small heads on the full-body views actively degrades facial sharpness**. The mechanism is counterintuitive: inside a full turnaround sheet, the tiny front and side heads on the full-body figures are only a few dozen pixels wide. Native high-resolution image and video models attend to all detected face regions in the reference sheet and average across them. Those blurry low-pixel faces drag down the crisp headshot beside them, washing out beauty marks, shifting eye spacing, and weakening likeness in wide shots.

The fix is blunt and immediate: **crop the heads off the front and side full-body views.** As shown on the right half of Figure 8 (`3840 × 2160` real-shot character sheet), keep **one single high-resolution frontal headshot** on the left as the sole facial authority, while headless front, side, and back views on the right lock body proportions, base outfit, and rear hairstyle. Switching to this layout noticeably sharpens facial detail and identity stability across both 4K wardrobe renders and multi-shot video.

![Side-by-side field tests: left compares 720P vs 2K vs native 4K facial pixel density in 9:16 full-body framing; right shows the 3840x2160 single-headshot plus headless 3-view character sheet](assets/en/fig_2k_vs_4k_and_sheet.png)
*Figure 8: Empirical comparison of two production rules. Left: facial pixel density across `720P`, `2K`, and native `4K` in 9:16 full-body framing. Right: `3840 × 2160` identity-lock character sheet combining one high-res frontal headshot with headless 3-view full-body references.*

### 3. Dual-Track File Storage and Guarding Against Silent API Compression

Never use the same file spec for local archiving and third-party API uploads. I run a strict **dual-track storage convention**:

- **Local archive track**: keep the native 4K lossless PNG (typically `9–11 MB`) untouched. All 100% native-pixel QA and final deliveries originate from this file.
- **Cross-platform transfer track**: when feeding references into third-party APIs or multi-image video pipelines, export a separate local `2×` target-resolution lightweight copy via `Lanczos` (`600–900 KB`). This retains supersampled crispness without hitting upload timeouts or triggering unpredictable server-side recompression.

One easy-to-miss trap: **whenever you upload reference images through third-party APIs or relay gateways, verify byte size, dimensions, and decoded pixels locally before and after upload.** Many relay pipelines silently recompress incoming images. Once your reference input is degraded, no amount of downstream compute or prompt tuning can recover the lost fidelity.

### 4. Outfit-Transition Videos: Never Ask a Video Model to Change Clothes and Act Simultaneously

If your portraits feed into beat-synced outfit-transition videos, never bundle a subject photo, an empty scene, and a flat-lay garment image into a video model expecting one pass to swap the outfit, preserve proportions, hold facial identity, and perform choreography. You will almost certainly get garment clipping and melted faces.

Split production into two stages. First, generate a verified **4K styled keyframe** for every outfit in its signature pose and pass every frame through 100% face-crop QA. Only then animate those locked keyframes in a native `720P` video model, checking API defaults carefully so the provider is not secretly rendering a `360P` base plate and algorithmically upscaling it.

---

## 7. Reusable Pipeline Architecture, Three Standard SOPs, and Effective Delivery Cost

Typing crop coordinates, running registration, and checking a 12-item list manually works for one or two images. Consistent production output requires turning those visual standards and engineering rules into a reusable pipeline.

The architectural decision that pays off most is **decoupling workflow logic from the underlying image model**. Split the system into narrow modules: intent parsing, reference role management, source geometry analysis, dynamic tile planning (`tile-planner`), material prompt assembly (`prompt-builder`), a model adapter layer (`provider-adapter`), registration and color matching, mask blending, independent visual QA, and final PNG export verification.

Decoupling solves a practical API problem: different generations of image models expose completely different controls. Never transplant legacy diffusion parameters (`CFG`, `Steps`, `Denoise`) onto modern native high-resolution reference-editing model interfaces. Keeping model calls inside `provider-adapter` means upgrading to a stronger model requires zero changes to tiling, prompts, compositing, or QA.

![Reusable automated ultra-HD portrait production pipeline architecture](assets/en/fig7_production_architecture.png)
*Figure 9: Reusable ultra-HD portrait production architecture with a decoupled model adapter layer and independent visual QA.*

Day-to-day requests map onto three standard SOPs:

- **Scenario A: Native Ultra-HD Photo Restoration**
  Load the source image, strip black borders to establish clean geometry, and generate one high-quality full-frame base pass. Inspect for under-resolved areas, return to the original image to extract semantic tiles, run local registration, low-frequency color matching, and feathered blending, pass 100% native-pixel slice QA, and export a standalone lossless PNG.
- **Scenario B: Reference-Based Wardrobe Replacement (Two-Stage Method)**
  Do not ask one pass to handle both wardrobe fit and ultra-HD micro-detail. Stage 1 locks garment silhouette, body fit, hand occlusion, and macro folds, strictly isolating `Reference 1` (subject identity, pose, environment) from `Reference 2` (garment design and fabric) so the clothing model's face and build never leak in. Once macro structure passes, if single-pass native 4K still falls short on fabric weave, Stage 2 tiles only the weak regions and inspects the result side by side against the original garment reference.
- **Scenario C: Solo Portrait and High-Precision Redraw**
  Lock facial identity and natural asymmetries first, then assemble composition, pose, expression, environment, and garment structure modularly. For full-body framing, default to native 4K paired with the "single high-res headshot + headless 3-view" sheet, and verify uniform sharpness across the entire focal plane.

To evaluate whether this engineering overhead pays for itself, I benchmarked six progressively stricter tiers (A through F):

- **A**: Single full-frame high-quality generation
- **B**: Full frame + standard interpolation upscale
- **C**: Full frame + face-only regional reconstruction
- **D**: Full frame + multi-tile reconstruction (face, body, garment)
- **E**: Semantic partitioning + local registration, color matching, and feathered blending
- **F**: Tier E + independent visual QA and rejection rework

Hearing about tiling, multiple model calls, and slice QA often triggers the same reaction: that sounds expensive. In real production, per-call pricing is the wrong metric. Track **Effective Delivery Cost** instead:

$$
\text{Effective Delivery Cost} = \frac{\text{Total Generation and Rework Cost}}{\text{Number of QA-Passed Deliverables}}
$$

Cheap single calls that produce nine unusable drift failures out of ten end up costing far more per usable deliverable. Using a single native 4K pass wherever pixel budget allows, and confining old-photo rework to individual tiles instead of restarting whole images, keeps total delivery cost at the floor.

---

## 8. Using `ultra-hd-portrait-skill` in This Repository

Reading the methodology is useful, yet copying prompt modules, calculating coverage $q$, and running crop commands by hand on every portrait gets tedious fast. This repository packages the complete model-agnostic workflow, material anchor library, QA red lines, and local 1:1 slicing tool as a ready-to-use English Agent Skill.

Depending on your client, there are three ways to use it:

**1. Agent Skill Clients (Claude Code, Codex, Cursor)**

Install directly from the terminal:

```bash
npx skills add Undertone0809/ultra-hd-portrait-skill
```

**2. Manual Clone**

Clone the repository into your client's local skills directory:

```bash
git clone https://github.com/Undertone0809/ultra-hd-portrait-skill.git
```

Place it under `~/.claude/skills/ultra-hd-portrait`, `~/.codex/skills/ultra-hd-portrait`, or `~/.agents/skills/ultra-hd-portrait` depending on the client you use.

**3. Web Clients (ChatGPT, Gemini, Claude Web)**

No CLI is required. Download [`SKILL.md`](../SKILL.md) and the files inside `references/`, then attach them directly to a conversation or add them to a Project knowledge base.

Four ready-to-use components are included in this repository:

1. **[`SKILL.md`](../SKILL.md)**: Main workflow and lightweight preference setup. On startup, it confirms task mode (`Restore / Wardrobe / Portrait / Redraw`), skin finish (powdered makeup vs. bare natural skin), aspect ratio, and resolution tier in a few short options, or runs directly with defaults.
2. **[`references/prompt-modules.md`](../references/prompt-modules.md)**: The 8-module prompt building blocks and 11 garment/material anchor categories for modular assembly based on actual frame contents.
3. **[`references/regional-hd-and-qa.md`](../references/regional-hd-and-qa.md)**: Semantic regional coverage rules and the 8-zone 100% native-pixel QA red-line checklist.
4. **[`scripts/inspect_hd.py`](../scripts/inspect_hd.py)**: The exact local inspection script used for Figure 7. It requires only Python 3 and `ffmpeg`/`ffprobe` locally (no third-party Python packages) to cut 1:1 native-pixel slices, generate 2×2 lossless QA contact sheets (`--contact-sheet`), and compute regional coverage $q$ (`--coverage`).

---

Strip away all the coordinates, formulas, registration parameters, scripts, and material libraries, and the test for an ultra-HD portrait is plain. Open the delivered file at 100% native pixels: the eyes hold optically consistent detail, the hair resolves into natural strands and flyaways, skin texture separates powdered facial finish from bare body grain, fabric shows real weave structure, and every pixel still obeys the original subject's face, expression, build, outfit, and light. No matter how high the pixel count or how heavy the file, if the image falls apart at 100% or turns the subject into someone else, the run failed.

---

> **Demo Image Attribution & Copyright Notice:** The portrait character shown in the Hero Figure and Case C belongs to Douyin creator **@曼赤肯** (Douyin ID: `85342900717`, original work *《我的发小不好惹》*, [Creator Profile](https://www.douyin.com/user/MS4wLjABAAAAzEwmAzHt7uZ8p9WyMlID6RhQSiWfm5BxhR-mfn8RxTY)). All character and image rights remain solely with the original creator; this sample is used strictly for non-commercial technical demonstration and is excluded from the repository's MIT License. If the rights holder requests removal or replacement, please open an issue and we will remove it immediately.
