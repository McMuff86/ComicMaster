# ComicMaster 🎨

AI-powered comic generation pipeline. Create complete comics from a short text prompt — story planning, panel generation (ComfyUI), speech bubbles, page layout, and export.

## Features

- **Full Pipeline:** Story plan → Panel generation → Speech bubbles → Page layout → Export (PNG/PDF/CBZ)
- **Character Consistency:** IPAdapter integration with multi-angle reference sheets
- **11 Bubble Types:** Speech, thought, shout, whisper, narration, caption, explosion, electric, connected, scream, SFX
- **Dynamic Layouts:** 7 templates + auto-layout based on narrative weight
- **Batch Optimization:** Minimal model switches for large comics
- **Color Grading:** 6 style presets (noir, vintage, vibrant, pastel, cyberpunk, manga_bw)
- **Quality Tracking:** PIL-based image quality metrics with composition analysis
- **Panel Upscaling:** 4x-UltraSharp (ComfyUI) or Lanczos (PIL) fallback
- **Multiple Models:** DreamShaperXL, JuggernautXL, Illustrious XL, NoobAI-XL, Flux

## Requirements

- Python 3.10+
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) running with `--listen 0.0.0.0`
- SDXL checkpoint (DreamShaperXL recommended)
- IPAdapter models (optional, for character consistency)
- PIL/Pillow, numpy, requests

## Quick Start

```bash
# Generate a comic from a story plan
python3 scripts/comic_pipeline.py story_plan.json

# With options
python3 scripts/comic_pipeline.py story_plan.json \
    --preset dreamshaperXL --width 768 --height 768 --formats png,pdf,cbz

# Re-do only bubbles + layout (skip image generation)
python3 scripts/comic_pipeline.py story_plan.json --skip-generate

# Upscale panels
python3 scripts/upscale.py output/panels/ --scale 2.0

# Color grading
python3 scripts/color_grading.py output/panels/ --grade cyberpunk

# Quality analysis
python3 scripts/quality_tracker.py output/panels/ --composition --sequence --report
```

## Pipeline

```
Story Plan JSON
  → Stage 0.5: Character Reference Generation (IPAdapter)
  → Stage 1: Panel Generation (ComfyUI, batch-optimized)
  → Stage 2: Speech Bubbles (PIL)
  → Stage 3: Page Layout (PIL, dynamic or template)
  → Stage 4: Export (PNG, PDF, CBZ with ComicInfo.xml)
```

## Story Plan

Create a JSON file with title, style, characters, and panels. See [SKILL.md](SKILL.md) for the full schema.

## Designed for OpenClaw

ComicMaster is an [OpenClaw](https://github.com/openclaw/openclaw) AgentSkill — an AI agent generates the story plan from your prompt, then orchestrates the entire pipeline automatically.

## License

MIT
