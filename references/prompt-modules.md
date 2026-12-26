# Ultra-HD Prompt Modules

**Assembly rule:** Choose **1 task spine** + add **visually verified facial landmark anchors** + select the matching **skin, eye, and hair modules** + include **only the garment/material rows actually present in the scene**.

Avoid vague quality-spam phrases (`8K, masterpiece, ultra realistic, hyper detailed, award winning`). They carry no structural constraints and frequently induce oversharpened edges, stippled synthetic pores, and greasy highlights.

---

## Module 1 · Task Spines (Pick One)

### 1.1 Native High-Resolution Restoration (`Restore`)
```text
Restore this exact photograph at true native high resolution. Match its exact field of view, perspective, pose, expression, framing, light direction, and depth of field. Preserve exact facial proportions, subtle asymmetry, eyelid folds, gaze direction, nostril width, lip corners, tooth exposure, jawline, chin, and hairline. Preserve the exact garment construction and accessories. Resolve only optically supported detail in the focal plane while keeping natural background bokeh. No beautification, no age shift, no invented freckles/moles, no added makeup, and no relighting.
```

### 1.2 Reference-Guided Wardrobe Transfer (`Wardrobe`)
```text
Reference 1 strictly controls subject identity, facial geometry, expression, gaze, hairstyle, body proportions, pose, hands, camera angle, and environment. Reference 2 strictly controls garment design, cut, color, and fabric material only. Replace only [garment region]. Preserve [unchanged elements: face, hair, accessories, pose, background]. Match [neckline, closure, sleeve shape, lining, seams, hem length, pattern scale, fabric weight] accurately from Reference 2. Fit naturally onto Reference 1's body with realistic fabric drape, tension folds, occlusion, and soft contact shadows. Keep Reference 1's exact face; do not borrow the face, body shape, or pose from Reference 2. Do not invent extra trims or alter the cut.
```

### 1.3 Single-Subject Editorial Portrait (`Portrait`)
```text
One candid photorealistic photograph of [subject description], [framing, pose, expression, location], lit by [light direction and quality]. [Camera height, natural lens perspective, focus plane]. Preserve exact [wardrobe construction and accessories]. Natural tonal roll-off, coherent shadow direction, realistic optical depth of field. [If identity reference provided: strictly preserve visible facial landmarks, eyelid structure, hairline, and natural asymmetries from the identity reference.]
```

### 1.4 Identity-Preserving Pose / Scene Redraw (`Redraw`)
```text
Use the supplied subject reference strictly for facial identity, hairstyle, body proportions, and [specific preserved details]. Change only [explicitly authorized changes: pose / outfit / background]. Respect consistent 3D facial geometry at the requested head angle without mirroring distinctive features (such as hair clips, part side, or asymmetries). Retain the natural expression unless explicitly changed. Never import another face from style or outfit references.
```

### 1.5 Regional Oversampling Crop (`Region`)
```text
This is a registered crop of a larger photograph. Preserve the exact contents, scale, orientation, framing, and edge crossings on all four borders. Resolve true optically plausible micro-detail in [visible local detail: eyes/lashes/hair/fabric/hands]. Match [edge anchors]. Do not zoom, recenter, extend the frame, or invent objects outside this crop.
```

---

## Module 2 · Facial Landmark Anchors (Pre-Prompt Visual Audit)

Before assembling the final prompt, inspect the source face and explicitly note any asymmetric or drift-prone cues so the model does not "average" them away:

- Hair part side, bangs curve, and small hairpins/clips
- Eyelid crease type (single, tapered, parallel double) and eye spacing
- Gaze vector and pupil placement relative to the sclera
- Nose bridge width, nostril shape, and subtle natural asymmetry
- Mouth closure or exact tooth exposure, lip corner tilt, and chin/jawline contour

Insert 1–2 concise factual sentences describing only the landmarks that actually matter in the source image.

---

## Module 3 · Face Skin Finish (Pick One)

### 3.1 Natural Set Makeup (Default When Makeup Is Present)
```text
Skin finish (face): Finely milled translucent setting powder over a thin, even layer of foundation. Soft satin-matte cheeks with subtle natural tonal variation through the makeup and faint microtexture only in grazing light. Retain delicate under-eye folds and fine natural lip lines. Soft, restrained highlights on the nose bridge and cheekbones. Strictly avoid enlarged pores, stippled artificial grain, greasy shine, waxy airbrushed blur, or invented blemishes/freckles.
```

### 3.2 Bare Natural Skin (Use for Unretouched / No-Makeup Portraits)
```text
Skin finish (face): Natural unretouched bare skin appropriate to viewing distance, with realistic subtle pores, fine natural creases, gentle subsurface warmth, and authentic tonal transitions across cheeks, nose, and forehead. Preserve existing natural skin marks from the reference without adding synthetic stippled grain, exaggerated cratered pores, or waxy smoothing.
```

---

## Module 4 · Body Skin Finish (Append Only When Neck/Arms/Legs Are Visible)

Keep body skin instructions separate from facial foundation cues so neither contaminates the other:

```text
Skin finish (neck, arms, legs): Natural realistic body skin texture with subtle anatomical shading, soft pores/vellus texture appropriate to viewing distance, and seamless color transition from the jawline and collarbones—never copy facial foundation smoothness onto limbs, and never copy body pore coarseness onto the powdered face.
```

---

## Module 5 · Eyes, Lashes, Brows & Hair

```text
Eyes and hair: Preserve exact original iris size, gaze direction, pupil placement, and catchlights strictly consistent with the scene's actual light source (do not inject artificial ring-light catchlights in dim/ambient lighting). Individual tapered eyelashes with varied natural spacing and fine realistic brow hairs—do not thicken lashes or enlarge eyes. Hair rendered as cohesive grouped strands with delicate natural flyaways following the original growth direction and optical focus falloff, with zero white halo along background edges.
```

---

## Module 6 · Garment & Material Anchors (Include Only What Exists in the Scene)

| Material / Element | Positive Structural Anchor | Failure Mode Prevented |
|---|---|---|
| **Cotton / Shirt** | `fine woven cotton, visible warp and weft following panel perspective, local tension, and fold curvature; crisp stitched seams` | Sandpaper noise, flat solid color blocks |
| **Silk / Chiffon** | `soft directional silk sheen, lightweight flowing folds, gentle translucent drape at thin edges` | Cheap plastic glare |
| **Satin** | `anisotropic satin highlights, smooth dense satin weave, crisp seam puckering` | Metallic foil or stiff vinyl look |
| **Jacquard** | `low-contrast tone-on-tone woven jacquard motifs revealed by subtle shifting sheen, zero printed overlay` | Flat print replacing weave, invented beads |
| **Knit / Mohair** | `connected continuous yarn loops, consistent knit gauge and rib direction, subtle fuzzy mohair halo along sunlit edges, natural stretch only at tension points, zero moire` | Moire interference, broken stitches, sponge texture |
| **Lace** | `continuous delicate openwork lace pattern with stitched scalloped edges, preserving exact original lining and opacity` | Random holes, altered lining opacity |
| **Denim** | `authentic diagonal twill denim weave, subtle natural indigo wash fade along seams, accurate contrast topstitching and metal rivets` | Flat blue fill, warped zippers or rivets |
| **Pearls / Fine Silver** | `preserve exact strand count, bead order, clasp, and pendant geometry; soft nacreous pearl luster with tiny source-shaped specular reflections and subtle contact shadows between neighboring beads` | Duplicated beads, broken chains, white-blob metal |
| **Leather / Bags / Shoes** | `natural fine leather grain, clean edge-painted seams, precise saddle stitching, realistic soft gloss on patent or structured leather shoes` | Exaggerated cracks, strap clipping |
| **Sequins** | `individually attached micro-sequins catching directional specular sparkles` | Global glitter-noise speckles |
| **Hands & Held Objects** | `preserve exact visible fingers, natural joint bends, clean nail edges, and physically accurate occlusion and contact shadows against the held bag, phone, or garment` | Extra or fused fingers, bent phone edges |

---

## Module 7 · Lighting & Optical Depth Coherence

```text
Optics and lighting: Preserve the scene's actual key-light direction, soft fill falloff, and natural shadow density. Keep sharpness strictly aligned with the physical focal plane so background elements retain authentic optical bokeh rather than artificial edge enhancement.
```

---

## Module 8 · Anti-Artifact Guardrails (Concise Closing Block)

Append only the constraints relevant to the active task:

```text
Constraints: No identity drift, no age shift, no face slimming, no unrequested cropping, no synthetic HDR haloing, no plastic smoothing, and no invented accessories or background text.
```
