"""
ComicMaster – Story Plan validation and enrichment.

This module does NOT call any LLM.  Claude generates the story plan;
this script validates, enriches, and summarises it.
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

# Allow running as a standalone script *or* as part of the package.
try:
    from .utils import (
        available_templates,
        get_template,
        load_config,
        save_story_plan,
        template_slot_count,
    )
except ImportError:
    from utils import (  # type: ignore[no-redef]
        available_templates,
        get_template,
        load_config,
        save_story_plan,
        template_slot_count,
    )

# ── Constants ──────────────────────────────────────────────────────────────
VALID_STYLES = {"manga", "western", "cartoon", "realistic", "noir"}
VALID_CAMERA_ANGLES = {
    "eye_level", "low_angle", "high_angle", "birds_eye",
    "worms_eye", "dutch_angle", "over_the_shoulder",
}
VALID_SHOT_TYPES = {
    "extreme_close_up", "close_up", "medium_close_up",
    "medium", "medium_long", "long", "extreme_long",
}
VALID_MOODS = {
    "neutral", "happy", "sad", "tense", "mysterious",
    "dramatic", "comedic", "romantic", "dark", "hopeful",
}
VALID_LIGHTING = {
    "natural", "dramatic", "noir", "soft", "sunset",
    "moonlight", "neon", "studio",
}
VALID_NARRATIVE_WEIGHTS = {"low", "medium", "high", "splash"}
VALID_EMOTIONS = {
    "happy", "sad", "angry", "surprised", "scared",
    "determined", "tired", "confused", "neutral",
}
POSITION_HINTS = ["top_left", "top_right", "bottom_left", "bottom_right"]

# ── Sequential Composition Constants ──────────────────────────────────────
VALID_GAZE_DIRECTIONS = {"left", "right", "center", "up", "down"}
VALID_SUBJECT_POSITIONS = {"left_third", "center", "right_third"}
VALID_SPATIAL_RELATIONS = {
    "same_location", "cut_to", "time_skip", "flashback", "parallel",
}
VALID_FOCAL_POINTS = {
    "upper_left", "upper_right", "lower_left", "lower_right", "center",
}

# Shot types that count as "establishing" shots
ESTABLISHING_SHOTS = {"wide", "extreme_wide", "long", "extreme_long"}


# ── Validation ─────────────────────────────────────────────────────────────
def validate_story_plan(plan: dict) -> tuple[bool, list[str]]:
    """Validate a story plan dict against the ComicMaster schema.

    Returns ``(is_valid, errors)`` where *errors* is a list of human-readable
    messages (empty when valid).
    """
    errors: list[str] = []

    # ---- Top-level required fields ----------------------------------------
    if not isinstance(plan.get("title"), str) or not plan["title"].strip():
        errors.append("Missing or empty required field: title")

    style = plan.get("style")
    if not isinstance(style, str) or style not in VALID_STYLES:
        errors.append(
            f"Invalid style '{style}'. Must be one of: {', '.join(sorted(VALID_STYLES))}"
        )

    # ---- Characters -------------------------------------------------------
    characters = plan.get("characters")
    if not isinstance(characters, list) or len(characters) < 1:
        errors.append("'characters' must be a non-empty list")
        char_ids: set[str] = set()
    else:
        char_ids = set()
        for i, ch in enumerate(characters):
            prefix = f"characters[{i}]"
            if not isinstance(ch, dict):
                errors.append(f"{prefix}: must be a dict")
                continue
            for field in ("id", "name", "visual_description"):
                if not isinstance(ch.get(field), str) or not ch[field].strip():
                    errors.append(f"{prefix}: missing or empty field '{field}'")
            cid = ch.get("id")
            if isinstance(cid, str):
                if cid in char_ids:
                    errors.append(f"{prefix}: duplicate character id '{cid}'")
                char_ids.add(cid)

    # ---- Panels -----------------------------------------------------------
    panels = plan.get("panels")
    if not isinstance(panels, list) or len(panels) < 1:
        errors.append("'panels' must be a non-empty list")
        panel_ids: set[str] = set()
    else:
        panel_ids = set()
        for i, p in enumerate(panels):
            prefix = f"panels[{i}]"
            if not isinstance(p, dict):
                errors.append(f"{prefix}: must be a dict")
                continue
            # Required scalar fields
            for field in ("id", "scene", "action"):
                if not isinstance(p.get(field), str) or not p[field].strip():
                    errors.append(f"{prefix}: missing or empty field '{field}'")
            if not isinstance(p.get("sequence"), int):
                errors.append(f"{prefix}: 'sequence' must be an int")
            # Panel id uniqueness
            pid = p.get("id")
            if isinstance(pid, str):
                if pid in panel_ids:
                    errors.append(f"{prefix}: duplicate panel id '{pid}'")
                panel_ids.add(pid)
            # characters_present
            cp = p.get("characters_present")
            if not isinstance(cp, list):
                errors.append(f"{prefix}: 'characters_present' must be a list")
            else:
                for cid in cp:
                    if cid not in char_ids:
                        errors.append(
                            f"{prefix}: character '{cid}' not found in characters list"
                        )
            # Optional dialogue validation
            dialogue = p.get("dialogue")
            if dialogue is not None:
                if not isinstance(dialogue, list):
                    errors.append(f"{prefix}: 'dialogue' must be a list if present")
                else:
                    for di, d in enumerate(dialogue):
                        dp = f"{prefix}.dialogue[{di}]"
                        if not isinstance(d, dict):
                            errors.append(f"{dp}: must be a dict")
                            continue
                        if not isinstance(d.get("character_id"), str):
                            errors.append(f"{dp}: missing 'character_id'")
                        elif d["character_id"] not in char_ids:
                            errors.append(
                                f"{dp}: character '{d['character_id']}' not in characters"
                            )
                        if not isinstance(d.get("text"), str) or not d["text"].strip():
                            errors.append(f"{dp}: missing or empty 'text'")

            # Optional expanded shot-list fields
            if "character_poses" in p and not isinstance(p["character_poses"], str):
                errors.append(f"{prefix}: 'character_poses' must be a string if present")
            if "character_emotions" in p:
                ce = p["character_emotions"]
                if isinstance(ce, str):
                    # single emotion keyword
                    pass
                elif isinstance(ce, list):
                    for ei, em in enumerate(ce):
                        if not isinstance(em, str):
                            errors.append(f"{prefix}.character_emotions[{ei}]: must be a string")
                else:
                    errors.append(f"{prefix}: 'character_emotions' must be a string or list if present")
            if "lighting" in p:
                if not isinstance(p["lighting"], str):
                    errors.append(f"{prefix}: 'lighting' must be a string if present")
            if "background_detail" in p:
                if not isinstance(p["background_detail"], str):
                    errors.append(f"{prefix}: 'background_detail' must be a string if present")
            if "narrative_weight" in p:
                nw = p["narrative_weight"]
                if not isinstance(nw, str) or nw not in VALID_NARRATIVE_WEIGHTS:
                    errors.append(
                        f"{prefix}: 'narrative_weight' must be one of "
                        f"{', '.join(sorted(VALID_NARRATIVE_WEIGHTS))}"
                    )

            # --- Sequential composition fields (all optional) ---
            if "gaze_direction" in p:
                gd = p["gaze_direction"]
                if not isinstance(gd, str) or gd not in VALID_GAZE_DIRECTIONS:
                    errors.append(
                        f"{prefix}: 'gaze_direction' must be one of "
                        f"{', '.join(sorted(VALID_GAZE_DIRECTIONS))}"
                    )
            if "subject_position" in p:
                sp = p["subject_position"]
                if not isinstance(sp, str) or sp not in VALID_SUBJECT_POSITIONS:
                    errors.append(
                        f"{prefix}: 'subject_position' must be one of "
                        f"{', '.join(sorted(VALID_SUBJECT_POSITIONS))}"
                    )
            if "connects_to" in p:
                ct = p["connects_to"]
                if not isinstance(ct, str):
                    errors.append(f"{prefix}: 'connects_to' must be a string")
                # Note: we validate the target panel exists after all panels are parsed
            if "spatial_relation" in p:
                sr = p["spatial_relation"]
                if not isinstance(sr, str) or sr not in VALID_SPATIAL_RELATIONS:
                    errors.append(
                        f"{prefix}: 'spatial_relation' must be one of "
                        f"{', '.join(sorted(VALID_SPATIAL_RELATIONS))}"
                    )
            if "focal_point" in p:
                fp = p["focal_point"]
                if not isinstance(fp, str) or fp not in VALID_FOCAL_POINTS:
                    errors.append(
                        f"{prefix}: 'focal_point' must be one of "
                        f"{', '.join(sorted(VALID_FOCAL_POINTS))}"
                    )

    # ---- Cross-panel references (connects_to) ----------------------------
    if isinstance(panels, list):
        for p in panels:
            ct = p.get("connects_to")
            if isinstance(ct, str) and ct not in panel_ids:
                errors.append(
                    f"Panel '{p.get('id')}': 'connects_to' references "
                    f"unknown panel '{ct}'"
                )

    # ---- Pages ------------------------------------------------------------
    pages = plan.get("pages")
    known_templates = available_templates()

    if not isinstance(pages, list):
        errors.append("'pages' must be a list")
    # Empty pages list is valid — auto_assign_layouts() will fill it during enrichment
    else:
        assigned_panels: dict[str, int] = {}  # panel_id → count of assignments
        for i, pg in enumerate(pages):
            prefix = f"pages[{i}]"
            if not isinstance(pg, dict):
                errors.append(f"{prefix}: must be a dict")
                continue
            if not isinstance(pg.get("page_number"), int):
                errors.append(f"{prefix}: 'page_number' must be an int")
            layout = pg.get("layout")
            if not isinstance(layout, str) or not layout.strip():
                errors.append(f"{prefix}: missing or empty 'layout'")
            elif layout not in known_templates:
                errors.append(
                    f"{prefix}: unknown layout '{layout}'. "
                    f"Available: {', '.join(known_templates)}"
                )
            else:
                # Check slot count matches panel count on this page
                slots = template_slot_count(layout)
                pids = pg.get("panel_ids", [])
                if slots is not None and len(pids) != slots:
                    errors.append(
                        f"{prefix}: layout '{layout}' has {slots} slots but "
                        f"{len(pids)} panel_ids provided"
                    )

            pids = pg.get("panel_ids")
            if not isinstance(pids, list):
                errors.append(f"{prefix}: 'panel_ids' must be a list")
            else:
                for pid in pids:
                    if pid not in panel_ids:
                        errors.append(
                            f"{prefix}: panel '{pid}' not found in panels list"
                        )
                    assigned_panels[pid] = assigned_panels.get(pid, 0) + 1

        # Every panel must appear exactly once (only check if pages are defined)
        if len(pages) > 0:
            for pid in panel_ids:
                count = assigned_panels.get(pid, 0)
                if count == 0:
                    errors.append(f"Panel '{pid}' is not assigned to any page")
                elif count > 1:
                    errors.append(
                        f"Panel '{pid}' is assigned to {count} pages (must be exactly 1)"
                    )

    return (len(errors) == 0, errors)


# ── Enrichment ─────────────────────────────────────────────────────────────
def enrich_story_plan(plan: dict) -> dict:
    """Return a copy of *plan* with sensible defaults filled in."""
    plan = copy.deepcopy(plan)
    config = load_config()
    defaults = config.get("defaults", {})

    # Top-level defaults
    plan.setdefault("reading_direction", defaults.get("reading_direction", "ltr"))
    plan.setdefault("preset", defaults.get("preset", "dreamshaperXL"))

    # Panel-level defaults
    panels = plan.get("panels", [])
    panels_sorted = sorted(panels, key=lambda p: p.get("sequence", 0))

    for panel in panels:
        panel.setdefault("camera_angle", "eye_level")
        panel.setdefault("shot_type", "medium")
        panel.setdefault("mood", "neutral")
        panel.setdefault("lighting", "natural")
        panel.setdefault("narrative_weight", "medium")

        # Dialogue defaults
        for di, d in enumerate(panel.get("dialogue", [])):
            d.setdefault("type", "speech")
            d.setdefault("position_hint", POSITION_HINTS[di % len(POSITION_HINTS)])

    # --- Sequential composition auto-enrichment ---
    _enrich_sequential_fields(panels_sorted)

    # --- Dialogue reading order ---
    _enrich_dialogue_positions(panels)

    # --- Shot progression validation & auto-fix ---
    warnings = validate_shot_progression(panels_sorted, auto_fix=True)
    plan.setdefault("_enrichment_warnings", [])
    plan["_enrichment_warnings"].extend(warnings)

    return plan


def _enrich_sequential_fields(panels_sorted: list[dict]) -> None:
    """Auto-enrich sequential composition fields on panels (sorted by sequence).

    Modifies panels in-place.  Only sets fields that are not already present.
    """
    panel_map = {p["id"]: p for p in panels_sorted if "id" in p}

    for idx, panel in enumerate(panels_sorted):
        seq = panel.get("sequence", idx + 1)
        has_dialogue = bool(panel.get("dialogue"))
        dialogue = panel.get("dialogue", [])

        # --- gaze_direction ---
        if "gaze_direction" not in panel:
            if has_dialogue and len(dialogue) >= 1:
                # For dialogue panels: alternate left/right based on who speaks
                # If it's a conversation, the speaker's gaze should face the
                # other character (left/right alternating)
                speaker_id = dialogue[0].get("character_id", "")
                # Use a simple hash-based approach: even hash → right, odd → left
                speaker_hash = sum(ord(c) for c in speaker_id)
                panel["gaze_direction"] = "right" if speaker_hash % 2 == 0 else "left"
            else:
                # Non-dialogue panels: alternate based on sequence
                panel["gaze_direction"] = "right" if seq % 2 == 1 else "left"

        # --- subject_position ---
        if "subject_position" not in panel:
            if panel.get("narrative_weight") == "splash":
                panel["subject_position"] = "center"
            elif seq % 2 == 1:
                panel["subject_position"] = "right_third"
            else:
                panel["subject_position"] = "left_third"

        # --- connects_to ---
        if "connects_to" not in panel and idx < len(panels_sorted) - 1:
            next_panel = panels_sorted[idx + 1]
            panel["connects_to"] = next_panel.get("id", "")

        # --- spatial_relation ---
        if "spatial_relation" not in panel and idx < len(panels_sorted) - 1:
            next_panel = panels_sorted[idx + 1]
            current_scene = panel.get("scene", "").strip().lower()
            next_scene = next_panel.get("scene", "").strip().lower()
            # Detect same location by checking if scenes share significant words
            if current_scene and next_scene:
                curr_words = set(current_scene.split())
                next_words = set(next_scene.split())
                # Remove very common words
                stopwords = {"a", "an", "the", "at", "in", "on", "of", "and", "with"}
                curr_sig = curr_words - stopwords
                next_sig = next_words - stopwords
                overlap = curr_sig & next_sig
                if len(overlap) >= 2 or current_scene == next_scene:
                    panel["spatial_relation"] = "same_location"
                else:
                    panel["spatial_relation"] = "cut_to"
            else:
                panel["spatial_relation"] = "cut_to"

        # --- focal_point ---
        if "focal_point" not in panel:
            # Default focal point based on subject position and gaze
            subj_pos = panel.get("subject_position", "center")
            gaze = panel.get("gaze_direction", "center")
            if subj_pos == "left_third":
                panel["focal_point"] = "upper_left" if gaze in ("up", "left") else "lower_left"
            elif subj_pos == "right_third":
                panel["focal_point"] = "upper_right" if gaze in ("up", "right") else "lower_right"
            else:
                panel["focal_point"] = "center"


def _enrich_dialogue_positions(panels: list[dict]) -> None:
    """Validate and set dialogue position_hints for correct reading order.

    Reading order: top_left → top_right → bottom_left → bottom_right.
    The first speaker should be top_left, second top_right, etc.
    """
    for panel in panels:
        dialogue = panel.get("dialogue", [])
        if len(dialogue) <= 1:
            continue

        # Assign position hints based on speaker order
        # First speaker = higher + lefter position
        reading_order = ["top_left", "top_right", "bottom_left", "bottom_right"]
        for di, d in enumerate(dialogue):
            if di < len(reading_order):
                d["position_hint"] = reading_order[di]


def validate_shot_progression(
    panels_sorted: list[dict],
    auto_fix: bool = False,
) -> list[str]:
    """Validate shot type progression across panels.

    Checks:
    1. No more than 3 consecutive panels with the same shot type
    2. Each new scene should start with an establishing shot (wide/extreme_wide/long/extreme_long)
    3. Dialogue speaker changes should be accompanied by shot type changes

    Args:
        panels_sorted: Panels sorted by sequence.
        auto_fix: If True, automatically fix detected issues.

    Returns:
        List of warning strings.
    """
    warnings: list[str] = []

    if not panels_sorted:
        return warnings

    # --- Check 1: No >3 consecutive identical shot types ---
    run_length = 1
    for i in range(1, len(panels_sorted)):
        if panels_sorted[i].get("shot_type") == panels_sorted[i - 1].get("shot_type"):
            run_length += 1
            if run_length > 3:
                pid = panels_sorted[i].get("id", f"seq{panels_sorted[i].get('sequence')}")
                shot = panels_sorted[i].get("shot_type", "?")
                warnings.append(
                    f"Shot repetition: panel '{pid}' is the {run_length}th "
                    f"consecutive '{shot}' shot"
                )
                if auto_fix:
                    # Vary the shot type
                    alternatives = ["medium", "close_up", "medium_close_up", "long"]
                    for alt in alternatives:
                        if alt != shot:
                            panels_sorted[i]["shot_type"] = alt
                            panels_sorted[i].setdefault("_auto_fixed", []).append(
                                f"shot_type: {shot} → {alt}"
                            )
                            break
                    run_length = 1  # reset counter
        else:
            run_length = 1

    # --- Check 2: Scene should open with an establishing shot ---
    seen_scenes: set[str] = set()
    for panel in panels_sorted:
        scene = panel.get("scene", "").strip().lower()
        if not scene:
            continue
        # Detect "new scene" by a scene string we haven't seen yet
        scene_key = scene[:40]  # use first 40 chars as key
        if scene_key not in seen_scenes:
            seen_scenes.add(scene_key)
            shot = panel.get("shot_type", "medium")
            if shot not in ESTABLISHING_SHOTS:
                pid = panel.get("id", f"seq{panel.get('sequence')}")
                warnings.append(
                    f"Scene opening: panel '{pid}' starts a new scene "
                    f"with '{shot}' instead of an establishing shot"
                )
                if auto_fix:
                    old_shot = panel.get("shot_type", "medium")
                    panel["shot_type"] = "long"
                    panel.setdefault("_auto_fixed", []).append(
                        f"shot_type: {old_shot} → long (scene opener)"
                    )

    # --- Check 3: Dialogue speaker change should vary shot type ---
    prev_speaker = None
    prev_shot = None
    for panel in panels_sorted:
        dialogue = panel.get("dialogue", [])
        if not dialogue:
            prev_speaker = None
            prev_shot = None
            continue
        current_speaker = dialogue[0].get("character_id", "")
        current_shot = panel.get("shot_type", "medium")
        if prev_speaker and current_speaker and prev_speaker != current_speaker:
            if current_shot == prev_shot:
                pid = panel.get("id", f"seq{panel.get('sequence')}")
                warnings.append(
                    f"Dialogue monotony: panel '{pid}' switches speaker "
                    f"but keeps same shot type '{current_shot}'"
                )
                if auto_fix:
                    # Alternate between medium and medium_close_up for dialogue
                    new_shot = "medium_close_up" if current_shot == "medium" else "medium"
                    panel["shot_type"] = new_shot
                    panel.setdefault("_auto_fixed", []).append(
                        f"shot_type: {current_shot} → {new_shot} (dialogue variation)"
                    )
        prev_speaker = current_speaker
        prev_shot = panel.get("shot_type", "medium")

    return warnings


# ── Auto-layout ────────────────────────────────────────────────────────────
def auto_assign_layouts(plan: dict) -> dict:
    """If pages are empty/missing, automatically group panels into pages.

    Strategy:
    - Default unit is ``page_2x2`` (4 slots).
    - ``<= 4`` panels → single ``page_2x2``.
    - ``<= 8`` panels → two ``page_2x2`` (or one ``page_2x4`` if exactly 8).
    - Larger counts: fill ``page_2x2`` (4) and ``page_2x3`` (6) as needed.
    - If the first panel has ``narrative_weight == "high"``, the first page
      becomes ``page_action`` (4 slots).
    """
    plan = copy.deepcopy(plan)
    panels = plan.get("panels", [])
    if not panels:
        return plan

    # Sort by sequence
    panels_sorted = sorted(panels, key=lambda p: p.get("sequence", 0))
    panel_ids = [p["id"] for p in panels_sorted]
    total = len(panel_ids)

    pages: list[dict] = []
    idx = 0  # pointer into panel_ids
    page_num = 1

    # First-page override?
    first_panel_high = panels_sorted[0].get("narrative_weight") == "high" if panels_sorted else False
    first_page_layout = "page_action" if first_panel_high and total >= 4 else None

    if first_page_layout:
        slots = template_slot_count(first_page_layout) or 4
        pages.append({
            "page_number": page_num,
            "layout": first_page_layout,
            "panel_ids": panel_ids[idx:idx + slots],
        })
        idx += slots
        page_num += 1

    remaining = total - idx

    if remaining <= 0:
        pass  # all panels already assigned
    elif remaining <= 4:
        # Pad list for a full page_2x2 is NOT needed — we allow fewer only if
        # we have that exact template.  But spec says slot count must match,
        # so we try to find a matching template.
        layout = _best_layout_for(remaining)
        pages.append({
            "page_number": page_num,
            "layout": layout,
            "panel_ids": panel_ids[idx:idx + remaining],
        })
        idx += remaining
        page_num += 1
    elif remaining == 8:
        # One page_2x4 or two page_2x2
        pages.append({
            "page_number": page_num,
            "layout": "page_2x4",
            "panel_ids": panel_ids[idx:idx + 8],
        })
        idx += 8
        page_num += 1
    else:
        # Fill with page_2x2 (4) and page_2x3 (6)
        while idx < total:
            left = total - idx
            if left >= 6 and (left % 4 != 0):
                # Use page_2x3 to avoid awkward remainders
                layout, slots = "page_2x3", 6
            elif left >= 4:
                layout, slots = "page_2x2", 4
            else:
                layout = _best_layout_for(left)
                slots = template_slot_count(layout) or left
            # Don't overshoot
            take = min(slots, left)
            pages.append({
                "page_number": page_num,
                "layout": layout,
                "panel_ids": panel_ids[idx:idx + take],
            })
            idx += take
            page_num += 1

    plan["pages"] = pages
    return plan


def _best_layout_for(n: int) -> str:
    """Pick the best template for exactly *n* panels."""
    # Map slot count → preferred layout name
    slot_map: dict[int, str] = {}
    for name in available_templates():
        sc = template_slot_count(name)
        if sc is not None:
            # Prefer simpler/smaller names (alphabetical as tiebreaker)
            if sc not in slot_map or name < slot_map[sc]:
                slot_map[sc] = name

    if n in slot_map:
        return slot_map[n]

    # Fallback: smallest template that fits
    for count in sorted(slot_map):
        if count >= n:
            return slot_map[count]

    # Ultimate fallback
    return "page_2x2"


# ── Summary ────────────────────────────────────────────────────────────────
def plan_summary(plan: dict) -> str:
    """Return a human-readable summary of the story plan."""
    lines: list[str] = []
    lines.append(f"📖 Title:      {plan.get('title', '(untitled)')}")
    lines.append(f"🎨 Style:      {plan.get('style', '?')}")
    lines.append(f"📐 Direction:  {plan.get('reading_direction', '?')}")
    lines.append(f"👤 Characters: {len(plan.get('characters', []))}")
    lines.append(f"🖼  Panels:     {len(plan.get('panels', []))}")
    lines.append(f"📄 Pages:      {len(plan.get('pages', []))}")
    lines.append("")
    lines.append("── Panel overview ──")
    for p in sorted(plan.get("panels", []), key=lambda x: x.get("sequence", 0)):
        desc = p.get("action", p.get("scene", ""))[:60]
        chars = ", ".join(p.get("characters_present", []))
        lines.append(f"  [{p.get('id', '?')}] seq {p.get('sequence', '?')}: {desc}")
        if chars:
            lines.append(f"         characters: {chars}")
        # Shot-list details
        extras = []
        if p.get("lighting") and p["lighting"] != "natural":
            extras.append(f"🔦 {p['lighting']}")
        if p.get("narrative_weight") and p["narrative_weight"] != "medium":
            extras.append(f"⚖️ {p['narrative_weight']}")
        if p.get("character_emotions"):
            emo = p["character_emotions"]
            emo_str = ", ".join(emo) if isinstance(emo, list) else emo
            extras.append(f"😶 {emo_str}")
        if p.get("character_poses"):
            extras.append(f"🧍 {p['character_poses']}")
        if p.get("background_detail"):
            extras.append(f"🏞  {p['background_detail'][:50]}")
        if extras:
            lines.append(f"         {' | '.join(extras)}")
        # Sequential composition fields
        seq_extras = []
        if p.get("gaze_direction"):
            seq_extras.append(f"👁 gaze:{p['gaze_direction']}")
        if p.get("subject_position"):
            seq_extras.append(f"📍 pos:{p['subject_position']}")
        if p.get("spatial_relation"):
            seq_extras.append(f"🔗 {p['spatial_relation']}")
        if p.get("focal_point"):
            seq_extras.append(f"🎯 {p['focal_point']}")
        if seq_extras:
            lines.append(f"         {' | '.join(seq_extras)}")
        if p.get("dialogue"):
            for d in p["dialogue"]:
                speaker = d.get("character_id", "?")
                text = d.get("text", "")[:50]
                lines.append(f'         💬 {speaker}: "{text}"')

    # Show enrichment warnings if any
    warn = plan.get("_enrichment_warnings", [])
    if warn:
        lines.append("")
        lines.append("── ⚠️ Enrichment warnings ──")
        for w in warn:
            lines.append(f"  ⚠️ {w}")

    return "\n".join(lines)


# ── CLI test ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # 1. Create a sample 4-panel story plan
    sample_plan: dict = {
        "title": "The Last Robot",
        "style": "cartoon",
        "characters": [
            {
                "id": "robot",
                "name": "Rusty",
                "visual_description": "Small round robot with rusty orange plating, one big blue eye, stubby legs",
            },
            {
                "id": "cat",
                "name": "Mochi",
                "visual_description": "Fluffy white cat with a black spot on left ear, bright green eyes",
            },
        ],
        "panels": [
            {
                "id": "p1",
                "sequence": 1,
                "scene": "Abandoned junkyard at sunset",
                "action": "Rusty sits alone on a pile of scrap, looking at the sky",
                "characters_present": ["robot"],
                "mood": "sad",
                "narration": "In a world where robots were forgotten...",
            },
            {
                "id": "p2",
                "sequence": 2,
                "scene": "Same junkyard, ground level",
                "action": "Mochi walks into frame, curious, tail up",
                "characters_present": ["cat"],
                "camera_angle": "low_angle",
                "shot_type": "medium_long",
                "dialogue": [
                    {"character_id": "cat", "text": "Mrow?", "type": "speech"},
                ],
            },
            {
                "id": "p3",
                "sequence": 3,
                "scene": "Close on Rusty's face",
                "action": "Rusty looks down surprised, eye glowing brighter",
                "characters_present": ["robot", "cat"],
                "camera_angle": "eye_level",
                "shot_type": "close_up",
                "mood": "hopeful",
                "dialogue": [
                    {"character_id": "robot", "text": "A... friend?", "type": "speech"},
                ],
            },
            {
                "id": "p4",
                "sequence": 4,
                "scene": "Wide shot, junkyard at dusk",
                "action": "Mochi curled up on Rusty's lap, both content",
                "characters_present": ["robot", "cat"],
                "shot_type": "long",
                "mood": "happy",
                "narration": "Sometimes the smallest things reboot your heart.",
            },
        ],
        "pages": [
            {
                "page_number": 1,
                "layout": "page_2x2",
                "panel_ids": ["p1", "p2", "p3", "p4"],
            },
        ],
    }

    # 2. Validate
    print("=" * 60)
    print("STEP 1: Validate")
    print("=" * 60)
    is_valid, errors = validate_story_plan(sample_plan)
    if is_valid:
        print("✅ Story plan is valid!")
    else:
        print("❌ Validation errors:")
        for e in errors:
            print(f"   • {e}")

    # 3. Enrich
    print("\n" + "=" * 60)
    print("STEP 2: Enrich")
    print("=" * 60)
    enriched = enrich_story_plan(sample_plan)
    print(f"Added defaults — preset: {enriched.get('preset')}, "
          f"direction: {enriched.get('reading_direction')}")
    for p in enriched["panels"]:
        print(f"  [{p['id']}] camera={p.get('camera_angle')}, "
              f"shot={p.get('shot_type')}, mood={p.get('mood')}")

    # 4. Summary
    print("\n" + "=" * 60)
    print("STEP 3: Summary")
    print("=" * 60)
    print(plan_summary(enriched))

    # 5. Save
    print("\n" + "=" * 60)
    print("STEP 4: Save")
    print("=" * 60)
    out_dir = Path("/home/mcmuff/clawd/output/comicmaster")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "test_story_plan.json"
    out_path.write_text(json.dumps(enriched, indent=2, ensure_ascii=False))
    print(f"Saved enriched plan → {out_path}")

    # Bonus: test auto_assign_layouts with pages stripped
    print("\n" + "=" * 60)
    print("BONUS: auto_assign_layouts (pages removed)")
    print("=" * 60)
    plan_no_pages = {k: v for k, v in sample_plan.items() if k != "pages"}
    auto_plan = auto_assign_layouts(plan_no_pages)
    for pg in auto_plan["pages"]:
        print(f"  Page {pg['page_number']}: {pg['layout']} → {pg['panel_ids']}")
