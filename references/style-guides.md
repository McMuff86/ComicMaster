# ComicMaster Style Guides

## Western Comic

**Prompt-Tags:**
```
comic book art style, bold outlines, vibrant colors, dynamic composition,
western comic, cel shading, ink lines, halftone dots
```

**Negative:** `anime, manga, chibi, kawaii`

**Characteristics:**
- Bold black outlines, strong contrast
- Vibrant, saturated colors
- Dynamic action poses, foreshortening
- Muscular/heroic proportions
- Dramatic lighting with hard shadows

**Best Models:** DreamShaperXL, JuggernautXL
**Best LoRAs:** Eldritch Comics, Comic Book Style SDXL

---

## Manga (B&W)

**Prompt-Tags:**
```
manga art style, black and white, screentone shading, clean lines,
manga panel, high contrast, monochrome, japanese comic style
```

**Negative:** `color, colorful, western comic, realistic photo`

**Characteristics:**
- Clean precise lines, minimal hatching
- Screentone patterns for shading
- Expressive eyes, simplified features
- Speed lines for motion
- Black and white (no color)

**Best Models:** Pony Diffusion V6 XL + manga LoRA, AnimagineXL
**Best LoRAs:** Manga Shade, Manga Master, AKIRA Manga FLUX

---

## Manga (Color)

**Prompt-Tags:**
```
color manga art style, anime illustration, clean lines, cel shading,
vibrant colors, japanese anime style, light novel illustration
```

**Characteristics:**
- Clean lines like B&W manga but with flat color fills
- Soft gradients, pastel or vibrant palette
- Large expressive eyes
- Simplified backgrounds with detail bursts

**Best Models:** Pony Diffusion V6 XL, Illustrious XL, AnimagineXL
**Best LoRAs:** DreamART Style

---

## Cartoon

**Prompt-Tags:**
```
cartoon art style, bright colors, exaggerated proportions, fun,
animated style, bold outlines, simple shapes, playful
```

**Negative:** `realistic, photorealistic, dark, gritty`

**Characteristics:**
- Exaggerated proportions (big heads, small bodies)
- Bright, cheerful colors
- Thick outlines, simple shapes
- Bouncy, rubbery poses
- Minimal shading

**Best Models:** DreamShaperXL, RealCartoon3D
**Best LoRAs:** Cartoon Arcadia

---

## Noir

**Prompt-Tags:**
```
noir comic art style, high contrast, dramatic shadows, black and white,
film noir, dark atmosphere, chiaroscuro, detective noir
```

**Characteristics:**
- Extreme contrast (deep blacks, bright whites)
- Heavy shadow use, venetian blind patterns
- Moody, atmospheric
- Limited or no color (or desaturated)
- Rain, smoke, fog

**Best Models:** DreamShaperXL + high CFG
**Best LoRAs:** Eldritch Comics (noir variant)

---

## Realistic / Semi-Realistic

**Prompt-Tags:**
```
semi-realistic illustration, detailed shading, cinematic lighting,
graphic novel art style, painted illustration, realistic proportions
```

**Characteristics:**
- Realistic proportions and anatomy
- Painterly shading and rendering
- Cinematic composition
- Detailed backgrounds
- Muted, natural color palette

**Best Models:** JuggernautXL, CyberRealisticXL
**Best LoRAs:** Comic Book Page Style (realistic mode)

---

## Prompt Building Tips

### Shot Type Tags
| Type | Prompt Addition |
|------|----------------|
| Extreme wide | `extreme wide shot, tiny figures, full environment` |
| Wide | `wide shot, full body, environment visible` |
| Medium | `medium shot, waist up` |
| Medium close | `chest up, upper body` |
| Close-up | `close-up, face and shoulders` |
| Extreme close | `extreme close-up, detail focus` |

### Mood Enhancers
| Mood | Tags |
|------|------|
| Dramatic | `dramatic lighting, intense, cinematic` |
| Comedic | `lighthearted, bright, exaggerated expressions` |
| Horror | `dark, ominous, unsettling, shadows` |
| Romantic | `soft lighting, warm colors, gentle` |
| Action | `dynamic, motion blur, impact, energy lines` |
