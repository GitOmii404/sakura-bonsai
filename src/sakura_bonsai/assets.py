"""
Asset Manager for Sakura Bonsai.
Loads and caches pre-rendered PNG sprites and 3D skeleton points.
"""

import os
import json
from typing import Dict, Any, List
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

class AssetManager:
    """Loads and caches images, spritesheets, and structural skeleton points."""
    
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AssetManager, cls).__new__(cls)
            cls._instance._init_assets()
        return cls._instance

    def _init_assets(self):
        self.images: Dict[str, Image.Image] = {}
        self.skeleton: Dict[str, Any] = {}
        self._load_skeleton()
        self._load_images()

    def _load_skeleton(self):
        sk_path = os.path.join(ASSETS_DIR, "skeleton.json")
        if os.path.exists(sk_path):
            with open(sk_path, "r", encoding="utf-8") as f:
                self.skeleton = json.load(f)
        else:
            self.skeleton = {"w": 1000, "h": 680, "anchor": [492, 542], "pts": []}

    def _load_images(self):
        for name in ["tree", "pot", "pot_weathered", "fl", "lf", "snow", "sn2", "bi", "nz"]:
            path = os.path.join(ASSETS_DIR, f"{name}.png")
            if os.path.exists(path):
                img = Image.open(path).convert("RGBA")
                self.images[name] = img

    def get_image(self, name: str) -> Image.Image:
        """Get an image asset by name, with fallback to pot if pot_weathered is missing."""
        if name == "pot_weathered" and "pot_weathered" not in self.images:
            return self.images.get("pot")
        return self.images.get(name)

    @property
    def anchor(self) -> List[int]:
        return self.skeleton.get("anchor", [492, 542])

    @property
    def points(self) -> List[List[int]]:
        return self.skeleton.get("pts", [])

    @property
    def width(self) -> int:
        return self.skeleton.get("w", 1000)

    @property
    def height(self) -> int:
        return self.skeleton.get("h", 680)

def get_assets() -> AssetManager:
    return AssetManager()
