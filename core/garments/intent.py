"""
Intent Parser - Convert natural language prompts to GarmentSpec.
Uses rule-based parsing with optional LLM fallback for complex requests.
"""

import re
from typing import Optional, Tuple
from app.garments.specs import GarmentSpec, Graphic

# Try to import LLM for complex parsing
try:
    from core.llm_connector import llm
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False


class IntentParser:
    """Parse natural language into structured GarmentSpec"""
    
    # Keyword mappings for rule-based parsing
    GARMENT_KEYWORDS = {
        'tshirt': ['tshirt', 't-shirt', 'tee', 'shirt'],
        'hoodie': ['hoodie', 'sweatshirt', 'pullover'],
        'sweatpants': ['sweatpants', 'joggers', 'track pants'],
        'shorts': ['shorts'],
        'jeans': ['jeans', 'denim pants'],
        'skirt': ['skirt'],
        'dress': ['dress', 'gown']
    }
    
    FIT_KEYWORDS = {
        'oversized': ['oversized', 'baggy', 'loose'],
        'slim': ['slim', 'fitted', 'tight', 'skinny'],
        'relaxed': ['relaxed', 'comfortable', 'easy'],
        'regular': ['regular', 'normal', 'standard']
    }
    
    FABRIC_KEYWORDS = {
        'cotton': ['cotton'],
        'jersey': ['jersey'],
        'fleece': ['fleece', 'cozy'],
        'denim': ['denim', 'jean'],
        'silk': ['silk', 'silky', 'satin'],
        'wool': ['wool', 'woolen'],
        'poly': ['poly', 'polyester', 'synthetic']
    }
    
    WASH_KEYWORDS = {
        'vintage': ['vintage', 'faded', 'distressed', 'worn'],
        'acid': ['acid wash', 'acid-wash', 'bleached'],
        'stone': ['stone wash', 'stone-wash'],
        'raw': ['raw', 'unwashed', 'dark']
    }
    
    PATTERN_KEYWORDS = {
        'stripes': ['stripe', 'striped', 'stripes'],
        'check': ['check', 'checkered', 'plaid', 'gingham'],
        'polka': ['polka', 'dot', 'dotted', 'polka dot'],
        'floral': ['floral', 'flower', 'flowers', 'botanical'],
        'logo_repeat': ['logo repeat', 'all-over logo', 'monogram']
    }
    
    PLACEMENT_KEYWORDS = {
        'front_center': ['front center', 'center', 'front', 'middle'],
        'back_center': ['back center', 'back', 'rear'],
        'left_chest': ['left chest', 'left', 'left side'],
        'right_chest': ['right chest', 'right', 'right side'],
        'sleeve_left': ['left sleeve', 'left arm'],
        'sleeve_right': ['right sleeve', 'right arm']
    }
    
    @classmethod
    def parse(cls, text: str, use_llm: bool = True) -> GarmentSpec:
        """
        Parse text into GarmentSpec using rule-based approach + optional LLM.
        
        Args:
            text: Natural language description
            use_llm: Whether to use LLM for complex parsing (fallback to rules if unavailable)
        
        Returns:
            GarmentSpec with extracted properties
        """
        text_lower = text.lower()
        
        # Start with defaults
        spec = GarmentSpec()
        
        # 1. Extract garment type
        spec.garment_type = cls._extract_garment_type(text_lower)
        
        # 2. Extract fit
        spec.fit = cls._extract_fit(text_lower)
        
        # 3. Extract fabric
        spec.fabric = cls._extract_fabric(text_lower)
        
        # 4. Extract wash
        spec.wash = cls._extract_wash(text_lower)
        
        # 5. Extract pattern
        spec.pattern = cls._extract_pattern(text_lower)
        
        # 6. Extract colors
        spec.base_color, spec.secondary_color = cls._extract_colors(text_lower)
        
        # 7. Extract stitching details
        spec.contrast_stitch = 'contrast stitch' in text_lower or 'contrast thread' in text_lower
        
        # 8. Extract graphics/placements
        spec.graphics = cls._extract_graphics(text, text_lower)
        
        # 9. Store original prompt as notes
        spec.notes = text
        
        # 10. Use LLM for refinement if available and requested
        if use_llm and LLM_AVAILABLE:
            spec = cls._refine_with_llm(text, spec)
        
        return spec
    
    @classmethod
    def _extract_garment_type(cls, text: str) -> str:
        """Extract garment type from text"""
        for garment_type, keywords in cls.GARMENT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    return garment_type
        return 'tshirt'  # Default
    
    @classmethod
    def _extract_fit(cls, text: str) -> str:
        """Extract fit from text"""
        for fit, keywords in cls.FIT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    return fit
        return 'regular'  # Default
    
    @classmethod
    def _extract_fabric(cls, text: str) -> str:
        """Extract fabric from text"""
        for fabric, keywords in cls.FABRIC_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    return fabric
        return 'cotton'  # Default
    
    @classmethod
    def _extract_wash(cls, text: str) -> Optional[str]:
        """Extract wash type from text"""
        for wash, keywords in cls.WASH_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    return wash
        return 'none'
    
    @classmethod
    def _extract_pattern(cls, text: str) -> Optional[str]:
        """Extract pattern from text"""
        for pattern, keywords in cls.PATTERN_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text:
                    return pattern
        return 'none'
    
    @classmethod
    def _extract_colors(cls, text: str) -> Tuple[str, Optional[str]]:
        """
        Extract base and secondary colors from text.
        Returns (base_color, secondary_color)
        """
        # Color name to hex mapping
        COLOR_MAP = {
            'black': '#000000',
            'white': '#FFFFFF',
            'red': '#E63946',
            'blue': '#457B9D',
            'navy': '#1D3557',
            'green': '#2A9D8F',
            'yellow': '#F1FAEE',
            'orange': '#F4A261',
            'purple': '#9D4EDD',
            'pink': '#FF006E',
            'brown': '#8B4513',
            'gray': '#6C757D',
            'grey': '#6C757D',
            'beige': '#F5F3E7',
            'cream': '#FFFDD0',
            'olive': '#808000',
            'maroon': '#800000',
            'teal': '#008080',
            'indigo': '#4B0082',
            'crimson': '#DC143C',
        }
        
        # Find all color mentions
        colors_found = []
        for color_name, hex_code in COLOR_MAP.items():
            if color_name in text:
                colors_found.append(hex_code)
        
        # Check for hex codes directly
        hex_pattern = r'#[0-9A-Fa-f]{6}'
        hex_matches = re.findall(hex_pattern, text)
        colors_found.extend(hex_matches)
        
        # Assign colors
        base = colors_found[0] if colors_found else '#CCCCCC'
        secondary = colors_found[1] if len(colors_found) > 1 else None
        
        return base, secondary
    
    @classmethod
    def _extract_graphics(cls, original_text: str, text_lower: str) -> list:
        """Extract graphics placements and prompts"""
        graphics = []
        
        # Look for placement keywords followed by graphics descriptions
        # Pattern: "left chest rose" or "front center logo"
        for placement, keywords in cls.PLACEMENT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text_lower:
                    # Try to extract what comes after the placement
                    pattern = rf'{re.escape(keyword)}\s+(\w+(?:\s+\w+)*)'
                    match = re.search(pattern, text_lower)
                    if match:
                        prompt = match.group(1).strip()
                        # Limit prompt to 3 words max
                        prompt_words = prompt.split()[:3]
                        prompt = " ".join(prompt_words)
                        
                        if prompt:
                            graphics.append(Graphic(
                                placement=placement,
                                prompt=prompt
                            ))
                    break  # Only take first match per placement
        
        return graphics
    
    @classmethod
    def _refine_with_llm(cls, text: str, initial_spec: GarmentSpec) -> GarmentSpec:
        """Use LLM to refine and fill in missing details"""
        if not LLM_AVAILABLE:
            return initial_spec
        
        try:
            system_prompt = """You are a fashion design assistant. Extract garment specifications from user prompts.
Respond with ONLY a JSON object (no markdown, no extra text) with these exact fields:
{
  "garment_type": "tshirt|hoodie|sweatpants|shorts|jeans|skirt|dress",
  "fit": "regular|oversized|slim|relaxed",
  "base_color": "#HEXCODE",
  "secondary_color": "#HEXCODE or null",
  "fabric": "cotton|jersey|fleece|denim|silk|wool|poly",
  "wash": "none|vintage|acid|stone|raw",
  "pattern": "none|stripes|check|polka|floral|logo_repeat",
  "pattern_scale": 0.5 to 2.0,
  "contrast_stitch": true/false
}"""
            
            user_prompt = f"Extract specs from: {text}\n\nCurrent interpretation: {initial_spec.to_dict()}"
            
            response = llm.send_message(user_prompt, system_prompt=system_prompt)
            
            if response:
                import json
                # Try to extract JSON from response
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group(0))
                    
                    # Update spec with LLM refinements (keep existing if LLM returns null)
                    for key, value in data.items():
                        if value is not None and hasattr(initial_spec, key):
                            setattr(initial_spec, key, value)
            
        except Exception as e:
            print(f"LLM refinement failed: {e}, using rule-based result")
        
        return initial_spec


# Convenience function
def parse_intent(text: str, use_llm: bool = True) -> GarmentSpec:
    """Parse natural language into GarmentSpec"""
    return IntentParser.parse(text, use_llm=use_llm)

