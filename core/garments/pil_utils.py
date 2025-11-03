"""
PIL/Pillow utilities for safe RGBA garment texture generation.
Prevents accidental black multiply and alpha compositing issues.
"""

from PIL import Image, ImageColor, ImageDraw
import numpy as np
from typing import Tuple


def parse_hex(color: str) -> Tuple[int, int, int, int]:
    """Parse hex color to RGBA tuple with full opacity."""
    try:
        rgb = ImageColor.getrgb(color)
        return (rgb[0], rgb[1], rgb[2], 255)
    except:
        # Fallback to gray if invalid
        return (200, 200, 200, 255)


def solid_rgba(size: Tuple[int, int], color_hex: str) -> Image.Image:
    """Create solid color RGBA image."""
    return Image.new("RGBA", size, parse_hex(color_hex))


def ensure_rgb(img: Image.Image) -> Image.Image:
    """
    Convert to RGB safely for display/save.
    Prevents black-with-alpha artifacts in viewers.
    """
    if img.mode == "RGBA":
        # Force alpha to 255 (fully opaque) to avoid transparent-as-black
        r, g, b, a = img.split()
        opaque = Image.merge("RGBA", (r, g, b, Image.new("L", img.size, 255)))
        return opaque.convert("RGB")
    return img.convert("RGB") if img.mode != "RGB" else img


def apply_mask_rgba(texture_rgba: Image.Image, mask: Image.Image) -> Image.Image:
    """
    Apply mask to texture without introducing black artifacts.
    mask: L mode (255=visible, 0=transparent)
    """
    if mask.mode != "L":
        mask = mask.convert("L")
    
    # Start with transparent base (NOT black)
    base = Image.new("RGBA", texture_rgba.size, (0, 0, 0, 0))
    
    # Composite texture over transparent using mask
    base.paste(texture_rgba, (0, 0), mask)
    return base


def checker_debug(size: Tuple[int, int]) -> Image.Image:
    """
    Generate visible checkerboard pattern for debugging.
    Use instead of black when texture fails to load.
    """
    w, h = size
    img = Image.new("RGBA", size, (255, 255, 255, 255))
    dr = ImageDraw.Draw(img)
    step = max(8, min(w, h) // 32)
    
    for y in range(0, h, step):
        for x in range(0, w, step):
            if (x // step + y // step) % 2 == 0:
                dr.rectangle([x, y, x + step, y + step], fill=(200, 200, 200, 255))
    
    return img


def mean_luma_rgb(img_rgb: Image.Image) -> float:
    """
    Calculate mean luminance using Rec. 709 coefficients.
    Returns 0-255 range.
    """
    try:
        arr = np.asarray(img_rgb.convert("RGB"), dtype=np.uint8)
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        # Rec. 709 luma weights
        return float((0.2126 * r + 0.7152 * g + 0.0722 * b).mean())
    except:
        return 128.0  # Neutral fallback


def blend_overlay(base: Image.Image, overlay: Image.Image, alpha: float = 1.0) -> Image.Image:
    """
    Blend overlay onto base with optional alpha multiplier.
    Both must be RGBA.
    """
    if alpha < 1.0:
        # Reduce overlay alpha
        r, g, b, a = overlay.split()
        a = a.point(lambda x: int(x * alpha))
        overlay = Image.merge("RGBA", (r, g, b, a))
    
    return Image.alpha_composite(base, overlay)


def validate_not_black(img: Image.Image, base_color: str, threshold: float = 5.0) -> None:
    """
    Raise error if image is unexpectedly black (likely a pipeline bug).
    Only checks if base_color is NOT black.
    """
    if base_color.lower() not in ("#000", "#000000", "black"):
        luma = mean_luma_rgb(img)
        if luma < threshold:
            raise RuntimeError(
                f"Preview too dark (luma={luma:.1f})—likely alpha/mask pipeline error. "
                f"Expected base_color={base_color}"
            )

