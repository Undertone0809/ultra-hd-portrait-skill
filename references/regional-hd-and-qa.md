# Regional Oversampling & 100% Pixel QA Standard

Use regional reconstruction only when single-pass native resolution lacks sufficient pixel budget for fine detail:

- **Face width `>= 350 px`** (e.g., medium/half-body portraits or native 4K `9:16` full-body where the face is ~400 px wide): prefer **single-pass native high-res** to avoid compositing seams.
- **Face width `< 220 px`** (e.g., low-res legacy photo restoration or distant full-body mirror selfies): switch to **semantic regional oversampling** (`q >= 1.0` on core regions).
- **Borderline `220–349 px`**: run single-pass native 4K first and escalate to regional reconstruction only if 100% crops fail visual QA.

---

## 1. Regional Sampling Coverage Budget (`q >= 1.0`)

Let:
- `W_crop, H_crop`: pixel width and height of a semantic crop on the source image
- `W_gen, H_gen`: actual decoded pixel width and height returned by the model for that crop
- `S`: final target canvas magnification factor relative to the source image

The effective regional sampling coverage is:

```text
q = min(W_gen / W_crop, H_gen / H_crop) / S
```

- **Hard target:** Keep core regions (head/face, jewelry, hands, primary fabric panels) at **`q >= 1.0`**.
- When `q > 1.0`, compositing back onto the final canvas benefits from **supersampled downsampling sharpness**, yielding crisp, organic micro-detail.
- When `q < 1.0`, that region is still being upscaled on the final canvas. Fix it by **tightening the source crop**, **increasing the generation resolution**, or **lowering an unrealistic final canvas scale**—never force a fake 8K upscale.

You can verify `q` before or after generation with `scripts/inspect_hd.py --coverage W_CROP H_CROP W_GEN H_GEN SCALE`.

---

## 2. Semantic Partitioning & Seamless Compositing

### 2.1 Partition by Photographic Semantics (Never a Blind Uniform Grid)

| Region | Must Include Intact | Boundary Prohibitions |
|---|---|---|
| **Head** | Full hairstyle, face, both ears, chin, upper neck | Never slice through hairline, earrings, or chin |
| **Neck / Jewelry** | Full necklace, pendant, collarbones, neckline | A single necklace or pearl strand must belong to **one crop**—never splice half a strand across tiles |
| **Upper** | Shoulders, arms, torso garment body | If a hand holds a skirt or hem, expand overlap so the full hand sits inside one tile |
| **Hands** | All visible fingers plus contact with bag, phone, or cloth | Never place a blend seam across fingertips or straight phone/strap edges |
| **Lower** | Waist, pleats/drape, skirt or trousers, socks/shoes | Preserve continuous pattern phase and vertical lines |
| **Accessories** | Bags, shoes, eyewear, watches, structured hardware | Keep whole inside a dedicated crop or its parent tile |

- **Default overlap:** Reserve **15%–25%** overlap along the shorter edge between adjacent regions; expand overlap further around hands, jewelry, and repeating plaids or jacquards.
- **Original-source-only input:** Every regional pass must take its input crop from the **original source image**, never from an earlier failed or softened generation.

### 2.2 Geometric Registration, Color Match & Feather Blending

1. **Rework identity drift—never warp it away:** Geometric registration corrects only tiny sub-pixel or low-pixel shifts. Normalized by inter-ocular distance `D`, flag for review if median landmark drift across eye corners, alae, and mouth corners exceeds `0.03D` or any single landmark exceeds `0.06D`. If eye shape, lips, or jaw visibly changed, regenerate the tile instead of warping.
2. **Seam placement & blending:**
   - Place blend transitions in low-texture zones (smooth cloth panels, plain background, or smooth lower neck), away from eyelashes, jewelry, and fingers.
   - Use a smoothstep feather mask `m = t^2 * (3 - 2t)` or multi-band Laplacian pyramid blending (low band aligns exposure/white balance, mid band preserves folds, high band preserves hair strands and weave).
   - Avoid excessive high-frequency sharpening residuals to prevent bright halos along dark hair and lashes.

---

## 3. Mandatory 100% Native-Pixel QA Rubric

Downscaled UI thumbnails (often capped at <= 1024 px) conceal soft textures, halos, and pore artifacts. Always inspect **1:1 native-pixel PNG crops** (512–1024 px windows) extracted from the final lossless file with `scripts/inspect_hd.py`, zooming to 200% locally when diagnosing subtle defects.

### 8-Zone Inspection Checklist

| # | Inspection Window | Pass Criteria | Hard Veto (Must Rework) |
|---|---|---|---|
| 1 | **Full frame side-by-side with source** | Proportions, framing margins, key-light direction, optical DOF, and pose match intent | Unrequested close-up crop, altered body/hem length, distracting background shift, warped perspective |
| 2 | **Eyes, brows & nose bridge** | Eyelid folds, spacing, gaze vector, and catchlights match the scene's light source | Eye-shape drift, asymmetric distortion, invented ring-light catchlights, clumped black lash blobs |
| 3 | **Cheeks, sides of nose, under-eye & forehead** | Smooth, believable skin finish matching requested makeup or bare-skin target | Cratered synthetic pores, stippled artificial grain, waxy plastic blur, invented moles or freckles |
| 4 | **Mouth corners, lip lines, teeth & jawline** | Expression, lip corner tilt, tooth exposure, and jawline match source | Altered smile, malformed teeth, automatic face slimming or jaw shaving |
| 5 | **Crown, temple flyaways & hairline** | Cohesive grouped hair strands with realistic thickness and focus falloff | Wire-like stiff strands, bright white edge halos, shifted hairline |
| 6 | **Hands & held objects** | Accurate finger count, natural joint bends, clean nails, straight bag/phone edges | Extra or fused fingers, object clipping, warped phone/strap geometry |
| 7 | **Neckline, seams, textiles & jewelry** | Fabric weave follows folds; lace, knit gauge, and pearl count stay coherent | Altered garment cut or neckline, floating print, broken pearl chains or double beads |
| 8 | **Composite seams & flat background** | Matched exposure, white balance, and grain scale across regions; zero double edges | Visible seams, ghosting, color banding, or sharpness cliff (sharp face, blurry clothes) |

### Anti-Fake-HD Blind Check

For restoration tasks, place a 100% crop of the final output side by side with a plain bicubic resize of the source at the same pixel dimensions. If the output merely hardens high-contrast edges without recovering coherent hair strands, lip lines, or textile weave, reject it as **fake HD** and rework.

### QA Record Template (JSON)

```json
{
  "status": "PASS | REWORK",
  "resolution": "2160x3840",
  "size_mb": 14.2,
  "method": "native_high_res | regional_composite",
  "identity": {
    "consistent": true,
    "expression_preserved": true
  },
  "regions": {
    "face_skin": "PASS",
    "eyes_lashes": "PASS",
    "hair_edges": "PASS",
    "hands": "PASS",
    "garment_fabric": "PASS",
    "accessories": "PASS",
    "seams_background": "PASS"
  },
  "defects": [],
  "reviewed_at_100_percent": true,
  "delivery_allowed": true
}
```

> Deliver only when `reviewed_at_100_percent` is `true` and all core regions pass. Cap rework at 2 rounds; if minor drift remains, prefer preserving clean original pixels and state any residual limitation clearly.
