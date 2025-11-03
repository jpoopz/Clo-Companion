"""
GarmentSpec - Single source of truth for garment design state.
This dataclass is used across both backend and frontend for consistency.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Literal, Optional
import random


# Type aliases for better IDE support
Placement = Literal['front_center', 'back_center', 'left_chest', 'right_chest', 'sleeve_left', 'sleeve_right']
GarmentType = Literal['tshirt', 'hoodie', 'sweatpants', 'shorts', 'jeans', 'skirt', 'dress']
Fit = Literal['regular', 'oversized', 'slim', 'relaxed']
Fabric = Literal['cotton', 'jersey', 'fleece', 'denim', 'silk', 'wool', 'poly']
Wash = Literal['none', 'vintage', 'acid', 'stone', 'raw']
Pattern = Literal['none', 'stripes', 'check', 'polka', 'floral', 'logo_repeat']
View = Literal['front', 'back']


@dataclass
class Graphic:
    """Graphics placement on garment (logos, text, images)"""
    placement: Placement
    prompt: str  # Text description of what to render
    
    def to_dict(self):
        return {"placement": self.placement, "prompt": self.prompt}
    
    @classmethod
    def from_dict(cls, data: dict):
        return cls(placement=data["placement"], prompt=data["prompt"])


@dataclass
class GarmentSpec:
    """
    Complete specification for a garment design.
    This is the single source of truth that both UI and backend use.
    """
    # Core properties
    garment_type: GarmentType = 'tshirt'
    fit: Fit = 'regular'
    base_color: str = '#222222'
    fabric: Fabric = 'cotton'
    
    # Optional styling
    wash: Optional[Wash] = 'none'
    pattern: Optional[Pattern] = 'none'
    pattern_scale: float = 1.0
    secondary_color: Optional[str] = None  # For patterns
    
    # Stitching details
    stitching_color: Optional[str] = None
    contrast_stitch: bool = False
    
    # Graphics/placements
    graphics: List[Graphic] = field(default_factory=list)
    
    # Metadata
    notes: str = ''
    seed: Optional[int] = None
    view: View = 'front'
    
    # Internal tracking
    name: Optional[str] = None  # Auto-generated if None
    
    def __post_init__(self):
        """Ensure seed is set for deterministic rendering"""
        if self.seed is None:
            self.seed = random.randint(1, 999999)
        
        # Auto-generate name if not provided
        if self.name is None:
            self.name = self._generate_name()
    
    def _generate_name(self) -> str:
        """Generate a descriptive name from spec properties"""
        parts = []
        
        # Add wash/style prefix
        if self.wash and self.wash != 'none':
            parts.append(self.wash.title())
        
        # Add fit
        if self.fit != 'regular':
            parts.append(self.fit.title())
        
        # Add fabric if not cotton
        if self.fabric != 'cotton':
            parts.append(self.fabric.title())
        
        # Add garment type
        parts.append(self.garment_type.title())
        
        return " ".join(parts) if parts else "Custom Garment"
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        data = asdict(self)
        # Convert Graphic objects properly
        data['graphics'] = [g.to_dict() if isinstance(g, Graphic) else g for g in self.graphics]
        return data
    
    @classmethod
    def from_dict(cls, data: dict) -> 'GarmentSpec':
        """Create GarmentSpec from dictionary"""
        # Convert graphics list
        if 'graphics' in data and data['graphics']:
            data['graphics'] = [
                Graphic.from_dict(g) if isinstance(g, dict) else g 
                for g in data['graphics']
            ]
        return cls(**data)
    
    def clone(self) -> 'GarmentSpec':
        """Create a deep copy of this spec"""
        return GarmentSpec.from_dict(self.to_dict())
    
    def with_seed(self, seed: int) -> 'GarmentSpec':
        """Create a variation with a different seed"""
        clone = self.clone()
        clone.seed = seed
        return clone
    
    def with_view(self, view: View) -> 'GarmentSpec':
        """Create a copy with different view"""
        clone = self.clone()
        clone.view = view
        return clone
    
    def signature(self) -> str:
        """
        Generate a unique signature for this spec (excluding seed/view).
        Used for cache key or comparison.
        """
        import hashlib
        import json
        
        # Exclude seed and view from signature
        data = self.to_dict()
        data.pop('seed', None)
        data.pop('view', None)
        data.pop('name', None)  # Name is derived
        
        # Sort keys for consistent hashing
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.md5(json_str.encode()).hexdigest()[:12]


def default_spec() -> GarmentSpec:
    """Create a default spec for testing/initialization"""
    return GarmentSpec(
        garment_type='tshirt',
        fit='regular',
        base_color='#CCCCCC',
        fabric='cotton',
        pattern='none'
    )

