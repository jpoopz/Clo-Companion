"""
Render Engine - Lightweight preview generator for garments
Generates placeholder preview images without requiring CLO 3D.

This module creates visual previews of garments for the UI, allowing users
to see their designs before exporting to CLO.
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import random
import traceback
import uuid
from typing import Dict, Optional
import sys

# Add app to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.logging import json_log, log_error
from app.utils.errors import AppError
from app.utils.fs import atomic_png_save, ensure_dir
from app.garments.pil_utils import parse_hex, validate_brightness, checker_debug

# Preview settings
PREVIEW_DIR = Path("exports/previews")
PREVIEW_SIZE = (512, 512)
PREVIEW_BG_COLORS = {
    "cotton": "#F5F5DC",
    "linen": "#FAF0E6", 
    "silk": "#FFF8DC",
    "denim": "#4682B4",
    "leather": "#8B4513",
    "wool": "#D2B48C",
    "polyester": "#E0E0E0",
    "default": "#CCCCCC"
}

# Garment silhouettes (simple shapes for previews)
GARMENT_SHAPES = {
    "tshirt": [
        # Body
        [(150, 200), (350, 200), (350, 450), (150, 450)],
        # Sleeves
        [(100, 200), (150, 200), (150, 280), (100, 280)],
        [(350, 200), (400, 200), (400, 280), (350, 280)],
        # Neckline
        [(220, 180), (280, 180), (280, 210), (220, 210)]
    ],
    "pants": [
        # Left leg
        [(180, 200), (240, 200), (240, 480), (180, 480)],
        # Right leg
        [(260, 200), (320, 200), (320, 480), (260, 480)],
        # Waistband
        [(180, 180), (320, 180), (320, 200), (180, 200)]
    ],
    "jacket": [
        # Body
        [(140, 200), (360, 200), (360, 420), (140, 420)],
        # Sleeves
        [(80, 200), (140, 200), (140, 300), (80, 300)],
        [(360, 200), (420, 200), (420, 300), (360, 300)],
        # Collar
        [(200, 180), (300, 180), (300, 210), (200, 210)],
        # Buttons
        [(245, 240), (255, 240), (255, 250), (245, 250)],
        [(245, 280), (255, 280), (255, 290), (245, 290)],
        [(245, 320), (255, 320), (255, 330), (245, 330)]
    ],
    "dress": [
        # Bodice
        [(180, 200), (320, 200), (320, 320), (180, 320)],
        # Skirt
        [(140, 320), (360, 320), (360, 480), (140, 480)],
        # Straps
        [(200, 180), (210, 180), (210, 200), (200, 200)],
        [(290, 180), (300, 180), (300, 200), (290, 200)]
    ],
    "shirt": [
        # Body
        [(150, 220), (350, 220), (350, 450), (150, 450)],
        # Sleeves
        [(100, 220), (150, 220), (150, 320), (100, 320)],
        [(350, 220), (400, 220), (400, 320), (350, 320)],
        # Collar
        [(200, 200), (300, 200), (300, 230), (200, 230)],
        # Button placket
        [(245, 240), (255, 240), (255, 440), (245, 440)]
    ]
}


def ensure_preview_dir():
    """Create preview directory if it doesn't exist"""
    ensure_dir(PREVIEW_DIR)


def hex_to_rgb(hex_color: str) -> tuple:
    """
    Convert hex color to RGB tuple.
    
    Args:
        hex_color: Hex color string
    
    Returns:
        (R, G, B) tuple
    
    Raises:
        AppError: If color format is invalid
    """
    try:
        # Use the safe parser from pil_utils
        r, g, b, a = parse_hex(hex_color)
        return (r, g, b)
    except ValueError as e:
        raise AppError("BAD_COLOR", f"Invalid hex color '{hex_color}': {e}")


def darken_color(rgb: tuple, factor: float = 0.7) -> tuple:
    """Darken an RGB color by a factor"""
    return tuple(int(c * factor) for c in rgb)


def render_preview(garment_meta: Dict, output_path: Optional[str] = None, job_id: Optional[str] = None, seed: Optional[int] = None) -> str:
    """
    Generate a preview image for a garment with comprehensive error handling.
    
    Args:
        garment_meta: Dictionary with garment metadata
            - name: Garment name
            - type: Garment type (tshirt, pants, jacket, dress, shirt)
            - fabric: Fabric type
            - color: Optional hex color
        output_path: Optional custom output path
        job_id: Optional job identifier for logging
        seed: Optional random seed for logging
    
    Returns:
        str: Path to generated preview image
    
    Raises:
        AppError: With specific error code if generation fails
    """
    # Generate job_id if not provided
    if job_id is None:
        job_id = str(uuid.uuid4())[:8]
    
    # Extract metadata for logging
    name = garment_meta.get("name", "Untitled")
    garment_type = garment_meta.get("type", "tshirt").lower()
    fabric = garment_meta.get("fabric", "cotton").lower()
    custom_color = garment_meta.get("color")
    
    # Log start
    json_log("INFO", "preview_start", job_id=job_id, seed=seed,
             garment_name=name, garment_type=garment_type, fabric=fabric, color=custom_color)
    
    try:
        ensure_preview_dir()

        # Determine background color - NEVER default to black/near-black
        if custom_color:
            bg_color = custom_color
        else:
            bg_color = PREVIEW_BG_COLORS.get(fabric, PREVIEW_BG_COLORS["default"])

        # Validate and parse color using safe RGBA utilities
        base_rgb = None
        try:
            from app.garments.pil_utils import parse_hex
            base_rgba = parse_hex(bg_color)
            # Extract RGB for outline color calculation
            base_rgb = base_rgba[:3]
        except ImportError:
            # Fallback to existing hex_to_rgb
            try:
                base_rgb = hex_to_rgb(bg_color)
                base_rgba = base_rgb + (255,)  # Add alpha
            except AppError:
                raise  # Re-raise AppError as-is
            except Exception as e:
                raise AppError("BAD_COLOR", f"Failed to parse color '{bg_color}': {e}")
        except Exception as e:
            raise AppError("BAD_COLOR", f"Failed to parse color '{bg_color}': {e}")

        # Ensure base_rgb is always defined
        if base_rgb is None:
            base_rgb = (128, 128, 128)  # Default gray

        # Create RGBA image for proper compositing (NOT RGB with black background)
        img = Image.new("RGBA", PREVIEW_SIZE, (240, 240, 240, 255))  # Light gray background
        draw = ImageDraw.Draw(img)
        
        # Draw background panel
        draw.rectangle([20, 20, PREVIEW_SIZE[0]-20, PREVIEW_SIZE[1]-20], 
                       fill="#FFFFFF", outline="#CCCCCC", width=2)
        
        # Load font
        try:
            title_font = ImageFont.truetype("arial.ttf", 24)
            label_font = ImageFont.truetype("arial.ttf", 16)
            small_font = ImageFont.truetype("arial.ttf", 12)
        except:
            title_font = ImageFont.load_default()
            label_font = ImageFont.load_default()
            small_font = ImageFont.load_default()
        
        # Draw title
        draw.text((40, 40), name, fill="#333333", font=title_font)
        
        # Draw fabric info
        fabric_text = f"Fabric: {fabric.title()}"
        draw.text((40, 75), fabric_text, fill="#666666", font=label_font)
        
        # Draw garment type
        type_text = f"Type: {garment_type.title()}"
        draw.text((40, 100), type_text, fill="#666666", font=label_font)
        
        # Draw garment silhouette
        shapes = GARMENT_SHAPES.get(garment_type, GARMENT_SHAPES["tshirt"])
        outline_rgb = darken_color(base_rgb, 0.5)
        
        for shape in shapes:
            draw.polygon(shape, fill=bg_color, outline=outline_rgb)
        
        # Add subtle shadow effect
        shadow_offset = 3
        for shape in shapes:
            shadow_shape = [(x + shadow_offset, y + shadow_offset) for x, y in shape]
            draw.polygon(shadow_shape, fill="#00000020")
        
        # Draw watermark
        watermark = "RAGGITY ZYZTEM"
        draw.text((PREVIEW_SIZE[0] - 150, PREVIEW_SIZE[1] - 30), 
                  watermark, fill="#CCCCCC", font=small_font)
        
        # Convert RGBA to RGB for final output (apply alpha compositing)
        img_rgb = img.convert("RGB")

        # Validate brightness on RGB version (catch "mystery black" issues)
        expected_dark = custom_color and custom_color.lower() in ["#000000", "#000", "black"]
        is_valid, luma = validate_brightness(img_rgb, expected_dark=expected_dark, threshold=5.0)

        if not is_valid:
            json_log("WARN", "preview_too_dark", job_id=job_id, seed=seed,
                    luminance=luma, expected_dark=expected_dark, color=bg_color)
            raise AppError("PREVIEW_TOO_DARK",
                          f"Preview luminance {luma:.1f} is below threshold 5.0. "
                          f"Check RGBA compositing - image may be rendering as black.")

        # Determine output path
        if output_path is None:
            safe_name = "".join(c for c in name if c.isalnum() or c in "._- ")
            output_path = str(PREVIEW_DIR / f"{safe_name}.png")

        # Save RGB image atomically
        try:
            final_path = atomic_png_save(img_rgb, output_path)
        except Exception as e:
            raise AppError("FILE_IO", f"Failed to save preview: {e}")
        
        # Log success
        json_log("INFO", "preview_complete", job_id=job_id, seed=seed,
                output_path=str(final_path), luminance=luma, size_kb=Path(final_path).stat().st_size / 1024)
        
        return str(final_path)
        
    except AppError:
        # Re-raise AppError as-is
        raise
        
    except Image.DecompressionBombError as e:
        log_error("preview_failed", e, job_id=job_id, seed=seed, garment_meta=garment_meta)
        raise AppError("IMG_BOMB", f"Image too large: {e}")
        
    except Exception as e:
        # Log and convert to AppError
        log_error("preview_failed", e, job_id=job_id, seed=seed, garment_meta=garment_meta)
        
        # Try to generate debug checkerboard as fallback
        try:
            debug_img = checker_debug(PREVIEW_SIZE)
            if output_path is None:
                safe_name = "".join(c for c in name if c.isalnum() or c in "._- ")
                output_path = str(PREVIEW_DIR / f"{safe_name}_ERROR.png")
            atomic_png_save(debug_img, output_path)
            json_log("WARN", "preview_fallback_debug", job_id=job_id, output_path=output_path)
        except:
            pass  # Ignore fallback errors
        
        raise AppError.from_exception(e, job_id=job_id, garment_meta=garment_meta)


def render_batch_previews(garments: list) -> Dict[str, str]:
    """
    Render previews for multiple garments.
    
    Args:
        garments: List of garment metadata dicts
    
    Returns:
        dict: Mapping of garment names to preview paths
    """
    previews = {}
    
    for garment in garments:
        try:
            name = garment.get("name", "Untitled")
            path = render_preview(garment)
            previews[name] = path
        except Exception as e:
            print(f"Warning: Could not render preview for {name}: {e}")
            continue
    
    return previews


def clear_preview_cache():
    """Delete all cached preview images"""
    if PREVIEW_DIR.exists():
        for file in PREVIEW_DIR.glob("*.png"):
            try:
                file.unlink()
            except Exception as e:
                print(f"Warning: Could not delete {file}: {e}")

