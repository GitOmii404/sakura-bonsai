"""
Asset Manager for Sakura Bonsai.
Loads and caches pre-rendered PNG sprites, custom art packs, and 3D skeleton points.
Supports pluggable art packs and procedural fallbacks.
"""

import os
import json
from typing import Dict, Any, List, Optional
from PIL import Image

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
PACKS_DIR = os.path.join(os.path.dirname(__file__), "packs")

_PACK_INSTANCES: Dict[str, "AssetManager"] = {}

class AssetManager:
    """Loads and caches images, spritesheets, and structural skeleton points across asset packs."""
    
    def __init__(self, pack: str = "default"):
        self.pack = pack
        self.pack_dir = self._resolve_pack_dir(pack)
        self.images: Dict[str, Image.Image] = {}
        self.skeleton: Dict[str, Any] = {}
        self._load_skeleton()
        if self.pack not in ("code", "minimal"):
            self._load_images()

    def _resolve_pack_dir(self, pack: str) -> Optional[str]:
        if pack in ("code", "minimal"):
            return None
        if os.path.isdir(pack):
            return pack
        pack_in_packs = os.path.join(PACKS_DIR, pack)
        if os.path.isdir(pack_in_packs):
            return pack_in_packs
        if os.path.isdir(ASSETS_DIR):
            return ASSETS_DIR
        return None

    def _load_skeleton(self):
        # 1. Check pack dir for skeleton.json
        if self.pack_dir:
            sk_path = os.path.join(self.pack_dir, "skeleton.json")
            if os.path.exists(sk_path):
                try:
                    with open(sk_path, "r", encoding="utf-8") as f:
                        self.skeleton = json.load(f)
                        return
                except Exception:
                    pass
        # 2. Check default ASSETS_DIR
        sk_path = os.path.join(ASSETS_DIR, "skeleton.json")
        if os.path.exists(sk_path):
            try:
                with open(sk_path, "r", encoding="utf-8") as f:
                    self.skeleton = json.load(f)
                    return
            except Exception:
                pass
        # 3. Minimal fallback
        self.skeleton = {"w": 1000, "h": 680, "anchor": [492, 542], "pts": []}

    def _load_images(self):
        if not self.pack_dir or not os.path.exists(self.pack_dir):
            return
        for name in ["tree", "pot", "pot_weathered", "fl", "lf", "snow", "sn2", "bi", "nz"]:
            path = os.path.join(self.pack_dir, f"{name}.png")
            if not os.path.exists(path) and self.pack_dir != ASSETS_DIR:
                path = os.path.join(ASSETS_DIR, f"{name}.png")
            if os.path.exists(path):
                try:
                    img = Image.open(path).convert("RGBA")
                    self.images[name] = img
                except Exception:
                    pass

    def has_image(self, name: str) -> bool:
        return name in self.images

    def get_image(self, name: str) -> Optional[Image.Image]:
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

def get_assets(pack: str = "default") -> AssetManager:
    if pack not in _PACK_INSTANCES:
        _PACK_INSTANCES[pack] = AssetManager(pack)
    return _PACK_INSTANCES[pack]
