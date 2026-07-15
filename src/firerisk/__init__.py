"""Global Wildland Fire Risk Explorer research package."""

from .categories import category_for_score
from .fwi import FWIState, calculate_fwi_day

__all__ = ["FWIState", "calculate_fwi_day", "category_for_score"]
__version__ = "0.1.0"
