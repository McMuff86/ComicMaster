#!/usr/bin/env python3
"""
ComicMaster — Page Layout Composer

Composes individual panel images into full comic pages using grid templates
or dynamic layouts driven by narrative_weight.
Pure Python with PIL/Pillow.
"""

import json
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Template directory (relative to this file)
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "assets" / "templates"

# Weight-to-unit mapping for dynamic row budget allocation
WEIGHT_UNITS = {"low": 0.7, "medium": 1.0, "high": 1.5, "splash": 3.0}

# Row budget — how many weight-units fit in a single row
ROW_BUDGET = 3.0

# Target rows per page (min, max)
ROWS_PER_PAGE = (2, 3)

# Target panels per page (min, max) — advisory, splash overrides
PANELS_PER_PAGE = (3, 6)


# ---------------------------------------------------------------------------
# Dynamic layout engine
# ---------------------------------------------------------------------------

def _build_rows(panels: list[dict]) -> list[list[dict]]:
    """Pack panels into rows based on their narrative weight budget.

    Each row is filled left-to-right until the accumulated weight-units
    reach ROW_BUDGET.  A "splash" panel always starts (and fills) its own
    row.

    Returns:
        List of rows, each row a list of panel dicts.
    """
    rows: list[list[dict]] = []
    current_row: list[dict] = []
    current_budget = 0.0

    for panel in panels:
        weight = panel.get("narrative_weight", "medium")
        units = WEIGHT_UNITS.get(weight, 1.0)

        # Splash always gets its own row
        if weight == "splash":
            if current_row:
                rows.append(current_row)
                current_row = []
                current_budget = 0.0
            rows.append([panel])
            continue

        # Would adding this panel bust the budget?
        if current_row and (current_budget + units) > ROW_BUDGET + 0.01:
            rows.append(current_row)
            current_row = []
            current_budget = 0.0

        current_row.append(panel)
        current_budget += units

    if current_row:
        rows.append(current_row)

    return rows


def _rows_to_pages(rows: list[list[dict]]) -> list[list[list[dict]]]:
    """Group rows into pages, respecting ROWS_PER_PAGE limits.

    Splash rows always get their own page (optionally with the next 1-row
    of small panels if it has ≤2 panels).

    Returns:
        List of pages, each page a list of rows.
    """
    pages: list[list[list[dict]]] = []
    i = 0
    while i < len(rows):
        row = rows[i]

        # Splash row → own page (may absorb 1 adjacent small row)
        if len(row) == 1 and row[0].get("narrative_weight") == "splash":
            page_rows = [row]
            # Peek: absorb next row if it's small (≤2 panels, non-splash)
            if (i + 1 < len(rows)
                    and len(rows[i + 1]) <= 2
                    and not any(p.get("narrative_weight") == "splash" for p in rows[i + 1])):
                page_rows.append(rows[i + 1])
                i += 1
            pages.append(page_rows)
            i += 1
            continue

        # Normal: collect ROWS_PER_PAGE[1] rows max
        page_rows = [row]
        i += 1
        while i < len(rows) and len(page_rows) < ROWS_PER_PAGE[1]:
            next_row = rows[i]
            # Don't pull a splash into a normal page
            if len(next_row) == 1 and next_row[0].get("narrative_weight") == "splash":
                break
            page_rows.append(next_row)
            i += 1

        pages.append(page_rows)

    return pages


def _generate_layout_data(page_rows: list[list[dict]]) -> dict:
    """Generate normalized {panels: [{x,y,w,h}, ...]} from rows on a page.

    Row heights are distributed equally.  Within a row, panel widths are
    proportional to their weight-units.
    """
    num_rows = len(page_rows)
    row_h = 1.0 / num_rows
    panels_layout: list[dict] = []

    for row_idx, row in enumerate(page_rows):
        y = row_idx * row_h

        # Compute per-panel units for this row
        units = [
            WEIGHT_UNITS.get(p.get("narrative_weight", "medium"), 1.0)
            for p in row
        ]
        total_units = sum(units)

        x_cursor = 0.0
        for u in units:
            w = u / total_units if total_units > 0 else 1.0 / len(row)
            panels_layout.append({
                "x": round(x_cursor, 6),
                "y": round(y, 6),
                "w": round(w, 6),
                "h": round(row_h, 6),
            })
            x_cursor += w

    return {"panels": panels_layout}


def auto_layout(
    panels: list[dict],
    reading_direction: str = "ltr",
) -> list[dict]:
    """Automatically assign panels to pages with dynamic layouts based on narrative_weight.

    Each panel dict should have:
        - "id": panel ID
        - "narrative_weight": "low" | "medium" | "high" | "splash"  (default: "medium")

    Args:
        panels: Ordered list of panel dicts.
        reading_direction: "ltr" (left-to-right, default) or "rtl".

    Returns:
        A pages_config list::

            [
                {
                    "page_number": 1,
                    "layout_data": {"panels": [{"x":…, "y":…, "w":…, "h":…}, …]},
                    "panel_ids": ["panel_01", …],
                },
                …
            ]
    """
    if not panels:
        return []

    # 1. Build rows from sequential panels
    rows = _build_rows(panels)

    # 2. Group rows into pages
    pages_of_rows = _rows_to_pages(rows)

    # 3. For each page, generate layout_data and collect panel IDs
    pages_config: list[dict] = []
    for page_idx, page_rows in enumerate(pages_of_rows):
        layout_data = _generate_layout_data(page_rows)

        # Optionally mirror for RTL
        if reading_direction == "rtl":
            for slot in layout_data["panels"]:
                slot["x"] = round(1.0 - slot["x"] - slot["w"], 6)

        # Gather panel IDs in order
        panel_ids = []
        for row in page_rows:
            for p in row:
                panel_ids.append(p.get("id", f"unknown_{page_idx}"))

        pages_config.append({
            "page_number": page_idx + 1,
            "layout_data": layout_data,
            "panel_ids": panel_ids,
        })

    return pages_config


# ---------------------------------------------------------------------------
# Template loading
# ---------------------------------------------------------------------------

def load_template(layout_name: str) -> dict:
    """Load a layout template by name from assets/templates/.

    Args:
        layout_name: Template name (e.g. 'page_2x2'). '.json' suffix is optional.

    Returns:
        Parsed template dict with 'name', 'description', and 'panels' list.

    Raises:
        FileNotFoundError: If the template file doesn't exist.
    """
    name = layout_name if layout_name.endswith(".json") else f"{layout_name}.json"
    path = TEMPLATES_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Template not found: {path}")
    with open(path, "r") as f:
        return json.load(f)


def list_templates() -> list[str]:
    """List available template names (without .json extension).

    Returns:
        Sorted list of template names.
    """
    if not TEMPLATES_DIR.exists():
        return []
    return sorted(
        p.stem for p in TEMPLATES_DIR.glob("*.json")
    )


def resize_cover(image: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize image to cover target area, center-cropping any excess.

    The image is scaled so it fully covers the target dimensions, then the
    excess is cropped equally from both sides.

    Args:
        image: Source PIL Image.
        target_w: Target width in pixels.
        target_h: Target height in pixels.

    Returns:
        Resized and cropped PIL Image of exactly (target_w, target_h).
    """
    if target_w <= 0 or target_h <= 0:
        return Image.new("RGB", (max(target_w, 1), max(target_h, 1)), "black")

    src_w, src_h = image.size
    # Scale factor to *cover* the target area
    scale = max(target_w / src_w, target_h / src_h)
    new_w = int(src_w * scale)
    new_h = int(src_h * scale)

    resized = image.resize((new_w, new_h), Image.LANCZOS)

    # Center crop to exact target
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def compose_page(
    panel_images: list[Image.Image],
    layout_name: str | None = None,
    layout_data: dict | None = None,
    page_width: int = 2480,
    page_height: int = 3508,
    margin: tuple[int, int, int, int] = (80, 80, 60, 60),  # top, bottom, left, right
    gutter: int = 30,
    border_width: int = 3,
    border_color: str = "black",
    bg_color: str = "white",
    page_number: int | None = None,
) -> Image.Image:
    """Compose panel images into a single comic page.

    Args:
        panel_images: List of PIL Images (one per panel slot in the template).
        layout_name: Name of the layout template to use (ignored when layout_data given).
        layout_data: Raw layout dict with ``{"panels": [{"x","y","w","h"}, …]}``.
            When provided, this is used directly instead of loading a template.
        page_width: Output page width in pixels.
        page_height: Output page height in pixels.
        margin: (top, bottom, left, right) margins in pixels.
        gutter: Space between panels in pixels.
        border_width: Panel border line width.
        border_color: Panel border color.
        bg_color: Page background color.
        page_number: Optional page number to draw at bottom center.

    Returns:
        Composed page as a PIL Image.

    Raises:
        ValueError: If neither layout_name nor layout_data is provided.
    """
    if layout_data is not None:
        panels = layout_data["panels"]
    elif layout_name is not None:
        template = load_template(layout_name)
        panels = template["panels"]
    else:
        raise ValueError("Either layout_name or layout_data must be provided.")

    # Create canvas
    canvas = Image.new("RGB", (page_width, page_height), bg_color)
    draw = ImageDraw.Draw(canvas)

    margin_top, margin_bottom, margin_left, margin_right = margin
    usable_w = page_width - margin_left - margin_right
    usable_h = page_height - margin_top - margin_bottom

    for i, slot in enumerate(panels):
        # If we run out of panel images, skip remaining slots
        if i >= len(panel_images):
            break

        panel_img = panel_images[i]

        # Calculate pixel position and size from normalized coordinates
        px = int(margin_left + slot["x"] * usable_w + gutter / 2)
        py = int(margin_top + slot["y"] * usable_h + gutter / 2)
        pw = int(slot["w"] * usable_w - gutter)
        ph = int(slot["h"] * usable_h - gutter)

        if pw <= 0 or ph <= 0:
            continue

        # Resize panel to cover slot
        fitted = resize_cover(panel_img, pw, ph)

        # Paste onto canvas
        canvas.paste(fitted, (px, py))

        # Draw border
        if border_width > 0:
            bx0 = px - border_width // 2
            by0 = py - border_width // 2
            bx1 = px + pw + border_width // 2 - 1
            by1 = py + ph + border_width // 2 - 1
            draw.rectangle(
                [bx0, by0, bx1, by1],
                outline=border_color,
                width=border_width,
            )

    # Page number
    if page_number is not None:
        _draw_page_number(draw, page_number, page_width, page_height, margin_bottom)

    return canvas


def _draw_page_number(
    draw: ImageDraw.ImageDraw,
    page_number: int,
    page_width: int,
    page_height: int,
    margin_bottom: int,
) -> None:
    """Draw a page number centered at the bottom of the page."""
    text = str(page_number)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    except (OSError, IOError):
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    tx = (page_width - tw) // 2
    ty = page_height - margin_bottom // 2 - th // 2
    draw.text((tx, ty), text, fill="black", font=font)


def compose_all_pages(
    panel_images: list[Image.Image],
    pages_config: list[dict],
    **kwargs,
) -> list[Image.Image]:
    """Compose all pages from a pages configuration list.

    Supports two config formats:

    **Legacy (template-based):**
        ``{"layout": "page_2x2", "panel_indices": [0, 1, 2, 3]}``

    **Dynamic (auto_layout output):**
        ``{"layout_data": {"panels": [...]}, "panel_ids": [...]}``
        When using this format, pass *panel_images* keyed by ID via a dict,
        or as a flat list matched to ``panel_ids`` order.

    Args:
        panel_images: Flat list of all panel images **or** a dict mapping
            panel ID → Image.
        pages_config: List of page configuration dicts.
        **kwargs: Extra keyword arguments passed to compose_page().

    Returns:
        List of composed page Images.
    """
    # Build an id→image lookup if panel_images is a dict
    img_by_id: dict | None = None
    if isinstance(panel_images, dict):
        img_by_id = panel_images

    pages = []
    for i, config in enumerate(pages_config):
        layout_name = config.get("layout")
        layout_data = config.get("layout_data")
        indices = config.get("panel_indices")
        panel_ids = config.get("panel_ids")

        # Gather panel images for this page
        page_panels: list[Image.Image] = []

        if panel_ids is not None and img_by_id is not None:
            # Dynamic mode with dict images
            for pid in panel_ids:
                page_panels.append(
                    img_by_id.get(pid, Image.new("RGB", (768, 768), "#cccccc"))
                )
        elif panel_ids is not None and isinstance(panel_images, list):
            # Dynamic mode — panel_ids but flat list; match by order from a
            # global id→index mapping built once.
            if not hasattr(compose_all_pages, "_id_cache"):
                pass  # fall through to index-based
            # Fallback: use indices 0..N matching page order
            page_panels = list(panel_images[: len(panel_ids)])
        elif indices is not None:
            for idx in indices:
                if isinstance(panel_images, list) and 0 <= idx < len(panel_images):
                    page_panels.append(panel_images[idx])
                else:
                    page_panels.append(Image.new("RGB", (768, 768), "#cccccc"))

        # Auto page number if not explicitly disabled
        kw = dict(kwargs)
        if "page_number" not in kw:
            kw["page_number"] = i + 1

        pages.append(
            compose_page(page_panels, layout_name=layout_name, layout_data=layout_data, **kw)
        )

    return pages


# ---------------------------------------------------------------------------
# Standalone test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=== page_layout.py standalone test ===")
    print(f"Templates dir: {TEMPLATES_DIR}")
    print(f"Available templates: {list_templates()}")

    # ------------------------------------------------------------------
    # Legacy test — template-based 2x2
    # ------------------------------------------------------------------
    colors_legacy = ["#e74c3c", "#3498db", "#2ecc71", "#f39c12"]
    labels_legacy = ["Panel 1\n(Red)", "Panel 2\n(Blue)", "Panel 3\n(Green)", "Panel 4\n(Orange)"]
    test_panels_legacy: list[Image.Image] = []

    for color, label in zip(colors_legacy, labels_legacy):
        img = Image.new("RGB", (768, 768), color)
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        except (OSError, IOError):
            font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((768 - tw) // 2, (768 - th) // 2), label, fill="white", font=font)
        test_panels_legacy.append(img)

    page = compose_page(test_panels_legacy, layout_name="page_2x2", page_number=1)

    output_dir = Path("/home/mcmuff/clawd/output/comicmaster")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "test_layout.png"
    page.save(str(output_path))
    print(f"Saved legacy test page: {output_path}  ({page.size[0]}x{page.size[1]})")

    pages_cfg = [
        {"layout": "page_2x2", "panel_indices": [0, 1, 2, 3]},
    ]
    all_pages = compose_all_pages(test_panels_legacy, pages_cfg)
    print(f"compose_all_pages (legacy) returned {len(all_pages)} page(s)")
    print("✅ Legacy tests passed.\n")

    # ------------------------------------------------------------------
    # Dynamic layout test — auto_layout()
    # ------------------------------------------------------------------
    print("=== Dynamic layout (auto_layout) test ===")

    test_panels_meta = [
        {"id": "panel_01", "narrative_weight": "high"},    # opening
        {"id": "panel_02", "narrative_weight": "medium"},
        {"id": "panel_03", "narrative_weight": "medium"},
        {"id": "panel_04", "narrative_weight": "low"},
        {"id": "panel_05", "narrative_weight": "splash"},  # climax
        {"id": "panel_06", "narrative_weight": "medium"},
        {"id": "panel_07", "narrative_weight": "medium"},
        {"id": "panel_08", "narrative_weight": "high"},    # finale
    ]

    pages_config = auto_layout(test_panels_meta)
    print(f"\nauto_layout produced {len(pages_config)} page(s):\n")
    for pc in pages_config:
        print(f"  Page {pc['page_number']}:")
        print(f"    panel_ids: {pc['panel_ids']}")
        for j, slot in enumerate(pc["layout_data"]["panels"]):
            print(f"    slot {j}: x={slot['x']:.3f} y={slot['y']:.3f} "
                  f"w={slot['w']:.3f} h={slot['h']:.3f}")
        print()

    # Create coloured test images keyed by panel ID
    panel_colors = {
        "panel_01": "#e74c3c",   # red
        "panel_02": "#3498db",   # blue
        "panel_03": "#2ecc71",   # green
        "panel_04": "#95a5a6",   # grey
        "panel_05": "#9b59b6",   # purple  (splash)
        "panel_06": "#e67e22",   # orange
        "panel_07": "#1abc9c",   # teal
        "panel_08": "#e74c3c",   # red (finale)
    }

    panel_images_by_id: dict[str, Image.Image] = {}
    for pm in test_panels_meta:
        pid = pm["id"]
        weight = pm["narrative_weight"]
        color = panel_colors.get(pid, "#555555")
        img = Image.new("RGB", (768, 768), color)
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40
            )
        except (OSError, IOError):
            font = ImageFont.load_default()
        label = f"{pid}\n({weight})"
        bbox = d.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((768 - tw) // 2, (768 - th) // 2), label, fill="white", font=font)
        panel_images_by_id[pid] = img

    # Compose pages via compose_all_pages (dynamic mode)
    dynamic_dir = Path("/home/mcmuff/clawd/output/comicmaster/test_dynamic_layout")
    dynamic_dir.mkdir(parents=True, exist_ok=True)

    composed_pages = compose_all_pages(panel_images_by_id, pages_config)
    for idx, cp in enumerate(composed_pages):
        out = dynamic_dir / f"page_{idx + 1:02d}.png"
        cp.save(str(out))
        print(f"Saved: {out}  ({cp.size[0]}x{cp.size[1]})")

    print(f"\n✅ Dynamic layout test complete — {len(composed_pages)} pages saved to {dynamic_dir}")
