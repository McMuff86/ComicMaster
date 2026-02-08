#!/usr/bin/env python3
"""
ComicMaster — Color Grading Pipeline

Apply a unified color palette across all panels of a comic for visual consistency.
Supports preset grades (noir, vintage, cyberpunk, etc.) and custom parameters.
"""

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

# ---------------------------------------------------------------------------
# Preset color grades
# ---------------------------------------------------------------------------

COLOR_GRADES = {
    "noir": {
        "saturation": 0.3,       # desaturated
        "contrast": 1.4,         # high contrast
        "brightness": 0.85,      # slightly dark
        "color_temp": -20,       # cool/blue shift
        "vignette": 0.3,         # edge darkening
    },
    "vintage": {
        "saturation": 0.7,
        "contrast": 1.1,
        "brightness": 1.05,
        "color_temp": 15,        # warm/sepia shift
        "vignette": 0.15,
    },
    "vibrant": {
        "saturation": 1.4,
        "contrast": 1.15,
        "brightness": 1.0,
        "color_temp": 0,
        "vignette": 0.0,
    },
    "pastel": {
        "saturation": 0.6,
        "contrast": 0.85,
        "brightness": 1.15,
        "color_temp": 5,
        "vignette": 0.0,
    },
    "cyberpunk": {
        "saturation": 1.2,
        "contrast": 1.3,
        "brightness": 0.9,
        "color_temp": -15,       # cool/blue-purple
        "vignette": 0.25,
    },
    "manga_bw": {
        "saturation": 0.0,       # full B&W
        "contrast": 1.5,
        "brightness": 1.0,
        "color_temp": 0,
        "vignette": 0.0,
    },
}


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------

def apply_color_temp(img: Image.Image, shift: int) -> Image.Image:
    """Shift color temperature using numpy array operations.

    Positive shift = warm (boost R, reduce B).
    Negative shift = cool (boost B, reduce R).

    Args:
        img: PIL Image in RGB mode.
        shift: Temperature shift value (-100 to 100 typical range).

    Returns:
        Temperature-adjusted PIL Image.
    """
    if shift == 0:
        return img

    arr = np.array(img, dtype=np.int16)

    # Warm: +R, -B. Cool: +B, -R.
    arr[:, :, 0] = np.clip(arr[:, :, 0] + shift, 0, 255)      # Red
    arr[:, :, 2] = np.clip(arr[:, :, 2] - shift, 0, 255)      # Blue

    return Image.fromarray(arr.astype(np.uint8), "RGB")


def apply_vignette(img: Image.Image, strength: float) -> Image.Image:
    """Add edge-darkening vignette effect.

    Creates a radial gradient from center (bright) to edges (dark) and
    multiplies it with the image.

    Args:
        img: PIL Image in RGB mode.
        strength: Vignette intensity (0.0 = none, 1.0 = extreme).

    Returns:
        Vignetted PIL Image.
    """
    if strength <= 0.0:
        return img

    w, h = img.size
    # Build distance-from-center map (normalized 0..1)
    Y, X = np.ogrid[:h, :w]
    cx, cy = w / 2.0, h / 2.0
    # Max distance = diagonal / 2
    max_dist = np.sqrt(cx ** 2 + cy ** 2)
    dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / max_dist  # 0..~1

    # Vignette mask: 1.0 at center → (1 - strength) at edges
    mask = 1.0 - strength * (dist ** 2)
    mask = np.clip(mask, 0.0, 1.0).astype(np.float32)

    # Apply to all channels
    arr = np.array(img, dtype=np.float32)
    arr *= mask[:, :, np.newaxis]
    arr = np.clip(arr, 0, 255).astype(np.uint8)

    return Image.fromarray(arr, "RGB")


def apply_color_grade(
    image_path: str,
    grade_name: str,
    output_path: str | None = None,
) -> str:
    """Apply a color grade preset to a single image.

    Processing order: saturation → contrast → brightness → color_temp → vignette.

    Args:
        image_path: Path to input image.
        grade_name: Name of a preset in COLOR_GRADES.
        output_path: Where to save. Defaults to <orig>_<grade>.png alongside input.

    Returns:
        Path to the graded output image.

    Raises:
        ValueError: If grade_name is not in COLOR_GRADES.
        FileNotFoundError: If image_path does not exist.
    """
    if grade_name not in COLOR_GRADES:
        raise ValueError(
            f"Unknown grade '{grade_name}'. Available: {list(COLOR_GRADES.keys())}"
        )

    grade = COLOR_GRADES[grade_name]
    src = Path(image_path)
    if not src.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    img = Image.open(src).convert("RGB")

    # 1) Saturation
    sat = grade["saturation"]
    if sat != 1.0:
        img = ImageEnhance.Color(img).enhance(sat)

    # 2) Contrast
    con = grade["contrast"]
    if con != 1.0:
        img = ImageEnhance.Contrast(img).enhance(con)

    # 3) Brightness
    bri = grade["brightness"]
    if bri != 1.0:
        img = ImageEnhance.Brightness(img).enhance(bri)

    # 4) Color temperature (numpy)
    temp = grade["color_temp"]
    if temp != 0:
        img = apply_color_temp(img, temp)

    # 5) Vignette (numpy)
    vig = grade["vignette"]
    if vig > 0:
        img = apply_vignette(img, vig)

    # Determine output path
    if output_path is None:
        output_path = str(src.parent / f"{src.stem}_{grade_name}{src.suffix}")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG")
    return output_path


def grade_all_panels(
    panel_paths: list[str],
    grade_name: str,
    output_dir: str,
) -> list[str]:
    """Apply the same grade to all panels for visual consistency.

    Args:
        panel_paths: List of image file paths.
        grade_name: Preset name from COLOR_GRADES.
        output_dir: Directory for graded outputs.

    Returns:
        List of output file paths.
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for panel_path in panel_paths:
        src = Path(panel_path)
        out = out_dir / f"{src.stem}_{grade_name}{src.suffix}"
        result = apply_color_grade(panel_path, grade_name, str(out))
        results.append(result)

    return results


def list_grades() -> list[str]:
    """Return available grade preset names."""
    return list(COLOR_GRADES.keys())


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args():
    parser = argparse.ArgumentParser(
        description="ComicMaster Color Grading — apply consistent color grades to comic panels."
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="Image file or directory of images to grade.",
    )
    parser.add_argument(
        "--grade", "-g",
        default="noir",
        help=f"Grade preset name (default: noir). Options: {', '.join(COLOR_GRADES.keys())}",
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Output directory (default: alongside input files).",
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        dest="list_grades",
        help="List available grade presets and exit.",
    )
    return parser.parse_args()


def main():
    args = _parse_args()

    if args.list_grades:
        print("Available color grades:")
        for name, params in COLOR_GRADES.items():
            print(f"  {name:12s}  sat={params['saturation']:.1f}  "
                  f"con={params['contrast']:.2f}  bri={params['brightness']:.2f}  "
                  f"temp={params['color_temp']:+d}  vig={params['vignette']:.2f}")
        return

    if not args.input:
        print("Error: provide an image file or directory, or use --list", file=sys.stderr)
        sys.exit(1)

    input_path = Path(args.input)

    # Collect image files
    if input_path.is_dir():
        image_paths = sorted(
            str(p) for p in input_path.iterdir()
            if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")
        )
    elif input_path.is_file():
        image_paths = [str(input_path)]
    else:
        print(f"Error: '{args.input}' is not a valid file or directory.", file=sys.stderr)
        sys.exit(1)

    if not image_paths:
        print("No images found.", file=sys.stderr)
        sys.exit(1)

    output_dir = args.output
    print(f"Grading {len(image_paths)} image(s) with '{args.grade}'...")

    t0 = time.time()
    if output_dir:
        results = grade_all_panels(image_paths, args.grade, output_dir)
    else:
        results = []
        for ip in image_paths:
            results.append(apply_color_grade(ip, args.grade))
    elapsed = time.time() - t0

    for r in results:
        size_kb = os.path.getsize(r) / 1024
        print(f"  ✓ {r}  ({size_kb:.0f} KB)")
    print(f"Done in {elapsed:.2f}s  ({elapsed / len(results):.2f}s per image)")


if __name__ == "__main__":
    main()
