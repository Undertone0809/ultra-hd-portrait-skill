#!/usr/bin/env python3
"""Zero-dependency 100% native-pixel QA cropper and coverage calculator.

Inspects a local image using ffprobe/ffmpeg, reports exact decoded dimensions
and file size, computes regional oversampling coverage `q`, extracts lossless
1:1 PNG crops (512-1024 px default windows or custom ROIs), and optionally
stitches crops into a 1:1 native-pixel QA contact sheet without rescaling.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROI_RE = re.compile(r"^([1-9]\d*)x([1-9]\d*)\+(\d+)\+(\d+)$")


def require_binary(name: str) -> None:
    if shutil.which(name) is None:
        raise RuntimeError(
            f"Required binary {name!r} was not found in PATH. Install ffmpeg (which includes ffprobe) and retry."
        )


def probe_image(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")
    require_binary("ffprobe")
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,codec_name,pix_fmt",
        "-of",
        "json",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True)
    info = json.loads(out)
    streams = info.get("streams") or []
    if not streams:
        raise ValueError(f"No readable image stream found in {path}")
    stream = streams[0]
    size_bytes = path.stat().st_size
    return {
        "path": str(path),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "codec": stream.get("codec_name", ""),
        "pix_fmt": stream.get("pix_fmt", ""),
        "bytes": size_bytes,
        "mb": round(size_bytes / (1024 * 1024), 2),
    }


def clamp_roi(w: int, h: int, x: int, y: int, img_w: int, img_h: int) -> tuple[int, int, int, int]:
    cw = min(max(1, w), img_w)
    ch = min(max(1, h), img_h)
    cx = min(max(0, x), img_w - cw)
    cy = min(max(0, y), img_h - ch)
    return cw, ch, cx, cy


def preset_rois(
    preset_names: list[str],
    w: int,
    h: int,
    window: int = 768,
) -> list[tuple[str, tuple[int, int, int, int]]]:
    win = min(max(64, window), w, h)
    specs = {
        "face": (win, win, int(w * 0.5 - win * 0.5), int(h * 0.14)),
        "upper": (win, win, int(w * 0.5 - win * 0.5), int(h * 0.36)),
        "lower": (win, win, int(w * 0.5 - win * 0.5), int(h * 0.62)),
        "center": (win, win, int(w * 0.5 - win * 0.5), int(h * 0.5 - win * 0.5)),
        "top_left": (win, win, 0, 0),
        "bottom_right": (win, win, w - win, h - win),
    }
    results = []
    for name in preset_names:
        if name not in specs:
            raise ValueError(f"Unknown preset {name!r}; choose from {', '.join(specs)}")
        results.append((name, clamp_roi(*specs[name], w, h)))
    return results


def parse_rois(rois: list[str], w: int, h: int) -> list[tuple[str, tuple[int, int, int, int]]]:
    results = []
    for idx, spec in enumerate(rois, 1):
        m = ROI_RE.match(spec)
        if not m:
            raise ValueError(f"Invalid ROI {spec!r}; expected WxH+X+Y (e.g. 768x768+640+320)")
        rw, rh, rx, ry = map(int, m.groups())
        if rx + rw > w or ry + rh > h:
            raise ValueError(f"ROI {spec!r} exceeds image bounds {w}x{h}")
        results.append((f"roi_{idx}", (rw, rh, rx, ry)))
    return results


def crop_lossless(src: Path, dst: Path, rw: int, rh: int, rx: int, ry: int) -> None:
    require_binary("ffmpeg")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(src),
        "-vf",
        f"crop={rw}:{rh}:{rx}:{ry}",
        "-frames:v",
        "1",
        str(dst),
    ]
    subprocess.check_call(cmd)


def build_contact_sheet(
    crops: list[tuple[str, Path, int, int]],
    dst: Path,
    gutter: int = 8,
    bg_color: str = "#111111",
) -> dict:
    """Stitch lossless 1:1 crop images into a grid contact sheet without scaling."""
    if not crops:
        raise ValueError("At least one crop is required to build a contact sheet")
    require_binary("ffmpeg")

    dst.parent.mkdir(parents=True, exist_ok=True)
    n = len(crops)
    cols = 1 if n == 1 else 2
    rows = math.ceil(n / cols)
    cell_w = max(w for _, _, w, _ in crops)
    cell_h = max(h for _, _, _, h in crops)
    g = max(0, gutter)

    cmd = ["ffmpeg", "-y", "-v", "error"]
    for _, path, _, _ in crops:
        cmd.extend(["-i", str(path)])

    filter_parts: list[str] = []
    pad_labels: list[str] = []
    for idx in range(n):
        lbl = f"p{idx}"
        pad_labels.append(f"[{lbl}]")
        filter_parts.append(
            f"[{idx}:v]format=rgb24,pad={cell_w}:{cell_h}:(ow-iw)/2:(oh-ih)/2:color={bg_color}[{lbl}]"
        )

    if n == 1:
        if g > 0:
            filter_parts.append(
                f"[p0]pad={cell_w + 2 * g}:{cell_h + 2 * g}:{g}:{g}:color={bg_color}[out]"
            )
        else:
            filter_parts.append("[p0]copy[out]")
    else:
        coords = []
        for idx in range(n):
            col = idx % cols
            row = idx // cols
            x = col * (cell_w + g)
            y = row * (cell_h + g)
            coords.append(f"{x}_{y}")
        layout = "|".join(coords)
        stack_in = "".join(pad_labels)
        if g > 0:
            filter_parts.append(
                f"{stack_in}xstack=inputs={n}:layout={layout}:fill={bg_color}[stacked]"
            )
            filter_parts.append(
                f"[stacked]pad=iw+{2 * g}:ih+{2 * g}:{g}:{g}:color={bg_color}[out]"
            )
        else:
            filter_parts.append(
                f"{stack_in}xstack=inputs={n}:layout={layout}:fill={bg_color}[out]"
            )

    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[out]", "-frames:v", "1", str(dst)])
    subprocess.check_call(cmd)

    meta = probe_image(dst)
    return {
        "path": str(dst),
        "layout": f"{cols}x{rows}",
        "grid_cols": cols,
        "grid_rows": rows,
        "tile_count": n,
        "cell_size": f"{cell_w}x{cell_h}",
        "width": meta["width"],
        "height": meta["height"],
        "bytes": meta["bytes"],
        "mb": meta["mb"],
        "tiles": [label for label, _, _, _ in crops],
    }


def compute_coverage(wc: float, hc: float, wg: float, hg: float, scale: float) -> dict:
    if min(wc, hc, wg, hg, scale) <= 0:
        raise ValueError("All --coverage arguments must be positive numbers")
    q = min(wg / wc, hg / hc) / scale
    return {
        "w_crop": wc,
        "h_crop": hc,
        "w_gen": wg,
        "h_gen": hg,
        "scale": scale,
        "q": round(q, 3),
        "meets_target_q_ge_1": q >= 1.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect native portrait resolution, compute regional coverage q, extract lossless 1:1 QA crops, and optionally build a 1:1 contact sheet."
    )
    parser.add_argument("--file", help="Path to a local image file to inspect or crop")
    parser.add_argument("--out-dir", help="Output directory for individual native 1:1 PNG crops")
    parser.add_argument(
        "--contact-sheet",
        help="Optional output PNG path to stitch extracted 1:1 crops into a grid QA contact sheet without rescaling",
    )
    parser.add_argument(
        "--gutter",
        type=int,
        default=8,
        help="Dark divider margin in pixels between contact-sheet tiles (default: 8)",
    )
    parser.add_argument(
        "--presets",
        help="Comma-separated crop presets: face,upper,lower,center,top_left,bottom_right",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=768,
        help="Square crop window size in pixels for --presets (default: 768; recommended 512-1024)",
    )
    parser.add_argument("--rois", nargs="*", default=[], help="Explicit ROIs in WxH+X+Y format")
    parser.add_argument(
        "--coverage",
        nargs=5,
        metavar=("W_CROP", "H_CROP", "W_GEN", "H_GEN", "SCALE"),
        type=float,
        help="Compute regional sampling coverage q = min(W_gen/W_crop, H_gen/H_crop) / scale",
    )
    args = parser.parse_args()

    if not args.file and not args.coverage:
        parser.error("Provide at least --file or --coverage.")

    result: dict = {}

    if args.coverage:
        result["coverage"] = compute_coverage(*args.coverage)

    if args.file:
        img_path = Path(args.file).expanduser().resolve()
        meta = probe_image(img_path)
        result["image"] = meta
        result["crops"] = []

        targets: list[tuple[str, tuple[int, int, int, int]]] = []
        if args.presets:
            names = [x.strip() for x in args.presets.split(",") if x.strip()]
            targets.extend(preset_rois(names, meta["width"], meta["height"], window=args.window))
        if args.rois:
            targets.extend(parse_rois(args.rois, meta["width"], meta["height"]))

        if args.contact_sheet and not targets:
            raise ValueError("--contact-sheet requires at least one crop via --presets or --rois")

        if targets:
            if not args.out_dir and not args.contact_sheet:
                raise ValueError("--out-dir or --contact-sheet is required when --presets or --rois are given")

            sheet_inputs: list[tuple[str, Path, int, int]] = []
            if args.out_dir:
                out_dir = Path(args.out_dir).expanduser().resolve()
                out_dir.mkdir(parents=True, exist_ok=True)
                for label, (rw, rh, rx, ry) in targets:
                    out_path = out_dir / f"{label}_{rw}x{rh}_{rx}_{ry}.png"
                    crop_lossless(img_path, out_path, rw, rh, rx, ry)
                    result["crops"].append(
                        {
                            "label": label,
                            "roi": f"{rw}x{rh}+{rx}+{ry}",
                            "path": str(out_path),
                        }
                    )
                    sheet_inputs.append((label, out_path, rw, rh))
                if args.contact_sheet:
                    sheet_path = Path(args.contact_sheet).expanduser().resolve()
                    result["contact_sheet"] = build_contact_sheet(
                        sheet_inputs, sheet_path, gutter=args.gutter
                    )
            else:
                with tempfile.TemporaryDirectory(prefix="inspect_hd_") as tmp_dir:
                    tmp_base = Path(tmp_dir)
                    for label, (rw, rh, rx, ry) in targets:
                        tmp_path = tmp_base / f"{label}_{rw}x{rh}_{rx}_{ry}.png"
                        crop_lossless(img_path, tmp_path, rw, rh, rx, ry)
                        sheet_inputs.append((label, tmp_path, rw, rh))
                    sheet_path = Path(args.contact_sheet).expanduser().resolve()
                    result["contact_sheet"] = build_contact_sheet(
                        sheet_inputs, sheet_path, gutter=args.gutter
                    )
    elif args.presets or args.rois or args.contact_sheet:
        raise ValueError("--file is required when using --presets, --rois, or --contact-sheet")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        raise SystemExit(1)
