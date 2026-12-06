"""
Procedural Renderer for Sakura Bonsai.
Renders high-fidelity bonsai frames with seasonal foliage, particle physics,
antique weathered Tokoname pot, contact shadows, wabi-sabi creeping moss,
and dynamic festive lights.
"""

import math
from datetime import datetime
import numpy as np
from PIL import Image, ImageDraw
from typing import Tuple, List, Dict, Any, Optional

from .models import BonsaiState
from .assets import get_assets

TAU = 2.0 * math.pi
M = 40  # Margin offset in canvas coordinates

LANG_COLORS: Dict[str, Tuple[int, int, int]] = {
    "Python": (53, 114, 165),
    "JavaScript": (241, 224, 90),
    "TypeScript": (49, 120, 198),
    "Rust": (222, 165, 132),
    "Go": (0, 173, 216),
    "Java": (176, 114, 25),
    "C++": (243, 75, 125),
    "C": (110, 118, 129),
    "HTML": (227, 76, 38),
    "CSS": (86, 61, 124),
    "Shell": (137, 224, 81),
    "Ruby": (204, 52, 45),
    "Swift": (240, 81, 56),
    "Kotlin": (169, 123, 255),
}

def _lang_color(name: str) -> Tuple[int, int, int]:
    """Deterministically resolve an RGB accent color for any programming language."""
    if name in LANG_COLORS:
        return LANG_COLORS[name]
    h = sum((i + 1) * ord(ch) for i, ch in enumerate(name))
    return (80 + (h * 53) % 155, 80 + (h * 97) % 155, 80 + (h * 139) % 155)

class BonsaiRenderer:
    """Core procedural rendering engine for Sakura Bonsai."""

    def __init__(self, state: BonsaiState):
        self.state = state
        self.assets = get_assets(getattr(state, "pack", "default"))
        self.cw = state.width
        self.ch = state.height
        self.pw = self.assets.width
        self.ph = self.assets.height
        self.ax, self.ay = self.assets.anchor

        self._s_frac = 0.36 + 0.64 * (min(1.0, self.state.contrib / 1500.0) ** 0.7)
        self._s_idx = int(round(self._s_frac * 255))
        self._top_langs = self._resolve_top_languages()

        self._fl_sprites: List[Image.Image] = []
        self._lf_summer: List[Image.Image] = []
        self._lf_autumn: List[Image.Image] = []
        self._init_sprite_caches()

        self._themed_pot = self._build_themed_pot()
        self._masked_tree = self._build_masked_tree()
        self._masked_snow = self._apply_growth_mask(self.assets.get_image("snow"), snow_progress=0.85)
        self._masked_sn2 = self._apply_growth_mask(self.assets.get_image("sn2"), snow_progress=0.85)

        # Precompute light positions if festive is active
        self._init_festive_lights()

    def _resolve_top_languages(self) -> List[Tuple[str, float, Tuple[int, int, int]]]:
        """Return top 3 languages sorted deterministically by percentage descending."""
        langs = getattr(self.state, "languages", None) or {}
        ordered = sorted(langs.items(), key=lambda kv: (-float(kv[1]), kv[0]))[:3]
        return [(name, float(pct), _lang_color(name)) for name, pct in ordered if float(pct) > 0]

    def _droop_px(self, x: float, y: float) -> float:
        """Compute downward branch droop in pixels from inactivity."""
        inact = self.state.inactive
        if inact < 2:
            return 0.0
        dist_x = abs(x - self.ax) / 480.0
        height_w = max(0.1, 1.0 - max(0.0, y - 60.0) / 520.0)
        return dist_x * (0.45 + 0.55 * height_w) * min(1.0, inact / 14.0) * 28.0

    def _apply_growth_mask(
        self, img: Optional[Image.Image], snow_progress: Optional[float] = None
    ) -> Optional[Image.Image]:
        """Mask tree/snow layer by bi.png branch growth threshold and optional nz.png snow density."""
        if img is None:
            return None
        bi_img = self.assets.get_image("bi")
        if bi_img is None or (self._s_frac >= 0.999 and snow_progress is None):
            return img

        src = np.array(img, dtype=np.float32)
        bi_arr = np.array(bi_img.resize(img.size, Image.Resampling.BILINEAR), dtype=np.float32)
        if bi_arr.ndim == 3:
            bi_arr = bi_arr[:, :, 0]
        if self._s_frac >= 0.999:
            k = np.ones_like(bi_arr)
        else:
            k = np.clip((self._s_idx - bi_arr) / 5.0 + 0.5, 0.0, 1.0)

        if snow_progress is not None:
            nz_img = self.assets.get_image("nz")
            if nz_img is not None:
                nz_arr = np.array(nz_img.resize(img.size, Image.Resampling.BILINEAR), dtype=np.float32)
                if nz_arr.ndim == 3:
                    nz_arr = nz_arr[:, :, 0]
                k *= np.clip((snow_progress * 1.25 - nz_arr / 255.0) * 6.0, 0.0, 1.0)

        src[:, :, 3] = np.clip(src[:, :, 3] * k, 0, 255)
        return Image.fromarray(src.astype(np.uint8), mode="RGBA")

    def _build_masked_tree(self) -> Optional[Image.Image]:
        """Build contribution-grown trunk image with optional inactivity droop warp."""
        tree_img = self._apply_growth_mask(self.assets.get_image("tree"))
        if tree_img is None:
            return None
        if self.state.inactive < 3:
            return tree_img

        # Apply progressive downward branch sag on outer canopy wings
        arr = np.array(tree_img)
        h, w, _ = arr.shape
        xs = np.arange(w, dtype=np.float32)
        droop_factor = min(1.0, self.state.inactive / 14.0)
        # No sag at trunk center (|x - ax| <= 75), smooth increase toward outer wings
        wing = np.clip((np.abs(xs - float(self.ax)) - 75.0) / 400.0, 0.0, 1.0)
        dy_col = np.round((wing ** 1.3) * droop_factor * 20.0).astype(np.int32)

        out = np.zeros_like(arr)
        ys = np.arange(h, dtype=np.int32)[:, None]
        src_y = ys - dy_col[None, :]
        valid = (src_y >= 0) & (src_y < h)
        # Keep pot-rim/root base anchored below y=480
        valid &= (ys < 490) | (dy_col[None, :] == 0)
        safe_y = np.clip(src_y, 0, h - 1)
        out[ys, np.arange(w)[None, :]] = np.where(
            valid[:, :, None], arr[safe_y, np.arange(w)[None, :]], arr[ys, np.arange(w)[None, :]]
        )
        return Image.fromarray(out, mode="RGBA")

    def _build_themed_pot(self) -> Optional[Image.Image]:
        """Apply state.theme ('Tokoname', 'Natural', 'Dark', or language glaze) to pot sprite."""
        theme = (self.state.theme or "Tokoname").strip()
        theme_low = theme.lower()

        if theme_low == "natural":
            base_pot = self.assets.get_image("pot") or self.assets.get_image("pot_weathered")
        else:
            base_pot = self.assets.get_image("pot_weathered") or self.assets.get_image("pot")

        if base_pot is None:
            return None

        if theme_low in ("tokoname", "natural"):
            pot = base_pot.copy()
        elif theme_low == "dark":
            arr = np.array(base_pot, dtype=np.float32)
            alpha = arr[:, :, 3] > 10
            lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
            t = np.clip(lum / 180.0, 0.0, 1.0)
            arr[:, :, 0] = np.where(alpha, 24.0 + 52.0 * (t ** 0.9), arr[:, :, 0])
            arr[:, :, 1] = np.where(alpha, 26.0 + 54.0 * (t ** 0.9), arr[:, :, 1])
            arr[:, :, 2] = np.where(alpha, 32.0 + 64.0 * (t ** 0.9), arr[:, :, 2])
            pot = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
        else:
            # Language or custom ceramic glaze tint
            glaze = _lang_color(theme)
            arr = np.array(base_pot, dtype=np.float32)
            alpha = arr[:, :, 3] > 10
            lum = (0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]) / 180.0
            t = np.clip(lum, 0.18, 1.25)
            for ch in range(3):
                target = glaze[ch] * t
                arr[:, :, ch] = np.where(alpha, arr[:, :, ch] * 0.42 + target * 0.58, arr[:, :, ch])
            pot = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")

        return pot

    def _get_grown_points(self) -> List[List[int]]:
        """Return branch skeleton points unlocked by current contributions."""
        pts = self.assets.points
        if not pts:
            mx0 = self.ax + 13
            my0 = self.ay + 24
            clusters = [
                (mx0 - 160, my0 - 170, 50), (mx0 + 170, my0 - 230, 80),
                (mx0 - 120, my0 - 290, 120), (mx0 + 110, my0 - 340, 160),
                (mx0 - 40, my0 - 410, 200), (mx0 + 50, my0 - 420, 220),
                (mx0, my0 - 350, 180), (mx0 - 210, my0 - 220, 140),
                (mx0 + 210, my0 - 280, 170),
            ]
            pts = []
            for cx, cy, order in clusters:
                for k in range(36):
                    ang = (k * 2.39996)
                    rad = 8.0 + (k % 9) * 8.5
                    pts.append([int(cx + math.cos(ang) * rad * 1.4), int(cy + math.sin(ang) * rad * 0.75), order])
        grown = [p for p in pts if p[2] <= self._s_idx and 15 <= p[1] <= 475]
        return grown or pts[:40]

    def _init_sprite_caches(self):
        """Pre-slice and cache scaled/rotated blossom and leaf sprites once."""
        fl_sheet = self.assets.get_image("fl")
        if fl_sheet:
            fw = fl_sheet.width // 5
            fh = fl_sheet.height
            for tile_idx in (0, 1, 2, 3):
                tile = fl_sheet.crop((tile_idx * fw, 0, (tile_idx + 1) * fw, fh))
                for sz, ang in ((28, -18), (34, 12), (24, 34)):
                    sp = tile.resize((sz, sz), Image.Resampling.BILINEAR).rotate(ang, expand=True)
                    self._fl_sprites.append(sp)

        lf_sheet = self.assets.get_image("lf")
        if lf_sheet:
            lw = lf_sheet.width // 9
            lh = lf_sheet.height
            for tile_idx in (1, 2, 3, 8):
                tile = lf_sheet.crop((tile_idx * lw, 0, (tile_idx + 1) * lw, lh))
                for h_sz, ang in ((28, -22), (34, 18), (24, 42)):
                    w_sz = max(8, int(h_sz * (lw / float(lh))))
                    sp = tile.resize((w_sz, h_sz), Image.Resampling.BILINEAR).rotate(ang, expand=True)
                    self._lf_summer.append(sp)
            for tile_idx in (5, 4, 6, 0):
                tile = lf_sheet.crop((tile_idx * lw, 0, (tile_idx + 1) * lw, lh))
                for h_sz, ang in ((28, -25), (34, 15), (24, 40)):
                    w_sz = max(8, int(h_sz * (lw / float(lh))))
                    sp = tile.resize((w_sz, h_sz), Image.Resampling.BILINEAR).rotate(ang, expand=True)
                    self._lf_autumn.append(sp)

    def _init_festive_lights(self):
        """Nestle festive fairy lights on visible grown branches."""
        if not self.state.festive:
            self.lights = []
            return

        grown = self._get_grown_points()

        colors = [
            (255, 208, 55),   # Radiant Gold
            (255, 34, 50),    # Ruby Red
            (25, 235, 115),   # Emerald Green
            (45, 170, 255),   # Sapphire Blue
            (255, 130, 20),   # Warm Amber
            (230, 60, 215),   # Magenta Violet
            (255, 250, 225)   # Brilliant Candlelight White
        ]

        k_max = min(120, len(grown), self.state.contrib, self.state.streak)
        self.lights = []
        for i in range(k_max):
            pt = grown[i % len(grown)]
            self.lights.append({
                "x": pt[0],
                "y": pt[1],
                "c": colors[i % len(colors)],
                "ph": (i * 1.618) % TAU,
                "spd": 0.9 + ((i * 7) % 9) * 0.12,
                "mode": i % 4
            })

    def render_frame(self, t_norm: float) -> Image.Image:
        """Render a single frame for phase t_norm in [0, 1]."""
        t_norm = t_norm % 1.0
        # Canvas layers:
        # Base RGBA canvas (1080 x 770)
        canvas = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))

        # 1. Ground Contact Shadow
        self._draw_contact_shadow(canvas)

        # 2. Themed Bonsai Pot (Tokoname, Natural, Dark, or Language Glaze)
        if self._themed_pot is not None:
            canvas.alpha_composite(self._themed_pot, (M, M))
        else:
            self._draw_procedural_pot(canvas)

        # 2b. Deterministic Language Potter's Hanko & Glaze Accents
        if self._top_langs:
            self._draw_language_accents(canvas)

        # 3. Seasonal Soil & Fallen Detritus
        self._draw_soil_season(canvas, t_norm)

        # 4. Ancient Wabi-Sabi Creeping Moss over Rim
        self._draw_moss_creep(canvas)

        # 5. Tree Trunk with Sway Physics (reduced sway under inactivity stress)
        sway_scale = 1.0 - 0.5 * min(1.0, self.state.inactive / 10.0)
        sway = math.sin(t_norm * TAU) * 0.016 * sway_scale
        sway_px = math.sin(t_norm * TAU) * 6.0 * sway_scale
        self._draw_tree_trunk(canvas, sway, sway_px)

        # 6. Seasonal Foliage (Blossoms / Leaves / Snow Mounds)
        self._draw_foliage(canvas, t_norm, sway, sway_px)

        # 7. Dynamic Falling Particles (Petals / Leaves / Snowflakes / Summer Fireflies)
        self._draw_particles(canvas, t_norm, sway_px)

        # 7b. Ecological Visitors (Spring blossom butterfly; Summer perched Mejiro songbird)
        if self.state.season in ("spring", "summer") and self.state.inactive < 6:
            self._draw_seasonal_visitors(canvas, t_norm, sway_px)

        # 8. Festive Fairy Lights & Rim Reflections
        if self.state.festive and self.lights:
            self._draw_festive_lights(canvas, t_norm, sway, sway_px)

        # Apply background styling if requested
        if self.state.background == "dark":
            bg = Image.new("RGBA", (self.cw, self.ch), (27, 19, 23, 255))
            bg.alpha_composite(canvas)
            canvas = bg
        elif self.state.background == "light":
            bg = Image.new("RGBA", (self.cw, self.ch), (250, 248, 245, 255))
            bg.alpha_composite(canvas)
            canvas = bg

        # Scale down if requested (e.g. 0.5x for crisp web badge)
        if self.state.scale != 1.0:
            new_w = int(self.cw * self.state.scale)
            new_h = int(self.ch * self.state.scale)
            canvas = canvas.resize((new_w, new_h), Image.Resampling.LANCZOS)

        return canvas

    def _draw_contact_shadow(self, canvas: Image.Image):
        """Draw soft ambient belly shadow and deep foot ambient occlusion."""
        draw = ImageDraw.Draw(canvas)
        # Belly shadow: center (545, 712), rx=180, ry=9.5
        for r_step in range(16, 0, -1):
            alpha = int(45 * (1.0 - r_step / 16.0) ** 1.3)
            rx = int(180 * (r_step / 16.0))
            ry = int(9.5 * (r_step / 16.0))
            draw.ellipse([545 - rx, 712 - ry, 545 + rx, 712 + ry], fill=(14, 16, 20, alpha))

        # Left foot contact point: (428, 710.5), rx=44, ry=5.5
        for r_step in range(10, 0, -1):
            alpha = int(115 * (1.0 - r_step / 10.0) ** 1.1)
            rx = int(44 * (r_step / 10.0))
            ry = int(5.5 * (r_step / 10.0))
            draw.ellipse([428 - rx, 711 - ry, 428 + rx, 711 + ry], fill=(10, 12, 16, alpha))

        # Right foot contact point: (662, 710.5), rx=42, ry=5.5
        for r_step in range(10, 0, -1):
            alpha = int(115 * (1.0 - r_step / 10.0) ** 1.1)
            rx = int(42 * (r_step / 10.0))
            ry = int(5.5 * (r_step / 10.0))
            draw.ellipse([662 - rx, 711 - ry, 662 + rx, 711 + ry], fill=(10, 12, 16, alpha))

    def _draw_soil_season(self, canvas: Image.Image, t_norm: float):
        """Draw interior pot soil clipped to ellipse (545, 606, 188, 15.5)."""
        soil = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(soil)
        mx0, my0 = M + self.ax + 13, M + self.ay + 24
        inact = self.state.inactive

        if self.state.season == "spring":
            # Rich dewy emerald moss dappled with fallen cherry petals
            draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(36, 78, 38, 190))
            for i in range(28):
                ang = (i * 2.39996)
                rad = math.sqrt((i + 1) / 29.0)
                px = mx0 + math.cos(ang) * rad * 165
                py = my0 + math.sin(ang) * rad * 11.5
                draw.ellipse([px - 4, py - 2.5, px + 4, py + 2.5], fill=(255, 206, 220, 215))
        elif self.state.season == "summer":
            if inact < 3:
                draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(38, 86, 42, 210))
            elif inact < 8:
                draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(125, 115, 55, 210))
            else:
                draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(165, 135, 78, 230))
        elif self.state.season == "autumn":
            draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(95, 75, 42, 220))
            fall_cols = [(201, 42, 42, 230), (217, 72, 15, 230), (230, 119, 0, 235), (250, 176, 5, 235)]
            for i in range(34):
                ang = (i * 2.39996)
                rad = math.sqrt((i + 1) / 35.0)
                px = mx0 + math.cos(ang) * rad * 165
                py = my0 + math.sin(ang) * rad * 11.5
                draw.ellipse([px - 5, py - 2.8, px + 5, py + 2.8], fill=fall_cols[i % len(fall_cols)])
        elif self.state.season == "winter":
            # Winter snow cover
            draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(235, 242, 252, 235))
            draw.ellipse([mx0 - 165, my0 - 11, mx0 + 165, my0 + 11], fill=(255, 255, 255, 245))

        canvas.alpha_composite(soil)

    def _draw_moss_creep(self, canvas: Image.Image):
        """Draw wabi-sabi velvet moss cushions creeping over the ceramic rim."""
        streak = self.state.streak
        if streak < 15:
            return

        amt = min(1.0, (streak - 15.0) / 70.0)
        inact = self.state.inactive
        mx0, my0 = M + self.ax + 13, M + self.ay + 24
        rx, ry = 188.0, 15.5

        if inact < 3:
            pal_moss = [(18, 38, 22), (24, 58, 32), (34, 78, 44), (44, 98, 56), (58, 122, 68)]
        elif inact < 8:
            pal_moss = [(26, 42, 24), (38, 58, 32), (54, 75, 40), (72, 92, 48), (94, 115, 60)]
        else:
            pal_moss = [(45, 40, 25), (68, 58, 36), (95, 80, 48), (125, 105, 62), (148, 125, 75)]

        colonies = [
            {"ang": 0.28 * math.pi, "spd": 0.08 * math.pi, "crp": 0.035, "den": 35},
            {"ang": 0.44 * math.pi, "spd": 0.06 * math.pi, "crp": 0.025, "den": 25},
            {"ang": 0.62 * math.pi, "spd": 0.09 * math.pi, "crp": 0.040, "den": 40},
            {"ang": 0.78 * math.pi, "spd": 0.07 * math.pi, "crp": 0.030, "den": 30}
        ]

        moss_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(moss_img)

        def R(seed):
            n = math.sin(seed * 12.9898) * 43758.5453
            return n - math.floor(n)

        for c_idx, col in enumerate(colonies):
            n_pts = int(col["den"] * (0.4 + 0.6 * amt))
            for p in range(n_pts):
                seed = c_idx * 200 + p
                u1 = max(1e-5, R(seed * 3.1 + 1))
                u2 = R(seed * 5.7 + 2)
                r_gauss = math.sqrt(-2.0 * math.log(u1)) * math.cos(TAU * u2)
                ang = col["ang"] + r_gauss * (col["spd"] * 0.4)
                diff = abs(ang - col["ang"])
                prot = max(0.0, 1.0 - diff / col["spd"]) * col["crp"] * amt
                rad_scale = 0.990 + R(seed * 7.3) * (0.015 + prot)

                tx = mx0 + math.cos(ang) * rx * rad_scale
                ty = my0 + math.sin(ang) * ry * rad_scale
                tw = 1.8 + R(seed * 9.1) * 2.2
                th = 1.0 + R(seed * 11.3) * 1.4
                col_rgb = pal_moss[int(R(seed * 13.7) * len(pal_moss))]
                alpha = int(120 + R(seed * 17.9) * 105)

                draw.ellipse([tx - tw, ty - th, tx + tw, ty + th], fill=(col_rgb[0], col_rgb[1], col_rgb[2], alpha))

                # Spore highlight or winter frost
                if streak >= 45 and R(seed * 19.3) > 0.6:
                    if self.state.season == "winter" and self.state.snow:
                        spore_c = (245, 248, 255, 180)
                    elif inact < 3:
                        spore_c = (110, 185, 120, 170)
                    else:
                        spore_c = (165, 145, 95, 160)
                    draw.ellipse([tx - 0.7, ty - 0.7, tx + 0.7, ty + 0.7], fill=spore_c)

        canvas.alpha_composite(moss_img)

    def _draw_language_accents(self, canvas: Image.Image):
        """Render deterministic programming-language ceramic seal & top-3 legend."""
        layer = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)

        mx0 = M + self.ax + 13
        my0 = M + self.ay + 24

        # Subtle glazed ceramic hanko stamps on front of pot (up to 3 top languages)
        n_langs = len(self._top_langs)
        for idx, (name, pct, rgb) in enumerate(self._top_langs):
            sx = mx0 - (n_langs - 1) * 14 + idx * 28
            sy = my0 + 46
            if 0 <= sx < self.cw and 0 <= sy < self.ch:
                draw.rounded_rectangle(
                    [sx - 8, sy - 8, sx + 8, sy + 8],
                    radius=3,
                    fill=(rgb[0], rgb[1], rgb[2], 210),
                    outline=(255, 248, 240, 175),
                    width=1,
                )

        # Compact top-3 language indicator row tucked cleanly below pot shadow
        bar_y = min(self.ch - 22, my0 + 118)
        if bar_y > 0 and self.cw >= 320:
            x_cursor = max(16, min(self.cw - 240, mx0 - 115))
            for name, pct, rgb in self._top_langs:
                label = f"{name} {int(round(pct))}%"
                if x_cursor + 70 > self.cw - 8:
                    break
                draw.ellipse([x_cursor, bar_y + 3, x_cursor + 8, bar_y + 11], fill=(rgb[0], rgb[1], rgb[2], 235))
                text_col = (230, 235, 242, 220) if self.state.background == "dark" else (110, 95, 102, 220)
                draw.text((x_cursor + 12, bar_y), label, fill=text_col)
                x_cursor += 16 + len(label) * 6 + 10

        canvas.alpha_composite(layer)

    def _draw_procedural_pot(self, canvas: Image.Image):
        """Procedurally render a Japanese bonsai pot respecting state.theme."""
        pot_layer = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(pot_layer)

        mx0 = M + self.ax + 13
        my0 = M + self.ay + 24

        top_y = my0
        bot_y = my0 + 74
        rx_top = 188
        rx_bot = 162

        theme_low = (self.state.theme or "Tokoname").strip().lower()
        if theme_low == "dark":
            body_top = (58, 60, 68)
            foot_col = (34, 36, 42, 255)
            rim_hi = (78, 80, 90, 255)
            rim_mid = (52, 54, 62, 255)
        elif theme_low == "natural":
            body_top = (154, 126, 98)
            foot_col = (98, 78, 58, 255)
            rim_hi = (170, 142, 114, 255)
            rim_mid = (142, 116, 90, 255)
        elif theme_low == "tokoname":
            body_top = (128, 58, 42)
            foot_col = (75, 32, 22, 255)
            rim_hi = (142, 64, 46, 255)
            rim_mid = (120, 52, 36, 255)
        else:
            c = _lang_color(self.state.theme)
            body_top = (int(c[0] * 0.72), int(c[1] * 0.72), int(c[2] * 0.72))
            foot_col = (int(c[0] * 0.45), int(c[1] * 0.45), int(c[2] * 0.45), 255)
            rim_hi = (min(255, int(c[0] * 0.85)), min(255, int(c[1] * 0.85)), min(255, int(c[2] * 0.85)), 255)
            rim_mid = (body_top[0], body_top[1], body_top[2], 255)

        # 1. Sculpted Arched Feet (Kumokura cloud feet)
        draw.polygon([(mx0 - 150, bot_y), (mx0 - 105, bot_y), (mx0 - 110, bot_y + 26), (mx0 - 146, bot_y + 26)], fill=foot_col)
        draw.ellipse([mx0 - 148, bot_y + 18, mx0 - 108, bot_y + 27], fill=(foot_col[0] // 2, foot_col[1] // 2, foot_col[2] // 2, 255))
        draw.polygon([(mx0 + 105, bot_y), (mx0 + 150, bot_y), (mx0 + 146, bot_y + 26), (mx0 + 110, bot_y + 26)], fill=foot_col)
        draw.ellipse([mx0 + 108, bot_y + 18, mx0 + 148, bot_y + 27], fill=(foot_col[0] // 2, foot_col[1] // 2, foot_col[2] // 2, 255))

        # 2. Main Pot Body with subtle clay gradient shading
        for y_step in range(int(bot_y - top_y)):
            frac = y_step / float(bot_y - top_y)
            y = int(top_y + y_step)
            cur_rx = int(rx_top * (1.0 - frac) + rx_bot * frac)
            r = max(0, int(body_top[0] * (1.0 - 0.25 * frac)))
            g = max(0, int(body_top[1] * (1.0 - 0.30 * frac)))
            b = max(0, int(body_top[2] * (1.0 - 0.32 * frac)))
            draw.line([(mx0 - cur_rx, y), (mx0 + cur_rx, y)], fill=(r, g, b, 255), width=1)
            draw.line([(mx0 - cur_rx, y), (mx0 - cur_rx + 8, y)], fill=(int(r * 0.7), int(g * 0.7), int(b * 0.7), 255))
            draw.line([(mx0 + cur_rx - 8, y), (mx0 + cur_rx, y)], fill=(int(r * 0.8), int(g * 0.8), int(b * 0.8), 255))

        # Bottom rounded hull
        draw.ellipse([mx0 - rx_bot, bot_y - 12, mx0 + rx_bot, bot_y + 12], fill=foot_col)

        # 3. Outer Ceramic Rim & Lip
        draw.ellipse([mx0 - rx_top - 3, top_y - 16, mx0 + rx_top + 3, top_y + 16], fill=rim_hi)
        draw.ellipse([mx0 - rx_top, top_y - 14, mx0 + rx_top, top_y + 14], fill=rim_mid)
        draw.ellipse([mx0 - rx_top + 4, top_y - 12, mx0 + rx_top - 4, top_y + 12], fill=foot_col)

        canvas.alpha_composite(pot_layer)

    def _draw_procedural_tree(self, canvas: Image.Image, sway: float, sway_px: float):
        """Procedurally render a gnarled ancient Japanese bonsai trunk."""
        tree_layer = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tree_layer)

        mx0 = M + self.ax + 13
        my0 = M + self.ay + 24

        contrib = self.state.contrib
        if contrib < 50:
            trunk_w = 8
            max_h_reach = 0.4
        elif contrib < 300:
            trunk_w = 16
            max_h_reach = 0.7
        else:
            trunk_w = 28 + min(12, int((contrib - 300) / 100))
            max_h_reach = 1.0

        bark_main = (64, 46, 36, 255)
        bark_dark = (42, 30, 24, 255)
        bark_hi = (88, 64, 48, 255)

        # 1. Root flare (nebari - 根張り) anchoring into soil
        draw.ellipse([mx0 - trunk_w * 1.5, my0 - 10, mx0 + trunk_w * 1.5, my0 + 8], fill=bark_dark)
        draw.polygon([
            (mx0 - trunk_w * 1.3, my0 + 2),
            (mx0 - trunk_w * 0.7, my0 - 35),
            (mx0 + trunk_w * 0.7, my0 - 35),
            (mx0 + trunk_w * 1.3, my0 + 2)
        ], fill=bark_main)

        # 2. Main curved trunk segments (moyogi style - 模様木)
        trunk_pts = [
            (mx0, my0 - 15, trunk_w),
            (mx0 - 12, my0 - 80, trunk_w * 0.88),
            (mx0 - 4, my0 - 150, trunk_w * 0.76),
            (mx0 + 16, my0 - 210, trunk_w * 0.65),
            (mx0 + 10, my0 - 270, trunk_w * 0.52),
            (mx0 - 8, my0 - 330, trunk_w * 0.40),
            (mx0 - 2, my0 - 380, trunk_w * 0.30)
        ]

        for i in range(len(trunk_pts) - 1):
            if (i / float(len(trunk_pts))) > max_h_reach:
                break
            p1 = trunk_pts[i]
            p2 = trunk_pts[i + 1]
            h_frac = (my0 - p1[1]) / 400.0
            s1 = sway_px * h_frac
            s2 = sway_px * ((my0 - p2[1]) / 400.0)
            
            x1, y1, w1 = p1[0] + s1, p1[1], p1[2]
            x2, y2, w2 = p2[0] + s2, p2[1], p2[2]

            draw.polygon([
                (x1 - w1 * 0.5, y1),
                (x2 - w2 * 0.5, y2),
                (x2 + w2 * 0.5, y2),
                (x1 + w1 * 0.5, y1)
            ], fill=bark_main)
            draw.line([(x1 - w1 * 0.4, y1), (x2 - w2 * 0.4, y2)], fill=bark_dark, width=max(1, int(w1 * 0.2)))
            draw.line([(x1 + w1 * 0.2, y1), (x2 + w2 * 0.2, y2)], fill=bark_hi, width=max(1, int(w1 * 0.15)))

        # 3. Primary branches branching out to foliage clusters
        branches = [
            (2, mx0 - 160, my0 - 170, max(2, int(trunk_w * 0.35))),
            (3, mx0 + 170, my0 - 230, max(2, int(trunk_w * 0.32))),
            (4, mx0 - 120, my0 - 290, max(2, int(trunk_w * 0.26))),
            (5, mx0 + 110, my0 - 340, max(2, int(trunk_w * 0.22))),
            (6, mx0 - 40, my0 - 410, max(2, int(trunk_w * 0.18))),
            (6, mx0 + 50, my0 - 420, max(2, int(trunk_w * 0.18)))
        ]

        for b in branches:
            idx, tx, ty, bw = b
            if (idx / float(len(trunk_pts))) > max_h_reach:
                continue
            orig = trunk_pts[idx]
            h_frac = (my0 - orig[1]) / 400.0
            sx = orig[0] + sway_px * h_frac
            sy = orig[1]
            target_sway_x = tx + sway_px * ((my0 - ty) / 400.0)
            droop_y = self._droop_px(tx - M, ty - M)

            mid_x = (sx + target_sway_x) * 0.5 + (15 if tx > sx else -15)
            mid_y = (sy + ty) * 0.5 - 10 + droop_y * 0.45

            draw.line([(sx, sy), (mid_x, mid_y)], fill=bark_main, width=int(bw * 1.2))
            draw.line([(mid_x, mid_y), (target_sway_x, ty + droop_y)], fill=bark_main, width=int(bw))

        canvas.alpha_composite(tree_layer)

    def _draw_tree_trunk(self, canvas: Image.Image, sway: float, sway_px: float):
        """Draw trunk skeleton masked by contributions level (bi.png) with sway & droop."""
        if self._masked_tree is None:
            self._draw_procedural_tree(canvas, sway, sway_px)
            return

        canvas.alpha_composite(self._masked_tree, (int(M + sway_px * 0.4), M))

    def _draw_foliage(self, canvas: Image.Image, t_norm: float, sway: float, sway_px: float):
        """Draw blossoms (spring), leaves & cherries (summer), fall foliage (autumn), or snow (winter)."""
        grown = self._get_grown_points()

        foliage_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(foliage_img)

        season = self.state.season
        streak = self.state.streak
        inact = self.state.inactive
        density = min(1.0, 0.28 + (streak / 90.0) * 0.72)
        inact_drop = 0.85 if inact >= 12 else (0.50 if inact >= 8 else (0.20 if inact >= 3 else 0.0))
        density *= (1.0 - inact_drop)

        def _paste_sprites(sprites: List[Image.Image], count: int, step: int, y_offset: float = 0.0):
            n_sp = len(sprites)
            n_pts = len(grown)
            for i in range(count):
                p = grown[(i * step) % n_pts]
                sp = sprites[i % n_sp]
                droop = self._droop_px(p[0], p[1])
                bx = int(M + p[0] + sway_px * (1.0 - p[1] / 520.0) - sp.width * 0.5)
                by = int(M + p[1] + y_offset + droop - sp.height * 0.5)
                foliage_img.alpha_composite(sp, (bx, by))

        if season == "spring":
            n_fl = max(8, int(len(grown) * 0.72 * density))
            if self._fl_sprites:
                _paste_sprites(self._fl_sprites, n_fl, 5)
            else:
                for i in range(n_fl):
                    p = grown[(i * 5) % len(grown)]
                    droop = self._droop_px(p[0], p[1])
                    bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    by = M + p[1] + droop
                    r = 9.0 + (i % 5) * 1.8
                    petal_col = (195, 145, 130, 210) if inact >= 8 else (255, 192, 210, 225)
                    draw.ellipse([bx - r, by - r * 0.85, bx + r, by + r * 0.85], fill=petal_col)
                    draw.ellipse([bx - r * 0.65, by - r * 0.55, bx + r * 0.65, by + r * 0.55], fill=(255, 236, 244, 240))
                    draw.ellipse([bx - 2.0, by - 2.0, bx + 2.0, by + 2.0], fill=(225, 80, 115, 255))

        elif season == "summer":
            n_lf = max(10, int(len(grown) * 0.78 * density))
            if self._lf_summer:
                _paste_sprites(self._lf_summer, n_lf, 7)
            else:
                for i in range(n_lf):
                    p = grown[(i * 7) % len(grown)]
                    droop = self._droop_px(p[0], p[1])
                    bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    by = M + p[1] + droop
                    lw, lh = 13.5, 8.0
                    if inact >= 8:
                        c = (138, 108, 52, 220)
                    else:
                        c = (42, 112, 52, 230) if i % 3 != 0 else (68, 148, 72, 235)
                    draw.ellipse([bx - lw, by - lh, bx + lw, by + lh], fill=c)

            if inact < 6:
                # Morning dew sparkles & golden midsummer sunbeam glints on upper canopy
                for i in range(0, min(len(grown), 320), 14):
                    p = grown[i]
                    if p[1] > 320:
                        continue
                    droop = self._droop_px(p[0], p[1])
                    bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    by = M + p[1] + droop
                    if i % 28 == 0:
                        draw.ellipse([bx - 14, by - 14, bx + 14, by + 14], fill=(255, 232, 130, 26))
                    else:
                        draw.ellipse([bx - 2.0, by - 2.0, bx + 2.0, by + 2.0], fill=(235, 252, 248, 210))
                        draw.ellipse([bx - 0.9, by - 0.9, bx + 0.9, by + 0.9], fill=(255, 255, 255, 245))

        elif season == "autumn":
            n_lf = max(8, int(len(grown) * 0.70 * density))
            if self._lf_autumn:
                _paste_sprites(self._lf_autumn, n_lf, 7)
            else:
                pal = [(201, 42, 42, 230), (217, 72, 15, 230), (230, 119, 0, 235), (250, 176, 5, 240)]
                for i in range(n_lf):
                    p = grown[(i * 7) % len(grown)]
                    droop = self._droop_px(p[0], p[1])
                    bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    by = M + p[1] + droop
                    lw, lh = 13.0, 7.5
                    draw.ellipse([bx - lw, by - lh, bx + lw, by + lh], fill=pal[i % len(pal)])

        elif season == "winter" and self.state.snow:
            sx_off = int(M + sway_px * 0.4)
            if self._masked_snow is not None:
                foliage_img.alpha_composite(self._masked_snow, (sx_off, M))
            if self._masked_sn2 is not None:
                foliage_img.alpha_composite(self._masked_sn2, (sx_off, M))
            if self._masked_snow is None and self._masked_sn2 is None:
                for i in range(min(len(grown), 140)):
                    p = grown[(i * 6) % len(grown)]
                    droop = self._droop_px(p[0], p[1])
                    bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    by = M + p[1] + droop - 4
                    sr = 8.0 + (i % 4) * 2.5
                    draw.ellipse([bx - sr, by - sr * 0.5, bx + sr, by + sr * 0.5], fill=(235, 244, 255, 235))
                    draw.ellipse([bx - sr * 0.6, by - sr * 0.35, bx + sr * 0.6, by + sr * 0.35], fill=(255, 255, 255, 248))

        # Deterministic language-colored botanical blossom/dew highlights on canopy
        if self._top_langs and season != "winter":
            n_acc = min(36, max(9, len(grown) // 25))
            for i in range(n_acc):
                lang_rgb = self._top_langs[i % len(self._top_langs)][2]
                p = grown[(i * 19 + 3) % len(grown)]
                droop = self._droop_px(p[0], p[1])
                bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                by = M + p[1] + droop
                draw.ellipse([bx - 3.5, by - 3.5, bx + 3.5, by + 3.5], fill=(lang_rgb[0], lang_rgb[1], lang_rgb[2], 210))
                draw.ellipse([bx - 1.4, by - 1.4, bx + 1.4, by + 1.4], fill=(255, 255, 255, 220))

        canvas.alpha_composite(foliage_img)

    def _draw_particles(self, canvas: Image.Image, t_norm: float, sway_px: float = 0.0):
        """Draw drifting seasonal particles: snow from sky; petals & leaves strictly from tree branches."""
        part_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(part_img)
        season = self.state.season
        if season not in ("spring", "summer", "autumn", "winter"):
            return

        def R(seed):
            n = math.sin(seed * 12.9898) * 43758.5453
            return n - math.floor(n)

        gy_base = M + self.ph - 6
        inact = self.state.inactive
        inact_gust = (inact / 14.0) * 44.0

        if season == "winter" and self.state.snow:
            n_parts = 48
            for i in range(n_parts):
                u = R(i * 19.1 + 3)
                phase = (t_norm + i / float(n_parts)) % 1.0
                x_start = 60 + R(i * 17.3) * (self.pw - 40)
                y_start = 15 + R(i * 23.7) * 70
                gy = gy_base + (u - 0.5) * 16.0
                px = x_start + math.sin(phase * TAU * 1.5 + i) * 26.0 - (36.0 + inact_gust) * phase
                py = y_start + (gy - y_start) * phase
                fade = min(1.0, phase * 7.0 + 0.15) * min(1.0, (1.0 - phase) * 4.5)
                sr = 1.8 + (i % 3) * 0.9
                draw.ellipse([px - sr, py - sr, px + sr, py + sr], fill=(242, 248, 255, int(235 * fade)))
            canvas.alpha_composite(part_img)
            return

        # Spring petals and Autumn leaves MUST detach from grown canopy branches
        grown = self._get_grown_points()
        if not grown:
            return

        n_pts = len(grown)
        n_parts = 40
        for i in range(n_parts):
            u = R(i * 29.3 + 7)
            phase = (t_norm + u) % 1.0
            # Sample evenly across the whole grown canopy (left, center, right, upper, lower)
            pt = grown[int(((i + 0.5) / float(n_parts)) * n_pts) % n_pts]
            x_start = M + pt[0] + sway_px * (1.0 - pt[1] / 520.0)
            y_start = M + pt[1] + self._droop_px(pt[0], pt[1])
            gy = gy_base + (R(i * 41.9) - 0.5) * 16.0

            px = x_start + math.sin(phase * TAU * 2.0 + i) * 18.0 - (38.0 + inact_gust) * phase
            py = y_start + (gy - y_start) * phase
            fade = min(1.0, phase * 8.0 + 0.1) * min(1.0, (1.0 - phase) * 5.0)
            alpha = int(225 * fade)
            if alpha <= 2:
                continue

            rot = R(i * 13.7) * TAU + phase * TAU * 1.5
            ca, sa = math.cos(rot), math.sin(rot)

            if season == "spring":
                pr = 4.6 + (i % 3) * 0.8
                col = (205, 165, 140, alpha) if inact >= 8 else (255, 200, 218, alpha)
                pts_poly = [
                    (px + ca * pr, py + sa * pr),
                    (px - sa * pr * 0.55, py + ca * pr * 0.55),
                    (px - ca * pr * 0.9, py - sa * pr * 0.9),
                    (px + sa * pr * 0.55, py - ca * pr * 0.55),
                ]
                draw.polygon(pts_poly, fill=col)
            elif season == "summer":
                if i % 6 == 0:
                    # Occasional lush green leaf drifting down in the summer breeze
                    lr = 6.0 + (i % 3) * 1.0
                    pts_poly = [
                        (px + ca * lr, py + sa * lr),
                        (px - sa * lr * 0.48, py + ca * lr * 0.48),
                        (px - ca * lr, py - sa * lr),
                        (px + sa * lr * 0.48, py - ca * lr * 0.48),
                    ]
                    c_lf = (52, 132, 58, alpha) if i % 12 == 0 else (76, 156, 76, alpha)
                    draw.polygon(pts_poly, fill=c_lf)
                elif i % 6 == 3:
                    # Gentle early-summer Tsuyu mist raindrops
                    rx = x_start - phase * 26.0
                    ry = 40.0 + phase * (gy - 40.0)
                    r_alpha = int(135 * fade)
                    draw.line([(rx, ry - 7), (rx - 2, ry + 7)], fill=(145, 205, 245, r_alpha), width=1)
                elif self.state.background == "dark":
                    # Nocturnal summer fireflies (Hotaru) appear ONLY in night/dark background mode
                    fy = y_start + math.sin(phase * TAU * 3.0 + i * 1.7) * 20.0 - phase * 26.0
                    fx = x_start + math.cos(phase * TAU * 2.0 + i) * 32.0 - phase * 14.0
                    pulse = 0.5 + 0.5 * abs(math.sin(t_norm * TAU + i * 2.1))
                    f_alpha = int(210 * fade * pulse)
                    if f_alpha > 4:
                        r_glow = 6.5 + (i % 3) * 1.5
                        draw.ellipse([fx - r_glow, fy - r_glow, fx + r_glow, fy + r_glow],
                                     fill=(205, 255, 75, int(f_alpha * 0.45)))
                        draw.ellipse([fx - 2.2, fy - 2.2, fx + 2.2, fy + 2.2],
                                     fill=(255, 255, 230, f_alpha))
                else:
                    # Daytime sunlit pollen motes drifting softly in warm summer air
                    my = y_start + math.sin(phase * TAU * 2.0 + i * 1.7) * 14.0 - phase * 18.0
                    mx = x_start + math.cos(phase * TAU * 1.5 + i) * 22.0 - phase * 14.0
                    m_alpha = int(145 * fade)
                    if m_alpha > 4:
                        draw.ellipse([mx - 1.8, my - 1.8, mx + 1.8, my + 1.8], fill=(245, 210, 110, m_alpha))
            elif season == "autumn":
                cols = [(201, 42, 42), (217, 72, 15), (230, 119, 0), (250, 176, 5)]
                c = cols[i % len(cols)]
                lr = 6.2 + (i % 3) * 1.1
                pts_poly = [
                    (px + ca * lr, py + sa * lr),
                    (px - sa * lr * 0.48, py + ca * lr * 0.48),
                    (px - ca * lr, py - sa * lr),
                    (px + sa * lr * 0.48, py - ca * lr * 0.48),
                ]
                draw.polygon(pts_poly, fill=(c[0], c[1], c[2], alpha))

        canvas.alpha_composite(part_img)

    def _draw_mejiro_bird(
        self,
        draw: ImageDraw.ImageDraw,
        bx: float,
        by: float,
        scale: float = 1.0,
        direction: int = 1,
        wing_flap: Optional[float] = None,
        carry: Optional[str] = None,
    ):
        """Draw a Japanese Mejiro (white-eye) songbird perched or flying."""
        if not (-55 <= bx <= self.cw + 55 and -55 <= by <= self.ch + 55):
            return
        d = 1.0 if direction >= 0 else -1.0
        s = scale

        if wing_flap is None:
            draw.line([(bx - 2.2 * d * s, by + 3.4 * s), (bx - 3.4 * d * s, by + 7.8 * s)], fill=(36, 26, 18, 255), width=max(1, int(1.3 * s)))
            draw.line([(bx + 2.2 * d * s, by + 3.4 * s), (bx + 1.2 * d * s, by + 7.8 * s)], fill=(36, 26, 18, 255), width=max(1, int(1.3 * s)))

        # Tail feathers & moss-olive body with pale wingbar highlight
        draw.polygon(
            [(bx - 6 * d * s, by), (bx - 16.5 * d * s, by + 3.8 * s), (bx - 13.2 * d * s, by - 1.5 * s)],
            fill=(54, 88, 34, 255),
            outline=(30, 47, 20, 255),
        )
        draw.ellipse([bx - 8.6 * s, by - 5.6 * s, bx + 8.6 * s, by + 5.6 * s], fill=(118, 172, 62, 255), outline=(30, 47, 20, 255))
        draw.line([(bx - 4.5 * s, by - 1.8 * s), (bx + 4.2 * s, by - 1.6 * s)], fill=(198, 224, 140, 255), width=max(1, int(1.2 * s)))
        draw.ellipse([bx - 4.2 * s, by, bx + 6.4 * s, by + 4.8 * s], fill=(248, 242, 218, 255))
        draw.ellipse([bx + 2.2 * d * s - 3.0 * s, by - 0.8 * s, bx + 2.2 * d * s + 5.2 * s, by + 3.2 * s], fill=(250, 222, 72, 255))

        # Head, white eye-ring, pupil & beak
        hx = bx + 6.2 * d * s
        hy = by - 3.9 * s
        draw.ellipse([hx - 4.4 * s, hy - 4.4 * s, hx + 4.4 * s, hy + 4.4 * s], fill=(130, 184, 70, 255), outline=(30, 47, 20, 255))
        ex = hx + 1.3 * d * s
        ey = hy - 0.4 * s
        draw.ellipse([ex - 2.0 * s, ey - 2.0 * s, ex + 2.0 * s, ey + 2.0 * s], fill=(255, 255, 255, 255))
        draw.ellipse([ex - 1.05 * s, ey - 1.05 * s, ex + 1.05 * s, ey + 1.05 * s], fill=(20, 16, 14, 255))
        draw.polygon(
            [(hx + 3.9 * d * s, hy - 0.8 * s), (hx + 7.8 * d * s, hy + 0.4 * s), (hx + 3.9 * d * s, hy + 1.3 * s)],
            fill=(42, 36, 32, 255),
        )
        if carry == "twig":
            draw.line([(hx + 5.2 * d * s, hy + 0.4 * s), (hx + 13.5 * d * s, hy - 1.6 * s)], fill=(110, 75, 43, 255), width=2)
        elif carry == "food":
            draw.ellipse([hx + 6.2 * d * s - 1.8 * s, hy - 1.1 * s, hx + 6.2 * d * s + 1.8 * s, hy + 2.5 * s], fill=(229, 72, 77, 255))

        if wing_flap is not None:
            wy = math.sin(wing_flap) * 13.2 * s
            draw.polygon(
                [(bx - 2 * d * s, by - 1 * s), (bx - 6 * d * s, by + wy), (bx - 12.2 * d * s, by + wy * 0.9), (bx + 2.2 * d * s, by)],
                fill=(99, 148, 52, 255),
                outline=(30, 47, 20, 255),
            )

    def _draw_bird_nest(self, draw: ImageDraw.ImageDraw, nx: float, ny: float, stage: int, t_norm: float):
        """Draw woven twig-and-moss cup nest (stage: 5=May eggs, 6=June chicks, 7+=July fledged)."""
        if not (25 <= nx <= self.cw - 25 and 25 <= ny <= self.ch - 25):
            return
        ns = 1.22
        draw.ellipse([nx - 18 * ns, ny + 2 * ns, nx + 18 * ns, ny + 12 * ns], fill=(20, 12, 6, 84))
        draw.ellipse([nx - 15 * ns, ny - 8 * ns, nx + 15 * ns, ny + 4 * ns], fill=(59, 37, 20, 255))

        if stage == 5:
            for idx, ex in enumerate((-5, 0, 5)):
                col = (232, 239, 242, 255) if idx % 2 == 0 else (242, 236, 225, 255)
                draw.ellipse([nx + (ex - 3.2) * ns, ny - 7 * ns, nx + (ex + 3.2) * ns, ny + 1 * ns], fill=col)
        elif stage == 6:
            for idx, cx in enumerate((-6, 0, 6)):
                chirp = abs(math.sin(t_norm * TAU * 4.0 + idx * 1.4)) * 2.4
                draw.ellipse([nx + (cx - 4.2) * ns, ny - (8 + chirp * 0.4) * ns, nx + (cx + 4.2) * ns, ny - chirp * 0.4 * ns], fill=(137, 173, 84, 255))
                draw.ellipse([nx + (cx - 2.6) * ns, ny - (7.5 + chirp * 0.4) * ns, nx + (cx + 2.6) * ns, ny - (2 + chirp * 0.4) * ns], fill=(246, 233, 178, 255))
                draw.polygon([(nx + (cx - 1.6) * ns, ny - (7 + chirp) * ns), (nx + cx * ns, ny - (10.8 + chirp) * ns), (nx + (cx + 1.6) * ns, ny - (7 + chirp) * ns)], fill=(245, 159, 42, 255))

        draw.chord([nx - 17 * ns, ny - 11 * ns, nx + 17 * ns, ny + 11 * ns], start=0, end=180, fill=(110, 73, 41, 255), outline=(61, 38, 18, 255))
        draw.ellipse([nx - 13 * ns, ny - 1 * ns, nx - 4 * ns, ny + 3 * ns], fill=(86, 125, 56, 255))
        draw.ellipse([nx + 3 * ns, ny, nx + 13 * ns, ny + 4 * ns], fill=(86, 125, 56, 255))

    @staticmethod
    def _bird_perch_hop(u: float, p_a: Tuple[float, float], p_b: Tuple[float, float], t_norm: float, mid_ax: float, arc_h: float = 32.0):
        """Seamless 1-periodic branch-to-branch hop between two distinct perches."""
        u = u % 1.0
        ax_p, ay_p = p_a
        bx_p, by_p = p_b
        wing_t = t_norm * TAU * 12.0
        if u < 0.30:
            bob = math.sin((u / 0.30) * TAU) * 1.4
            d = (1 if bx_p >= ax_p else -1) if u > 0.22 else (1 if ax_p < mid_ax else -1)
            return ax_p, ay_p + bob, d, None
        if u < 0.46:
            q = (u - 0.30) / 0.16
            s = 0.5 - 0.5 * math.cos(math.pi * q)
            return (
                ax_p + (bx_p - ax_p) * s,
                ay_p + (by_p - ay_p) * s - math.sin(math.pi * q) * arc_h,
                1 if bx_p >= ax_p else -1,
                (wing_t + q * TAU * 3.0) if q < 0.92 else None,
            )
        if u < 0.78:
            bob = math.sin(((u - 0.46) / 0.32) * TAU) * 1.4
            d = (1 if ax_p >= bx_p else -1) if u > 0.68 else (1 if bx_p < mid_ax else -1)
            return bx_p, by_p + bob, d, None
        if u < 0.94:
            q = (u - 0.78) / 0.16
            s = 0.5 - 0.5 * math.cos(math.pi * q)
            return (
                bx_p + (ax_p - bx_p) * s,
                by_p + (ay_p - by_p) * s - math.sin(math.pi * q) * (arc_h * 0.9),
                1 if ax_p >= bx_p else -1,
                (wing_t + q * TAU * 3.0) if q < 0.92 else None,
            )
        bob3 = math.sin(((u - 0.94) / 0.06) * math.pi) * 0.8
        return ax_p, ay_p + bob3, (1 if ax_p < mid_ax else -1), None

    @staticmethod
    def _bird_visit_loop(
        u: float,
        entry: Tuple[float, float],
        perch: Tuple[float, float],
        exit_pt: Tuple[float, float],
        t_norm: float,
        carry_in: Optional[str] = None,
    ):
        """Seamless 1-periodic flight: enter -> land on branch -> rest -> take off in new direction."""
        wing_t = t_norm * TAU * 10.0
        if u < 0.34:
            q = u / 0.34
            s = 1.0 - (1.0 - q) ** 2.1
            cx, cy = (entry[0] + perch[0]) * 0.5, min(entry[1], perch[1]) - 38.0
            inv = 1.0 - s
            bx = inv * inv * entry[0] + 2.0 * inv * s * cx + s * s * perch[0]
            by = inv * inv * entry[1] + 2.0 * inv * s * cy + s * s * perch[1]
            return bx, by, (1 if perch[0] >= entry[0] else -1), (wing_t if q < 0.94 else None), carry_in
        if u < 0.62:
            bob = math.sin(((u - 0.34) / 0.28) * TAU) * 1.4
            d = (1 if perch[0] >= entry[0] else -1) if u < 0.48 else (1 if exit_pt[0] >= perch[0] else -1)
            return perch[0], perch[1] + bob, d, None, None
        if u < 0.95:
            q = (u - 0.62) / 0.33
            s = q ** 1.65
            cx, cy = (perch[0] + exit_pt[0]) * 0.5, min(perch[1], exit_pt[1]) - 46.0
            inv = 1.0 - s
            bx = inv * inv * perch[0] + 2.0 * inv * s * cx + s * s * exit_pt[0]
            by = inv * inv * perch[1] + 2.0 * inv * s * cy + s * s * exit_pt[1]
            return bx, by, (1 if exit_pt[0] >= perch[0] else -1), wing_t, None
        return None

    def _draw_seasonal_visitors(self, canvas: Image.Image, t_norm: float, sway_px: float):
        """Draw spring blossom pollinator butterfly and summer Mejiro bird family lifecycle."""
        vis_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(vis_img)
        grown = self._get_grown_points()

        # 1. Summer: Woven nest + Mejiro family (May: pair/eggs; June: chicks/feeding; July+: 6 birds across branches & directions)
        if self.state.season == "summer" and self.state.streak >= 5 and self.state.inactive < 6 and grown:
            cur_month = datetime.now().month
            stage = cur_month if cur_month in (5, 6) else 7

            def to_canvas(pt: Tuple[float, float], y_off: float = -10.0) -> Tuple[float, float]:
                return (
                    M + pt[0] + sway_px * (1.0 - pt[1] / 520.0),
                    M + pt[1] + self._droop_px(pt[0], pt[1]) + y_off,
                )

            nest_cands = [p for p in grown if self.ax + 10 < p[0] < self.ax + 115 and 210 < p[1] < 305]
            if not nest_cands:
                nest_cands = [p for p in grown if 180 < p[1] < self.ay - 150]
            nest_pt = nest_cands[len(nest_cands) // 3] if nest_cands else grown[0]
            nx, ny = to_canvas(nest_pt, -5.0)
            self._draw_bird_nest(draw, nx, ny, stage, t_norm)

            zones = [
                [p for p in grown if p[0] < self.ax - 210 and 300 < p[1] < 410],
                [p for p in grown if self.ax - 210 <= p[0] < self.ax - 65 and 165 < p[1] < 245],
                [p for p in grown if self.ax - 65 <= p[0] <= self.ax + 65 and 60 < p[1] < 145],
                [p for p in grown if self.ax + 20 <= p[0] <= self.ax + 130 and 205 < p[1] < 290],
                [p for p in grown if self.ax + 145 < p[0] <= self.ax + 290 and 145 < p[1] < 235],
                [p for p in grown if p[0] > self.ax + 250 and 290 < p[1] < 405],
            ]
            perch_pts = [sorted(z, key=lambda p: p[1])[0] for z in zones if z]
            if not perch_pts:
                perch_pts = [nest_pt]
            perches = [to_canvas(p, -10.0) for p in perch_pts]
            mid_ax = M + self.ax

            def gp(i: int) -> Tuple[float, float]:
                return perches[i % len(perches)]

            if stage == 5:
                bx, by, d, fl = self._bird_perch_hop(t_norm, (nx - 24, ny - 3), gp(min(1, len(perches) - 1)), t_norm, mid_ax, 28.0)
                self._draw_mejiro_bird(draw, bx, by, scale=1.62, direction=d, wing_flap=fl)
                vis = self._bird_visit_loop((t_norm + 0.15) % 1.0, (self.cw + 75.0, 125.0), (nx + 24, ny - 3), (-75.0, 75.0), t_norm, "twig")
                if vis:
                    self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.58, direction=vis[2], wing_flap=vis[3], carry=vis[4])
            elif stage == 6:
                bx, by, d, fl = self._bird_perch_hop(t_norm, (nx - 24, ny - 4), gp(min(2, len(perches) - 1)), t_norm, mid_ax, 34.0)
                self._draw_mejiro_bird(draw, bx, by, scale=1.64, direction=d, wing_flap=fl)
                vis = self._bird_visit_loop((t_norm + 0.25) % 1.0, (-75.0, 285.0), (nx + 24, ny - 4), (self.cw + 75.0, 70.0), t_norm, "food")
                if vis:
                    self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.60, direction=vis[2], wing_flap=vis[3], carry=vis[4])
            else:
                n_fam = 6 if self.state.streak >= 35 else (4 if self.state.streak >= 15 else 2)
                if n_fam >= 1:
                    bx, by, d, fl = self._bird_perch_hop(t_norm, gp(0), gp(1), t_norm, mid_ax, 32.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.64, direction=d, wing_flap=fl)
                if n_fam >= 2:
                    vis = self._bird_visit_loop((t_norm + 0.18) % 1.0, (-75.0, 205.0), gp(4), (self.cw + 75.0, 65.0), t_norm)
                    if vis:
                        self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.58, direction=vis[2], wing_flap=vis[3])
                if n_fam >= 3:
                    bx, by, d, fl = self._bird_perch_hop((t_norm + 0.50) % 1.0, gp(2), gp(4), t_norm, mid_ax, 36.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.54, direction=d, wing_flap=fl)
                if n_fam >= 4:
                    vis = self._bird_visit_loop((t_norm + 0.62) % 1.0, (self.cw + 75.0, 85.0), gp(0), (-75.0, 355.0), t_norm)
                    if vis:
                        self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.44, direction=vis[2], wing_flap=vis[3])
                if n_fam >= 5:
                    bx, by, d, fl = self._bird_perch_hop((t_norm + 0.28) % 1.0, gp(5), gp(3), t_norm, mid_ax, 34.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.48, direction=d, wing_flap=fl)
                if n_fam >= 6:
                    a5 = t_norm * TAU
                    fx5 = mid_ax + math.sin(a5) * min(365.0, self.cw * 0.35)
                    fy5 = 150.0 + math.sin(2.0 * a5) * 76.0 - math.cos(a5) * 32.0
                    d5 = 1 if math.cos(a5) >= 0 else -1
                    self._draw_mejiro_bird(draw, fx5, fy5, scale=1.40, direction=d5, wing_flap=t_norm * TAU * 10.0)

        # 2. Spring: Pollinator Swallowtail Butterfly hovering among blooming cherry blossoms
        if self.state.season == "spring" and self.state.streak >= 10 and self.state.inactive < 6:
            ba = t_norm * TAU
            bfx = M + self.ax + math.sin(ba) * min(235.0, self.cw * 0.24)
            bfy = M + 135.0 + math.sin(ba * 2.0) * 44.0
            flap = 0.25 + 0.75 * abs(math.cos(t_norm * TAU * 8.0))
            if 20 <= bfx <= self.cw - 20 and 20 <= bfy <= self.ch - 20:
                for side in (-1, 1):
                    wx = side * flap * 13.5
                    draw.polygon(
                        [(bfx, bfy), (bfx + wx, bfy - 11), (bfx + wx * 1.08, bfy + 2), (bfx + wx * 0.45, bfy + 7)],
                        fill=(255, 168, 42, 240),
                        outline=(44, 22, 10, 230),
                    )
                    draw.ellipse([bfx + wx * 0.55 - 1.8, bfy - 5.2, bfx + wx * 0.55 + 1.8, bfy - 1.6], fill=(255, 244, 185, 230))
                draw.ellipse([bfx - 1.6, bfy - 4.8, bfx + 1.6, bfy + 4.8], fill=(43, 29, 20, 255))

        canvas.alpha_composite(vis_img)

    def _draw_festive_lights(self, canvas: Image.Image, t_norm: float, sway: float, sway_px: float):
        """Draw fairy lights with harmonic twinkle and specular rim reflections."""
        light_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(light_img)

        now = t_norm * TAU
        for i, p in enumerate(self.lights):
            b = 0.72 + 0.28 * math.sin(now * p["spd"] + p["ph"])
            droop = self._droop_px(p["x"], p["y"])
            lx = M + p["x"] + sway_px * (1.0 - p["y"] / 520.0)
            ly = M + p["y"] + droop
            c = p["c"]

            # Outer and inner radiant glow
            r_outer = 12.0 * b
            r_inner = 6.5 * b
            draw.ellipse([lx - r_outer, ly - r_outer, lx + r_outer, ly + r_outer], fill=(c[0], c[1], c[2], int(55 * b)))
            draw.ellipse([lx - r_inner, ly - r_inner, lx + r_inner, ly + r_inner], fill=(c[0], c[1], c[2], int(145 * b)))
            # Colored jewel and bright filament center
            draw.ellipse([lx - 3.0, ly - 3.0, lx + 3.0, ly + 3.0], fill=(c[0], c[1], c[2], 255))
            draw.ellipse([lx - 1.6, ly - 1.6, lx + 1.6, ly + 1.6], fill=(255, 255, 255, int(245 * b)))

            # Specular pot rim reflection
            dx_rim = (lx - 545.0) / 185.0
            if ly > 350 and abs(dx_rim) < 0.96:
                y_rim = 606.0 + math.sqrt(max(0.0, 1.0 - dx_rim * dx_rim)) * 15.2
                dist_y = y_rim - ly
                if 15 < dist_y < 250:
                    ref_alpha = max(0.0, (1.0 - dist_y / 250.0)) * 0.24 * b
                    rx_w = 9.0 + 4.0 * b
                    rx_h = 2.4 + 1.0 * b
                    draw.ellipse([lx - rx_w, y_rim - rx_h, lx + rx_w, y_rim + rx_h],
                                 fill=(c[0], c[1], c[2], int(ref_alpha * 255)))

        canvas.alpha_composite(light_img)
