"""
Garment Generator - File-based CLO asset creation
Generates CLO-ready garment files without requiring live CLO connection.

This module provides a safe, file-based workflow for creating garments that can be
imported into CLO 3D, replacing the fragile socket-based listener approach.

Usage:
    from modules.garment_generator import generate_garment, list_generated_garments
    
    result = generate_garment(name="Summer Dress", fabric="Cotton", style="casual")
    garments = list_generated_garments()
"""

import os
import json
import shutil
import time
import traceback
import uuid
import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import OrderedDict
from PIL import Image, ImageDraw, ImageFont
import sys

# Add app to path for error handling
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.logging import json_log, log_error
from app.utils.errors import AppError
from app.utils.fs import atomic_json_save, atomic_png_save, ensure_dir

# Import LLM for prompt interpretation
try:
    from core.llm_connector import llm
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    print("Warning: LLM connector not available. AI prompt interpretation disabled.")

# Import safe PIL utilities
try:
    from modules.garments.pil_utils import (
        solid_rgba, ensure_rgb, apply_mask_rgba, 
        checker_debug, validate_not_black, blend_overlay, parse_hex
    )
    PIL_UTILS_AVAILABLE = True
except ImportError:
    PIL_UTILS_AVAILABLE = False
    print("Warning: PIL utils not available. Using legacy rendering.")

# TODO: Future integration with CLO CLI or SDK
# When CLO provides a command-line interface or Python SDK, integrate here
# Example: subprocess.run(["clo-cli", "generate", "--template", "dress", "--output", path])

# Base paths
BASE_DIR = Path(__file__).parent.parent
TEMPLATES_DIR = BASE_DIR / "templates" / "garments"
EXPORTS_DIR = BASE_DIR / "exports" / "garments"
THUMBNAILS_DIR = EXPORTS_DIR / "thumbnails"

# Fabric presets
FABRIC_PRESETS = {
    "cotton": {"weight": 200, "stretch": 0.1, "color": "#F5F5DC"},
    "linen": {"weight": 180, "stretch": 0.05, "color": "#FAF0E6"},
    "silk": {"weight": 120, "stretch": 0.15, "color": "#FFF8DC"},
    "denim": {"weight": 350, "stretch": 0.2, "color": "#4682B4"},
    "leather": {"weight": 800, "stretch": 0.05, "color": "#8B4513"},
    "wool": {"weight": 300, "stretch": 0.1, "color": "#D2B48C"},
    "polyester": {"weight": 150, "stretch": 0.3, "color": "#E0E0E0"},
}

# Heuristic parsing helpers for offline interpretation
_FABRIC_KEYWORDS = {
    "cotton": "cotton",
    "denim": "denim",
    "jean": "denim",
    "silk": "silk",
    "satin": "silk",
    "charmeuse": "silk",
    "linen": "linen",
    "leather": "leather",
    "suede": "leather",
    "wool": "wool",
    "cashmere": "wool",
    "polyester": "polyester",
    "synthetic": "polyester",
}

_STYLE_KEYWORDS = OrderedDict(
    (
        ("trench coat", "jacket"),
        ("ball gown", "dress"),
        ("evening gown", "dress"),
        ("cocktail dress", "dress"),
        ("sundress", "dress"),
        ("gown", "dress"),
        ("dress", "dress"),
        ("hoodie", "jacket"),
        ("jacket", "jacket"),
        ("coat", "jacket"),
        ("blazer", "jacket"),
        ("shirt", "shirt"),
        ("button-down", "shirt"),
        ("button up", "shirt"),
        ("t-shirt", "tshirt"),
        ("tee", "tshirt"),
        ("top", "tshirt"),
        ("polo", "tshirt"),
        ("pants", "pants"),
        ("trouser", "pants"),
        ("jeans", "pants"),
        ("slacks", "pants"),
        ("jogger", "pants"),
        ("skirt", "dress"),
    )
)

_COLOR_KEYWORDS = OrderedDict(
    (
        ("deep navy", ("Deep Navy", "#001F3F")),
        ("navy", ("Navy", "#001F3F")),
        ("midnight blue", ("Midnight Blue", "#191970")),
        ("royal blue", ("Royal Blue", "#4169E1")),
        ("sky blue", ("Sky Blue", "#87CEEB")),
        ("light blue", ("Light Blue", "#ADD8E6")),
        ("baby blue", ("Baby Blue", "#BFEFFF")),
        ("teal", ("Teal", "#008080")),
        ("turquoise", ("Turquoise", "#40E0D0")),
        ("emerald", ("Emerald", "#50C878")),
        ("forest green", ("Forest Green", "#228B22")),
        ("olive", ("Olive", "#808000")),
        ("sage", ("Sage", "#B2AC88")),
        ("chartreuse", ("Chartreuse", "#7FFF00")),
        ("marigold", ("Marigold", "#FFBD31")),
        ("gold", ("Gold", "#D4AF37")),
        ("champagne", ("Champagne", "#F7E7CE")),
        ("rose gold", ("Rose Gold", "#B76E79")),
        ("blush", ("Blush", "#F9C0C0")),
        ("dusty rose", ("Dusty Rose", "#C48189")),
        ("magenta", ("Magenta", "#FF00FF")),
        ("fuchsia", ("Fuchsia", "#FF00FF")),
        ("burgundy", ("Burgundy", "#800020")),
        ("crimson", ("Crimson", "#DC143C")),
        ("scarlet", ("Scarlet", "#FF2400")),
        ("ruby", ("Ruby", "#E0115F")),
        ("copper", ("Copper", "#B87333")),
        ("bronze", ("Bronze", "#CD7F32")),
        ("silver", ("Silver", "#C0C0C0")),
        ("platinum", ("Platinum", "#E5E4E2")),
        ("charcoal", ("Charcoal", "#36454F")),
        ("slate", ("Slate", "#708090")),
        ("black", ("Black", "#000000")),
        ("white", ("White", "#FFFFFF")),
        ("ivory", ("Ivory", "#FFFFF0")),
        ("cream", ("Cream", "#FFFDD0")),
        ("pearl", ("Pearl", "#F8F6F0")),
        ("lavender", ("Lavender", "#E6E6FA")),
        ("violet", ("Violet", "#8A2BE2")),
        ("lilac", ("Lilac", "#C8A2C8")),
        ("aubergine", ("Aubergine", "#580F41")),
        ("auburn", ("Auburn", "#A52A2A")),
        ("amber", ("Amber", "#FFBF00")),
        ("mustard", ("Mustard", "#FFDB58")),
        ("coral", ("Coral", "#FF7F50")),
        ("peach", ("Peach", "#FFE5B4")),
        ("terracotta", ("Terracotta", "#E2725B")),
        ("mocha", ("Mocha", "#967969")),
        ("espresso", ("Espresso", "#4B3621")),
        ("taupe", ("Taupe", "#483C32")),
        ("mauve", ("Mauve", "#E0B0FF")),
        ("periwinkle", ("Periwinkle", "#CCCCFF")),
        ("indigo", ("Indigo", "#4B0082")),
    )
)

_PATTERN_KEYWORDS: List[Tuple[str, str]] = [
    ("houndstooth", "houndstooth"),
    ("chevron", "chevron"),
    ("paisley", "paisley"),
    ("argyle", "argyle"),
    ("ikat", "ikat"),
    ("ombre", "ombre"),
    ("gradient", "ombre"),
    ("floral", "floral"),
    ("botanical", "floral"),
    ("leaf", "floral"),
    ("bloom", "floral"),
    ("stripe", "stripe"),
    ("striped", "stripe"),
    ("pinstripe", "stripe"),
    ("vertical stripe", "vertical_stripe"),
    ("horizontal stripe", "stripe"),
    ("diagonal stripe", "geometric"),
    ("plaid", "plaid"),
    ("tartan", "plaid"),
    ("check", "checkered"),
    ("gingham", "checkered"),
    ("geometric", "geometric"),
    ("triangle", "geometric"),
    ("diamond", "geometric"),
    ("polka dot", "polka_dot"),
    ("dot", "polka_dot"),
    ("animal print", "animal_print"),
    ("leopard", "animal_print"),
    ("zebra", "animal_print"),
    ("snake", "animal_print"),
    ("lace", "lace"),
    ("brocade", "brocade"),
    ("embroidery", "embroidered"),
    ("quilted", "quilted"),
    ("pleated", "pleated"),
]

_TEXTURE_KEYWORDS = {
    "ribbed": "ribbed",
    "cable knit": "knit",
    "knit": "knit",
    "mesh": "mesh",
    "sheer": "sheer",
    "matte": "matte",
    "satin": "smooth",
    "silky": "smooth",
    "velvet": "velvet",
    "crinkled": "textured",
    "pleated": "pleated",
    "quilted": "quilted",
    "textured": "textured",
}

_FIT_KEYWORDS = {
    "oversized": "oversized",
    "relaxed": "loose",
    "loose": "loose",
    "slim": "slim",
    "tailored": "fitted",
    "fitted": "fitted",
    "form-fitting": "fitted",
    "bodycon": "fitted",
    "boxy": "loose",
}

_LENGTH_KEYWORDS = {
    "cropped": "cropped",
    "midi": "midi",
    "maxi": "maxi",
    "floor length": "long",
    "floor-length": "long",
    "knee length": "regular",
    "knee-length": "regular",
    "ankle length": "long",
    "ankle-length": "long",
    "long": "long",
    "short": "short",
}

_NECKLINE_KEYWORDS = {
    "v-neck": "v-neck",
    "sweetheart": "sweetheart",
    "boat neck": "boat",
    "scoop": "scoop",
    "halter": "halter",
    "high neck": "high",
    "turtleneck": "turtle",
    "mock neck": "high",
    "crew": "crew",
}

_SLEEVE_KEYWORDS = {
    "sleeveless": "sleeveless",
    "cap sleeve": "capped",
    "cap-sleeve": "capped",
    "short sleeve": "short",
    "short-sleeve": "short",
    "long sleeve": "long",
    "long-sleeve": "long",
    "3/4": "3/4",
    "bell sleeve": "puff",
    "puff sleeve": "puff",
    "bishop sleeve": "puff",
}

_EMBELLISHMENT_KEYWORDS = {
    "embroidery": "embroidery",
    "beading": "beading",
    "sequins": "sequins",
    "sequin": "sequins",
    "stud": "studs",
    "studded": "studs",
    "button": "buttons",
    "buttons": "buttons",
    "zip": "zipper",
    "zipper": "zipper",
    "lace": "lace",
    "ruffle": "ruffles",
    "ruffles": "ruffles",
    "pleat": "pleats",
    "pleated": "pleats",
    "appliqué": "applique",
    "applique": "applique",
    "panel": "paneling",
}

_ACCENT_KEYWORDS = ("accent", "trim", "lining", "embroidery", "embroidered", "piping", "hem", "cuff", "belt")

_STYLE_DISPLAY_NAMES = {
    "tshirt": "T-Shirt",
    "shirt": "Shirt",
    "dress": "Dress",
    "pants": "Pants",
    "jacket": "Jacket",
}


def _normalize_prompt(prompt: str) -> str:
    return " ".join(prompt.strip().split())


def _detect_style(prompt_lower: str) -> str:
    for phrase, style in _STYLE_KEYWORDS.items():
        if phrase in prompt_lower:
            return style
    return "tshirt"


def _detect_fabric(prompt_lower: str) -> str:
    for keyword, fabric in _FABRIC_KEYWORDS.items():
        if keyword in prompt_lower:
            return fabric
    return "cotton"


def _extract_color_matches(prompt: str) -> List[Dict[str, object]]:
    prompt_lower = prompt.lower()
    matches: List[Dict[str, object]] = []
    used_spans: List[Tuple[int, int]] = []

    def _span_overlaps(span: Tuple[int, int]) -> bool:
        return any(not (span[1] <= existing[0] or span[0] >= existing[1]) for existing in used_spans)

    for phrase, (label, hex_code) in _COLOR_KEYWORDS.items():
        pattern = re.compile(r"\b" + re.escape(phrase) + r"\b")
        for match in pattern.finditer(prompt_lower):
            span = match.span()
            if _span_overlaps(span):
                continue
            matches.append({
                "label": label,
                "hex": hex_code,
                "start": span[0],
                "end": span[1],
                "phrase": phrase,
            })
            used_spans.append(span)

    # Detect explicit hex codes
    for match in re.finditer(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})", prompt):
        span = match.span()
        if _span_overlaps(span):
            continue
        code = match.group(0)
        matches.append({
            "label": code.upper(),
            "hex": code.upper(),
            "start": span[0],
            "end": span[1],
            "phrase": code,
        })
        used_spans.append(span)

    matches.sort(key=lambda m: m["start"])
    return matches


def _interpret_colors(prompt: str) -> Tuple[Optional[str], Optional[str], Optional[str], List[str]]:
    matches = _extract_color_matches(prompt)
    if not matches:
        return None, None, None, []

    prompt_lower = prompt.lower()
    accent_candidates: List[Dict[str, object]] = []
    main_candidates: List[Dict[str, object]] = []

    for match in matches:
        start = int(match["start"])  # type: ignore[arg-type]
        end = int(match["end"])  # type: ignore[arg-type]
        accent_hit = False
        for keyword in _ACCENT_KEYWORDS:
            idx = prompt_lower.find(keyword, end, min(len(prompt_lower), end + 40))
            if idx == -1:
                continue
            between = prompt_lower[end:idx]
            if "with" in between:
                continue
            if any(alias in between for alias in _COLOR_KEYWORDS.keys()):
                continue
            accent_hit = True
            break
        if accent_hit:
            accent_candidates.append(match)
        else:
            main_candidates.append(match)

    ordered = main_candidates + accent_candidates
    color_names = [match["label"] for match in ordered if isinstance(match.get("label"), str)]

    base_hex = main_candidates[0]["hex"] if main_candidates else (accent_candidates[0]["hex"] if accent_candidates else None)
    secondary_hex = None
    if len(main_candidates) > 1:
        secondary_hex = main_candidates[1]["hex"]
    elif main_candidates and accent_candidates:
        secondary_hex = accent_candidates[0]["hex"]

    accent_hex = accent_candidates[0]["hex"] if accent_candidates else None

    # Ensure values are strings
    def _hex_value(value: object) -> Optional[str]:
        return str(value) if value else None

    return (
        _hex_value(base_hex),
        _hex_value(secondary_hex),
        _hex_value(accent_hex),
        [str(name) for name in color_names],
    )


def _extract_pattern(prompt: str) -> Tuple[Optional[str], Optional[str]]:
    prompt_lower = prompt.lower()
    for phrase, pattern_name in _PATTERN_KEYWORDS:
        match = re.search(re.escape(phrase), prompt_lower)
        if match:
            start, end = match.span()
            snippet = prompt[max(0, start - 40):min(len(prompt), end + 60)].strip()
            detail = snippet or phrase
            return pattern_name, detail
    return None, None


def _detect_feature(prompt_lower: str, mapping: Dict[str, str]) -> Optional[str]:
    for keyword, value in mapping.items():
        if keyword in prompt_lower:
            return value
    return None


def _detect_embellishments(prompt_lower: str) -> Optional[str]:
    embellishments: List[str] = []
    for keyword, value in _EMBELLISHMENT_KEYWORDS.items():
        if keyword in prompt_lower and value not in embellishments:
            embellishments.append(value)
    if embellishments:
        return ", ".join(embellishments)
    return None


def _derive_design_notes(prompt: str) -> str:
    normalized = _normalize_prompt(prompt)
    return f"Derived from user prompt: {normalized}" if normalized else ""


def _generate_name(style: str, color_names: List[str], pattern: Optional[str]) -> str:
    display_style = _STYLE_DISPLAY_NAMES.get(style, style.title() if style else "Garment")
    parts: List[str] = []
    if color_names:
        parts.append(color_names[0])
    if pattern and pattern not in {"solid", "none", "null"}:
        parts.append(pattern.replace("_", " ").title())
    parts.append(display_style)
    name = " ".join(part for part in parts if part)
    return name or f"Custom {display_style}"


def _heuristic_interpretation(prompt: str) -> Dict[str, object]:
    normalized_prompt = _normalize_prompt(prompt)
    prompt_lower = normalized_prompt.lower()

    style = _detect_style(prompt_lower)
    fabric = _detect_fabric(prompt_lower)
    base_color, secondary_color, accent_color, color_names = _interpret_colors(normalized_prompt)
    pattern, pattern_details = _extract_pattern(prompt)
    texture = _detect_feature(prompt_lower, _TEXTURE_KEYWORDS)
    fit = _detect_feature(prompt_lower, _FIT_KEYWORDS)
    length = _detect_feature(prompt_lower, _LENGTH_KEYWORDS)
    neckline = _detect_feature(prompt_lower, _NECKLINE_KEYWORDS)
    sleeves = _detect_feature(prompt_lower, _SLEEVE_KEYWORDS)
    embellishments = _detect_embellishments(prompt_lower)
    design_notes = _derive_design_notes(prompt)

    if not base_color:
        base_color = FABRIC_PRESETS.get(fabric, {}).get("color")

    name = _generate_name(style, color_names, pattern)

    return {
        "success": True,
        "interpretation_method": "heuristic",
        "name": name,
        "fabric": fabric,
        "style": style,
        "base_color": base_color,
        "secondary_color": secondary_color,
        "accent_color": accent_color,
        "pattern": pattern,
        "pattern_details": pattern_details,
        "texture": texture,
        "embellishments": embellishments,
        "fit": fit,
        "length": length,
        "neckline": neckline,
        "sleeves": sleeves,
        "design_notes": design_notes,
        "color": base_color,
        "notes": design_notes,
        "raw_prompt": prompt,
    }


# Garment style templates
STYLE_TEMPLATES = {
    "tshirt": "tshirt_base.zprj",
    "shirt": "shirt_base.zprj",
    "dress": "dress_base.zprj",
    "pants": "pants_base.zprj",
    "jacket": "jacket_base.zprj",
}

# Garment type aliases
GARMENT_TYPES = {
    "casual": "tshirt",
    "formal": "shirt",
    "dress": "dress",
    "pants": "pants",
    "jacket": "jacket"
}


def ensure_directories():
    """Create required directories if they don't exist"""
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


def interpret_garment_prompt(prompt: str) -> Dict:
    """Interpret a natural language garment description into structured parameters."""

    prompt = (prompt or "").strip()

    if not prompt:
        return {
            "success": False,
            "error": "Prompt cannot be empty.",
            "interpretation_method": "heuristic",
        }

    heuristic_result = _heuristic_interpretation(prompt)

    if not LLM_AVAILABLE:
        return heuristic_result

    llm_error: Optional[str] = None

    try:
        system_prompt = """You are an expert fashion design assistant. Parse detailed garment descriptions into structured data
for CLO 3D garment generation.

Available fabric types: cotton, linen, silk, denim, leather, wool, polyester
Available styles: tshirt, shirt, dress, pants, jacket

Extract ALL of these fields from the user's description:
- name: A descriptive name capturing the essence (e.g., "Striped Summer T-Shirt")
- fabric: One of the available fabric types (default: cotton)
- style: One of the available styles
- base_color: Primary/base hex color code (e.g., "#000000" for black)
- secondary_color: Secondary color for patterns/accents (hex or null)
- accent_color: Accent/trim color (hex or null)
- pattern: Pattern type (stripe, polka_dot, floral, geometric, solid, plaid, checkered, animal_print, abstract, null)
- pattern_details: Detailed pattern description (e.g., "horizontal white stripes, 1cm width, 5cm spacing")
- texture: Surface texture (smooth, ribbed, textured, knit, woven, embossed, null)
- embellishments: Any special details (buttons, zippers, pockets, embroidery, sequins, studs, patches, null)
- fit: Garment fit (slim, regular, loose, oversized, fitted, null)
- length: Garment length (short, regular, long, cropped, midi, maxi, null)
- neckline: Neckline style for tops/dresses (crew, v-neck, scoop, boat, high, turtle, null)
- sleeves: Sleeve details (short, long, sleeveless, 3/4, capped, puff, null)
- design_notes: Comprehensive design specifications and construction details

Be VERY detailed in pattern_details and design_notes. Extract every design element mentioned.

Respond ONLY with valid JSON in this exact format:
{
  "name": "string",
  "fabric": "string",
  "style": "string",
  "base_color": "#HEXCODE",
  "secondary_color": "#HEXCODE or null",
  "accent_color": "#HEXCODE or null",
  "pattern": "pattern_type or null",
  "pattern_details": "detailed description or null",
  "texture": "texture_type or null",
  "embellishments": "comma-separated list or null",
  "fit": "fit_type or null",
  "length": "length_type or null",
  "neckline": "neckline_type or null",
  "sleeves": "sleeve_type or null",
  "design_notes": "comprehensive design specifications"
}
"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Parse this garment description: {prompt}"}
        ]

        response = llm.chat(messages).strip()

        if response.startswith("```"):
            lines = response.split("\n")
            json_lines: List[str] = []
            in_code = False
            for line in lines:
                if line.startswith("```"):
                    in_code = not in_code
                    continue
                if in_code or (not line.startswith("```") and ("{" in line or "}" in line or "'" in line)):
                    json_lines.append(line)
            response = "\n".join(json_lines)

        if not response.startswith("{"):
            start_brace = response.find("{")
            end_brace = response.rfind("}") + 1
            if start_brace >= 0 and end_brace > start_brace:
                response = response[start_brace:end_brace]

        try:
            parsed = json.loads(response)
        except json.JSONDecodeError:
            response_fixed = response.replace(",}", "}").replace(",]", "]")
            parsed = json.loads(response_fixed)

        def clean_field(value):
            if value is None:
                return None
            value_str = str(value).strip()
            if value_str.lower() == "null" or "or null" in value_str.lower():
                if "#" in value_str:
                    return value_str.split("or")[0].strip()
                return None
            return value if value else None

        fabric = (parsed.get("fabric") or "cotton").lower()
        style = (parsed.get("style") or "tshirt").lower()

        base_color = clean_field(parsed.get("base_color"))
        secondary_color = clean_field(parsed.get("secondary_color"))
        accent_color = clean_field(parsed.get("accent_color"))

        def validate_color(color):
            if color and isinstance(color, str) and color.startswith("#") and len(color) in (4, 7):
                return color
            return None

        base_color = validate_color(base_color)
        secondary_color = validate_color(secondary_color)
        accent_color = validate_color(accent_color)

        pattern = clean_field(parsed.get("pattern"))
        pattern_details = clean_field(parsed.get("pattern_details"))
        texture = clean_field(parsed.get("texture"))
        embellishments = clean_field(parsed.get("embellishments"))
        fit = clean_field(parsed.get("fit"))
        length = clean_field(parsed.get("length"))
        neckline = clean_field(parsed.get("neckline"))
        sleeves = clean_field(parsed.get("sleeves"))
        design_notes = clean_field(parsed.get("design_notes"))

        if fabric not in FABRIC_PRESETS:
            fabric = "cotton"

        if style not in STYLE_TEMPLATES:
            style = {
                "t-shirt": "tshirt",
                "top": "tshirt",
                "blouse": "shirt",
                "trousers": "pants",
                "jeans": "pants",
                "coat": "jacket",
            }.get(style, "tshirt")

        return {
            "success": True,
            "interpretation_method": "llm",
            "name": parsed.get("name", heuristic_result.get("name", "Custom Garment")),
            "fabric": fabric,
            "style": style,
            "base_color": base_color or heuristic_result.get("base_color"),
        "secondary_color": secondary_color,
        "accent_color": accent_color,
        "pattern": pattern,
        "pattern_details": pattern_details,
        "texture": texture,
        "embellishments": embellishments,
        "fit": fit,
        "length": length,
        "neckline": neckline,
        "sleeves": sleeves,
        "design_notes": design_notes,
            "color": base_color or heuristic_result.get("base_color"),
            "notes": design_notes or heuristic_result.get("design_notes"),
        }

    except Exception as exc:
        llm_error = str(exc)

    if llm_error:
        json_log("WARNING", "garment_prompt_fallback", error=llm_error)
        fallback = dict(heuristic_result)
        fallback["llm_error"] = llm_error
        return fallback

    return heuristic_result


def create_placeholder_thumbnail(
    name: str, 
    fabric: str, 
    output_path: Path,
    base_color: Optional[str] = None,
    secondary_color: Optional[str] = None,
    pattern: Optional[str] = None,
    pattern_details: Optional[str] = None,
    style: str = "tshirt"
) -> bool:
    """
    Generate an enhanced thumbnail for a garment with pattern visualization.
    
    Args:
        name: Garment name
        fabric: Fabric type
        output_path: Where to save the thumbnail
        base_color: Base color hex code
        secondary_color: Secondary color for patterns
        pattern: Pattern type (stripe, polka_dot, etc.)
        pattern_details: Detailed pattern description
    
    Returns:
        bool: Success status
    """
    try:
        import random
        
        # Get colors - NEVER default to near-black unless explicitly requested
        base = base_color or FABRIC_PRESETS.get(fabric.lower(), {}).get("color", "#CCCCCC")
        secondary = secondary_color or "#FFFFFF"
        
        # Use safe RGBA utilities if available
        if PIL_UTILS_AVAILABLE:
            # Step 1: Create base RGBA texture (NOT with ImageDraw on black background)
            base_rgba = solid_rgba((500, 600), base)
        else:
            # Legacy fallback
            def hex_to_rgb(hex_color):
                hex_color = hex_color.lstrip('#')
                if len(hex_color) == 3:
                    hex_color = ''.join([c*2 for c in hex_color])
                try:
                    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
                except:
                    return (200, 200, 200)
            base_rgb = hex_to_rgb(base)
            base_rgba = Image.new('RGBA', (500, 600), base_rgb + (255,))
        
        def hex_to_rgb(hex_color):
            """Helper for secondary color"""
            hex_color = hex_color.lstrip('#')
            if len(hex_color) == 3:
                hex_color = ''.join([c*2 for c in hex_color])
            try:
                return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
            except:
                return (200, 200, 200)
        
        def blend_color(color, amount=0.8):
            """Lighten or darken a color"""
            r, g, b = color[:3]  # Handle both RGB and RGBA
            return (int(r * amount), int(g * amount), int(b * amount))
        
        base_rgb = hex_to_rgb(base)
        secondary_rgb = hex_to_rgb(secondary) if secondary else (255, 255, 255)
        
        # Step 2: Create pattern overlay layer (if PIL_UTILS available, composite on RGBA base)
        # Otherwise, use legacy RGB background
        if PIL_UTILS_AVAILABLE:
            # Start with transparent overlay for patterns
            pattern_overlay = Image.new('RGBA', (500, 600), (0, 0, 0, 0))
            draw = ImageDraw.Draw(pattern_overlay)
        else:
            # Legacy: Create RGB background
            img = Image.new('RGB', (500, 600), color=(250, 250, 250))
            draw = ImageDraw.Draw(img)
        
        # Define garment silhouettes based on style
        style = style.lower()
        
        if style == "tshirt":
            # T-shirt silhouette
            body = [(150, 180), (350, 180), (350, 420), (150, 420)]  # Body
            neck = [(220, 180), (280, 180), (270, 200), (230, 200)]  # Neckline
            left_sleeve = [(150, 180), (100, 220), (110, 260), (150, 240)]
            right_sleeve = [(350, 180), (400, 220), (390, 260), (350, 240)]
            garment_parts = [body, left_sleeve, right_sleeve]
            
        elif style == "shirt":
            # Button-up shirt
            body = [(160, 180), (340, 180), (340, 450), (160, 450)]
            collar = [(220, 170), (280, 170), (290, 190), (250, 200), (210, 190)]
            left_sleeve = [(160, 180), (120, 240), (130, 320), (160, 300)]
            right_sleeve = [(340, 180), (380, 240), (370, 320), (340, 300)]
            garment_parts = [body, collar, left_sleeve, right_sleeve]
            
        elif style == "dress":
            # Dress silhouette
            bodice = [(180, 180), (320, 180), (310, 320), (190, 320)]
            skirt = [(170, 320), (330, 320), (350, 520), (150, 520)]
            straps = [(180, 180), (190, 160), (200, 180)]  # Left strap
            straps2 = [(320, 180), (310, 160), (300, 180)]  # Right strap
            garment_parts = [bodice, skirt, straps, straps2]
            
        elif style == "pants":
            # Pants silhouette
            waist = [(160, 180), (340, 180), (340, 220), (160, 220)]
            left_leg = [(160, 220), (240, 220), (240, 520), (160, 520)]
            right_leg = [(260, 220), (340, 220), (340, 520), (260, 520)]
            garment_parts = [waist, left_leg, right_leg]
            
        elif style == "jacket":
            # Jacket silhouette
            body = [(170, 200), (330, 200), (340, 480), (160, 480)]
            collar = [(220, 190), (280, 190), (290, 210), (250, 220), (210, 210)]
            left_sleeve = [(170, 200), (130, 250), (140, 420), (170, 400)]
            right_sleeve = [(330, 200), (370, 250), (360, 420), (330, 400)]
            left_lapel = [(170, 200), (220, 250), (210, 350), (160, 300)]
            right_lapel = [(330, 200), (280, 250), (290, 350), (340, 300)]
            garment_parts = [body, collar, left_sleeve, right_sleeve]
        else:
            # Default rectangle
            garment_parts = [[(150, 180), (350, 180), (350, 480), (150, 480)]]
        
        # Create a temporary image for the pattern
        pattern_img = Image.new('RGBA', (500, 600), (0, 0, 0, 0))
        pattern_draw = ImageDraw.Draw(pattern_img)
        
        # Detect pattern type (fuzzy matching)
        pattern_type = None
        if pattern:
            pattern_lower = str(pattern).lower()
            if 'stripe' in pattern_lower or 'striped' in pattern_lower:
                if 'vertical' in pattern_lower:
                    pattern_type = 'vertical_stripe'
                else:
                    pattern_type = 'stripe'
            elif 'polka' in pattern_lower or 'dot' in pattern_lower:
                pattern_type = 'polka_dot'
            elif 'check' in pattern_lower or 'plaid' in pattern_lower:
                pattern_type = 'checkered'
            elif 'floral' in pattern_lower or 'flower' in pattern_lower:
                pattern_type = 'floral'
            elif 'geometric' in pattern_lower or 'diagonal' in pattern_lower:
                pattern_type = 'geometric'
            else:
                pattern_type = 'stripe'  # Default
        
        # Fill garment with base color and patterns
        for part in garment_parts:
            # Draw base garment part
            pattern_draw.polygon(part, fill=base_rgb + (255,))
            
            # Add pattern overlay if specified
            if pattern_type and secondary:
                # Get bounding box of the part
                xs = [p[0] for p in part]
                ys = [p[1] for p in part]
                min_x, max_x = min(xs), max(xs)
                min_y, max_y = min(ys), max(ys)
                
                if pattern_type == 'stripe':
                    # Horizontal stripes
                    stripe_height = 20
                    for y in range(min_y, max_y, stripe_height * 2):
                        pattern_draw.rectangle(
                            [min_x, y, max_x, y + stripe_height], 
                            fill=secondary_rgb + (255,)
                        )
                
                elif pattern_type == 'vertical_stripe':
                    # Vertical stripes
                    stripe_width = 15
                    for x in range(min_x, max_x, stripe_width * 2):
                        pattern_draw.rectangle(
                            [x, min_y, x + stripe_width, max_y], 
                            fill=secondary_rgb + (255,)
                        )
                
                elif pattern_type == 'polka_dot':
                    # Polka dots with proper seeding
                    random.seed(hash(name) % 1000)
                    dot_count = int((max_x - min_x) * (max_y - min_y) / 800)
                    for _ in range(dot_count):
                        x = random.randint(min_x + 10, max_x - 10)
                        y = random.randint(min_y + 10, max_y - 10)
                        radius = random.randint(4, 8)
                        pattern_draw.ellipse(
                            [x-radius, y-radius, x+radius, y+radius], 
                            fill=secondary_rgb + (255,)
                        )
                
                elif pattern_type == 'checkered':
                    # Checkered pattern
                    square_size = 30
                    for y in range(min_y, max_y, square_size):
                        for x in range(min_x, max_x, square_size):
                            if ((x - min_x) // square_size + (y - min_y) // square_size) % 2:
                                pattern_draw.rectangle(
                                    [x, y, x + square_size, y + square_size], 
                                    fill=secondary_rgb + (255,)
                                )
                
                elif pattern_type == 'floral':
                    # Simple floral pattern (small circles in clusters)
                    random.seed(hash(name) % 1000)
                    flower_count = int((max_x - min_x) * (max_y - min_y) / 1500)
                    for _ in range(flower_count):
                        cx = random.randint(min_x + 20, max_x - 20)
                        cy = random.randint(min_y + 20, max_y - 20)
                        # Center
                        pattern_draw.ellipse([cx-3, cy-3, cx+3, cy+3], fill=secondary_rgb + (255,))
                        # Petals
                        for angle in [0, 60, 120, 180, 240, 300]:
                            import math
                            px = cx + int(8 * math.cos(math.radians(angle)))
                            py = cy + int(8 * math.sin(math.radians(angle)))
                            pattern_draw.ellipse([px-4, py-4, px+4, py+4], fill=secondary_rgb + (200,))
                
                elif pattern_type == 'geometric':
                    # Diagonal lines
                    for i in range(-200, 500, 25):
                        pattern_draw.line(
                            [(min_x + i, min_y), (min_x + i + (max_y - min_y), max_y)], 
                            fill=secondary_rgb + (255,), 
                            width=2
                        )
            
            # Add subtle shading for depth
            shadow_color = blend_color(base_rgb, 0.7)
            pattern_draw.polygon(part, outline=shadow_color + (255,), width=2)
        
        # Step 3: Composite layers with safe RGBA pipeline
        if PIL_UTILS_AVAILABLE:
            # Paste pattern onto base using safe RGBA composition
            img = Image.alpha_composite(base_rgba, pattern_img)
            # Convert to RGB for final drawing (info panel)
            img = ensure_rgb(img)
            draw = ImageDraw.Draw(img)
        else:
            # Legacy: paste directly
            img.paste(pattern_img, (0, 0), pattern_img)
            draw = ImageDraw.Draw(img)
        
        # Try to use nice fonts
        try:
            font_large = ImageFont.truetype("arial.ttf", 24)
            font_medium = ImageFont.truetype("arial.ttf", 16)
            font_small = ImageFont.truetype("arial.ttf", 12)
        except:
            font_large = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            font_small = ImageFont.load_default()
        
        # Draw info panel with rounded corners (using temporary RGBA for proper alpha)
        info_bg = Image.new('RGBA', (500, 140), (0, 0, 0, 220))
        temp_rgba = img.convert('RGBA')
        temp_rgba.paste(info_bg, (0, 0), info_bg)
        img = temp_rgba.convert('RGB')
        draw = ImageDraw.Draw(img)
        
        # Draw garment info
        draw.text((20, 15), name[:35], fill="#FFFFFF", font=font_large)
        draw.text((20, 50), f"Fabric: {fabric.title()}", fill="#DDDDDD", font=font_medium)
        if pattern:
            clean_pattern = pattern.replace('_', ' ').title()
            draw.text((20, 75), f"Pattern: {clean_pattern}", fill="#DDDDDD", font=font_medium)
        draw.text((20, 100), f"Style: {style.title()}", fill="#AAAAAA", font=font_small)
        draw.text((20, 115), "CLO 3D Ready ✓", fill="#88FF88", font=font_small)
        
        # Add color swatches
        swatch_y = 20
        swatch_x = 400
        # Base color
        draw.rectangle([swatch_x, swatch_y, swatch_x + 30, swatch_y + 30], fill=base_rgb, outline=(255, 255, 255), width=2)
        # Secondary color if present
        if secondary_color:
            draw.rectangle([swatch_x + 35, swatch_y, swatch_x + 65, swatch_y + 30], fill=secondary_rgb, outline=(255, 255, 255), width=2)
        
        # Step 4: Validate not accidentally black (unless base is black)
        if PIL_UTILS_AVAILABLE:
            try:
                validate_not_black(img, base)
            except RuntimeError as e:
                print(f"Warning: {e}")
        
        # Save at good quality
        img = img.resize((400, 480), Image.Resampling.LANCZOS)
        img.save(output_path, quality=95)
        return True
        
    except Exception as e:
        print(f"Warning: Could not create thumbnail: {e}")
        import traceback
        traceback.print_exc()
        return False


def generate_garment(
    name: str,
    fabric: str = "cotton",
    style: str = "casual",
    color: Optional[str] = None,
    notes: Optional[str] = None,
    # Enhanced design parameters
    base_color: Optional[str] = None,
    secondary_color: Optional[str] = None,
    accent_color: Optional[str] = None,
    pattern: Optional[str] = None,
    pattern_details: Optional[str] = None,
    texture: Optional[str] = None,
    embellishments: Optional[str] = None,
    fit: Optional[str] = None,
    length: Optional[str] = None,
    neckline: Optional[str] = None,
    sleeves: Optional[str] = None,
    design_notes: Optional[str] = None,
    job_id: Optional[str] = None,
    seed: Optional[int] = None
) -> Dict:
    """
    Generate a CLO-ready garment file from a template with comprehensive error handling.
    
    This function:
    1. Validates template existence
    2. Copies base template from templates/garments/
    3. Injects metadata (name, fabric, color, etc.)
    4. Saves to exports/garments/ atomically
    5. Generates a thumbnail preview
    6. Returns metadata for UI display
    
    Args:
        name: Garment name (e.g., "Summer Dress")
        fabric: Fabric type (cotton, linen, silk, denim, leather, wool, polyester)
        style: Style template (casual, formal, dress, pants, jacket)
        color: Optional hex color override
        notes: Optional user notes
        job_id: Optional job identifier for logging
        seed: Optional random seed for logging
    
    Returns:
        dict: {
            "success": bool,
            "garment_id": str,
            "name": str,
            "fabric": str,
            "style": str,
            "export_path": str,
            "texture_path": str,
            "front_preview_path": str,
            "back_preview_path": str,
            "thumbnail_path": str,  # Backwards compatibility alias
            "job_id": str,
            "seed": int,
            "timestamp": str,
            "metadata": dict
        }
    
    Raises:
        AppError: With specific error code if generation fails
    """
    # Generate job_id if not provided
    if job_id is None:
        job_id = str(uuid.uuid4())[:8]
    
    # Create spec signature for tracking
    spec_dict = {
        "name": name, "fabric": fabric, "style": style,
        "color": color, "base_color": base_color
    }
    spec_signature = hashlib.md5(json.dumps(spec_dict, sort_keys=True).encode()).hexdigest()[:12]
    
    # Log start
    json_log("INFO", "generation_start", job_id=job_id, seed=seed, spec_signature=spec_signature,
             name=name, fabric=fabric, style=style, color=color or base_color)
    
    try:
        ensure_dir(TEMPLATES_DIR)
        ensure_dir(EXPORTS_DIR)
        ensure_dir(THUMBNAILS_DIR)
        
        # Normalize inputs
        fabric = fabric.lower()
        style = style.lower()
        
        # Validate fabric
        if fabric not in FABRIC_PRESETS:
            raise AppError("INVALID_SPEC", 
                          f"Unknown fabric '{fabric}'. Available: {', '.join(FABRIC_PRESETS.keys())}")
        
        # Validate style
        if style not in STYLE_TEMPLATES:
            raise AppError("INVALID_SPEC",
                          f"Unknown style '{style}'. Available: {', '.join(STYLE_TEMPLATES.keys())}")
        
        # Generate unique ID
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        garment_id = f"{name.replace(' ', '_')}_{timestamp}"
        safe_name = "".join(c for c in garment_id if c.isalnum() or c in "._-")
        
        # Template path
        template_name = STYLE_TEMPLATES[style]
        template_path = TEMPLATES_DIR / template_name
        
        # Validate template exists (strict check)
        if not template_path.exists():
            json_log("ERROR", "template_missing", job_id=job_id, 
                    template=template_name, path=str(template_path))
            raise AppError("TEMPLATE_MISSING",
                          f"Template '{template_name}' not found at {template_path}. "
                          f"Check templates/garments/ directory.")
        
        # Backup: If template doesn't exist, create a placeholder (legacy fallback)
        if False:  # Disabled - we want strict validation now
            # Create a minimal .zprj placeholder (JSON format)
            placeholder_data = {
                "version": "7.0",
                "project_name": name,
                "garments": [{
                    "name": name,
                    "fabric": fabric,
                    "style": style,
                    "created": timestamp,
                    "note": "Generated by RAGGITY ZYZTEM - Import into CLO to edit"
                }],
                "metadata": {
                    "generator": "RAGGITY ZYZTEM 2.0",
                    "template": template_name,
                    "fabric_preset": FABRIC_PRESETS[fabric]
                }
            }
            
            # Save placeholder template
            template_path.parent.mkdir(parents=True, exist_ok=True)
            with open(template_path, 'w', encoding='utf-8') as f:
                json.dump(placeholder_data, f, indent=2)
        
        # Deterministic export paths using job_id and seed
        # Format: exports/garments/<job_id>/<seed>/
        job_dir = EXPORTS_DIR / job_id
        seed_dir = job_dir / str(seed)
        seed_dir.mkdir(parents=True, exist_ok=True)

        # Fixed filenames within the seed directory for deterministic paths
        export_filename = "garment.zprj"
        export_path = seed_dir / export_filename

        # Texture and preview paths
        texture_path = seed_dir / "fabric_texture.png"
        front_preview_path = seed_dir / "front_preview.png"
        back_preview_path = seed_dir / "back_preview.png"

        # Metadata path
        metadata_path = seed_dir / "metadata.json"
        
        # Copy template to export location
        shutil.copy2(template_path, export_path)
        
        # Update the exported file with custom metadata
        try:
            with open(export_path, 'r', encoding='utf-8') as f:
                garment_data = json.load(f)
            
            # Use base_color if provided, otherwise fall back to color
            primary_color = base_color or color or FABRIC_PRESETS[fabric]["color"]
            
            # Inject custom metadata
            garment_data["project_name"] = name
            if "garments" in garment_data and len(garment_data["garments"]) > 0:
                garment_obj = garment_data["garments"][0]
                garment_obj["name"] = name
                garment_obj["fabric"] = fabric
                garment_obj["style"] = style
                garment_obj["color"] = primary_color
                garment_obj["base_color"] = base_color or primary_color
                
                # Add enhanced design fields
                if secondary_color:
                    garment_obj["secondary_color"] = secondary_color
                if accent_color:
                    garment_obj["accent_color"] = accent_color
                if pattern:
                    garment_obj["pattern"] = {
                        "type": pattern,
                        "details": pattern_details or f"{pattern} pattern",
                        "colors": [c for c in [base_color, secondary_color, accent_color] if c]
                    }
                if texture:
                    garment_obj["texture"] = texture
                if embellishments:
                    garment_obj["embellishments"] = embellishments.split(",") if isinstance(embellishments, str) else embellishments
                if fit:
                    garment_obj["fit"] = fit
                if length:
                    garment_obj["length"] = length
                if neckline:
                    garment_obj["neckline"] = neckline
                if sleeves:
                    garment_obj["sleeves"] = sleeves
                
                # Add comprehensive notes
                garment_obj["notes"] = notes or design_notes or ""
                garment_obj["design_specifications"] = {
        "pattern_details": pattern_details,
        "texture": texture,
        "embellishments": embellishments,
        "fit": fit,
        "length": length,
        "neckline": neckline,
        "sleeves": sleeves,
                    "full_description": design_notes or notes
                }
            
            garment_data["metadata"] = {
                "generator": "RAGGITY ZYZTEM 2.0",
                "generated_at": timestamp,
                "fabric_preset": FABRIC_PRESETS[fabric],
                "colors": {
                    "base": base_color or color,
                    "secondary": secondary_color,
                    "accent": accent_color
                },
                "pattern": {
                    "type": pattern,
                    "details": pattern_details
                },
                "design_details": {
        "texture": texture,
        "embellishments": embellishments,
        "fit": fit,
        "length": length,
        "neckline": neckline,
                    "sleeves": sleeves
                },
                "user_notes": design_notes or notes
            }
            
            # Save updated file
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(garment_data, f, indent=2)
                
        except Exception as e:
            print(f"Warning: Could not update garment metadata: {e}")
        
        # Generate thumbnail with pattern visualization and garment silhouette
        thumbnail_created = create_placeholder_thumbnail(
            name,
            fabric,
            str(front_preview_path),
            base_color=base_color or color,
            secondary_color=secondary_color,
            pattern=pattern,
            pattern_details=pattern_details,
            style=style
        )
        
        # Save metadata separately for quick listing (atomic)
        metadata = {
            "garment_id": garment_id,
            "name": name,
            "fabric": fabric,
            "style": style,
            "color": color or FABRIC_PRESETS[fabric]["color"],
            "notes": notes,
            "timestamp": timestamp,
            "export_path": str(export_path),
            "thumbnail_path": str(front_preview_path) if thumbnail_created else None,
            "file_size": export_path.stat().st_size if export_path.exists() else 0
        }
        
        # Use atomic save to prevent corruption
        atomic_json_save(metadata, metadata_path)
        
        return {
            "success": True,
            "garment_id": garment_id,
            "name": name,
            "fabric": fabric,
            "style": style,
            "export_path": str(export_path),
            "texture_path": str(texture_path),
            "front_preview_path": str(front_preview_path),
            "back_preview_path": str(back_preview_path),
            "thumbnail_path": str(front_preview_path),  # Backwards compatibility
            "job_id": job_id,
            "seed": seed,
            "timestamp": timestamp,
            "metadata": metadata
        }
        
        # Log success
        json_log("INFO", "generation_complete", job_id=job_id, seed=seed,
                spec_signature=spec_signature, garment_id=garment_id,
                export_path=str(export_path), thumbnail_created=thumbnail_created)
        
        return result
        
    except AppError:
        # Re-raise AppError as-is
        raise
        
    except Exception as e:
        # Log and convert to AppError
        log_error("generation_failed", e, job_id=job_id, seed=seed,
                 spec_signature=spec_signature, name=name, fabric=fabric, style=style)
        raise AppError.from_exception(e, job_id=job_id, name=name, fabric=fabric, style=style)


def list_generated_garments() -> List[Dict]:
    """
    List all generated garments with their metadata.
    
    Returns:
        list: List of garment metadata dicts, sorted by timestamp (newest first)
    """
    try:
        ensure_directories()
        
        garments: List[Dict] = []

        def _resolve_path(base: Path, value: Optional[str], fallback: Optional[str] = None) -> Optional[Path]:
            if value:
                candidate = Path(value)
            elif fallback:
                candidate = Path(fallback)
            else:
                return None

            path = Path(candidate)
            if not path.is_absolute():
                path = (base / path).resolve()
            return path

        # Find all metadata files recursively (supports new seed directories)
        for metadata_file in sorted(EXPORTS_DIR.rglob("metadata.json")):
            try:
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)

                export_path = _resolve_path(metadata_file.parent, metadata.get("export_path"), "garment.zprj")
                if not export_path or not export_path.exists():
                    continue

                thumbnail_path = _resolve_path(metadata_file.parent, metadata.get("thumbnail_path"))
                metadata["export_path"] = str(export_path)
                if thumbnail_path and thumbnail_path.exists():
                    metadata["thumbnail_path"] = str(thumbnail_path)

                metadata.setdefault("metadata_path", str(metadata_file))
                garments.append(metadata)

            except Exception as e:
                print(f"Warning: Could not read metadata from {metadata_file}: {e}")
                continue
        
        # Sort by timestamp (newest first)
        garments.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return garments
        
    except Exception as e:
        print(f"Error listing garments: {e}")
        return []


def delete_garment(garment_id: str) -> Dict:
    """
    Delete a generated garment and its associated files.
    
    Args:
        garment_id: The garment ID to delete
    
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        ensure_directories()
        
        # Find files matching this garment_id
        deleted_files = []
        
        for pattern in [f"*{garment_id}*.zprj", f"*{garment_id}*.json", f"*{garment_id}*.png"]:
            for file in EXPORTS_DIR.rglob(pattern):
                try:
                    file.unlink()
                    deleted_files.append(str(file))
                except Exception as e:
                    print(f"Warning: Could not delete {file}: {e}")
        
        if deleted_files:
            return {
                "success": True,
                "message": f"Deleted {len(deleted_files)} file(s)",
                "deleted_files": deleted_files
            }
        else:
            return {
                "success": False,
                "error": f"No files found for garment_id: {garment_id}"
            }
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_fabric_presets() -> Dict:
    """Return available fabric presets"""
    return FABRIC_PRESETS.copy()


def get_style_templates() -> Dict:
    """Return available style templates"""
    return STYLE_TEMPLATES.copy()


# Initialize directories on import
ensure_directories()

