#!/usr/bin/env python3
"""Zero-dependency 100% native-pixel QA cropper and coverage calculator.

Inspects a local image using ffprobe/ffmpeg, reports exact decoded dimensions
and file size, computes regional oversampling coverage `q`, and extracts
lossless 1:1 PNG crops (512-1024 px default windows or custom ROIs) for
pixel-level portrait quality assurance.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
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
        description="Inspect native portrait resolution, compute regional coverage q, and extract lossless 1:1 QA crops."
    )
    parser.add_argument("--file", help="Path to a local image file to inspect or crop")
    parser.add_argument("--out-dir", help="Output directory for native 1:1 PNG crops")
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

        if targets:
            if not args.out_dir:
                raise ValueError("--out-dir is required when --presets or --rois are given")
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
    elif args.presets or args.rois:
        raise ValueError("--file is required when using --presets or --rois")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        raise SystemExit(1)
