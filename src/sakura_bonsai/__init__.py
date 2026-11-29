"""
🌸 Sakura Bonsai: A living, breathing GitHub activity bonsai tree for your profile README.
"""

__version__ = "1.0.0"

from .models import BonsaiState, resolve_season, is_festive_season
from .collector import GitHubCollector
from .assets import AssetManager, get_assets
from .renderer import BonsaiRenderer
from .animator import render_bonsai_gif, render_bonsai_png

__all__ = [
    "BonsaiState",
    "BonsaiRenderer",
    "GitHubCollector",
    "AssetManager",
    "get_assets",
    "render_bonsai_gif",
    "render_bonsai_png",
    "resolve_season",
    "is_festive_season",
]
