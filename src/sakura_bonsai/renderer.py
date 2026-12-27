"""
Procedural Renderer for Sakura Bonsai.
Renders high-fidelity bonsai frames with seasonal foliage, particle physics,
antique weathered Tokoname pot, contact shadows, wabi-sabi creeping moss,
and dynamic festive lights.
"""

import math
from datetime import datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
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
        m_now = datetime.now().month
        base_sp = {11: 0.62, 12: 0.90, 1: 0.94, 2: 0.72}.get(m_now, 0.88)
        streak_snow_mod = 0.45 if self.state.contrib < 10 else (0.62 + 0.38 * min(1.0, self.state.streak / 80.0))
        self._winter_sp = min(1.0, base_sp * streak_snow_mod) if (self.state.season == "winter" and self.state.snow) else 0.0
        branch_sp = min(1.0, self._winter_sp * (1.0 + (self.state.inactive / 14.0) * 0.28)) if self._winter_sp > 0.0 else 0.0
        self._masked_snow = self._apply_droop_warp(self._apply_growth_mask(self.assets.get_image("snow"), snow_progress=branch_sp))
        self._masked_sn2 = self._apply_droop_warp(self._apply_growth_mask(self.assets.get_image("sn2"), snow_progress=branch_sp))

        # Precompute light positions if festive is active
        self._init_festive_lights()

    def _resolve_top_languages(self) -> List[Tuple[str, float, Tuple[int, int, int]]]:
        """Return top 3 languages sorted deterministically by percentage descending."""
        langs = getattr(self.state, "languages", None) or {}
        ordered = sorted(langs.items(), key=lambda kv: (-float(kv[1]), kv[0]))[:3]
        return [(name, float(pct), _lang_color(name)) for name, pct in ordered if float(pct) > 0]

    def _droop_px(self, x: float, y: float) -> float:
        """Compute downward branch droop in pixels smoothly from inactivity (1..14 days)."""
        inact = self.state.inactive
        if inact <= 1:
            return 0.0
        dist_x = abs(x - self.ax) / 480.0
        height_w = max(0.1, 1.0 - max(0.0, y - 60.0) / 520.0)
        return dist_x * (0.45 + 0.55 * height_w) * min(1.0, (inact - 1.0) / 13.0) * 28.0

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

    def _apply_droop_warp(self, img: Optional[Image.Image]) -> Optional[Image.Image]:
        """Apply smooth progressive downward branch sag on outer canopy wings (1..14 days inactive)."""
        if img is None or self.state.inactive <= 1:
            return img

        arr = np.array(img)
        h, w, _ = arr.shape
        xs = np.arange(w, dtype=np.float32)
        droop_factor = min(1.0, (self.state.inactive - 1.0) / 13.0)
        # No sag at trunk center (|x - ax| <= 75), smooth increase toward outer wings
        wing = np.clip((np.abs(xs - float(self.ax)) - 75.0) / 400.0, 0.0, 1.0)
        dy_col = np.round((wing ** 1.3) * droop_factor * 20.0).astype(np.int32)

        out = np.zeros_like(arr)
        ys = np.arange(h, dtype=np.int32)[:, None]
        src_y = ys - dy_col[None, :]
        valid = (src_y >= 0) & (src_y < h)
        # Keep pot-rim/root base anchored below y=490
        valid &= (ys < 490) | (dy_col[None, :] == 0)
        safe_y = np.clip(src_y, 0, h - 1)
        out[ys, np.arange(w)[None, :]] = np.where(
            valid[:, :, None], arr[safe_y, np.arange(w)[None, :]], arr[ys, np.arange(w)[None, :]]
        )
        return Image.fromarray(out, mode="RGBA")

    def _build_masked_tree(self) -> Optional[Image.Image]:
        """Build contribution-grown trunk image with optional inactivity droop warp."""
        tree_img = self._apply_growth_mask(self.assets.get_image("tree"))
        return self._apply_droop_warp(tree_img)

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

        holiday_lit = max(
            self.state.streak,
            self.state.longest_streak,
            min(64, max(36, self.state.contrib // 4)) if self.state.contrib >= 10 else 0,
        )
        k_max = min(200, len(grown), self.state.contrib, holiday_lit)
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

        # 0b. Sculpted winter snowbanks underneath pot contact shadow & visitors
        if self.state.season == "winter" and self.state.snow:
            self._draw_winter_ground_snow(canvas)

        # 1. Ground Contact Shadow
        self._draw_contact_shadow(canvas)

        # 2. Themed Bonsai Pot (Tokoname, Natural, Dark, or Language Glaze)
        if self._themed_pot is not None:
            canvas.alpha_composite(self._themed_pot, (M, M))
        else:
            self._draw_procedural_pot(canvas)

        # 3. Seasonal Soil & Fallen Detritus
        self._draw_soil_season(canvas, t_norm)

        # 4. Ancient Wabi-Sabi Creeping Moss over Rim
        self._draw_moss_creep(canvas)

        # 4b. Ground Collection Layer (fallen petals/blossoms, summer leaves, autumn leaf drifts, foreground snow wisps)
        self._draw_ground_season(canvas)

        # 5. Crisp Static Tree Trunk (zero subpixel blur so bark, branches & GIF compression stay razor-sharp)
        dur_ms = max(20, int(round(1000.0 / max(1, self.state.fps) / 10.0)) * 10)
        gif_dur_s = (self.state.frames * dur_ms) / 1000.0
        fall_cycles = max(1, int(round(gif_dur_s / 7.5)))
        sway = 0.0
        sway_px = 0.0
        self._draw_tree_trunk(canvas, sway, sway_px)

        # 6. Seasonal Foliage (Blossoms / Leaves / Snow Mounds)
        self._draw_foliage(canvas, t_norm, sway, sway_px)

        # 7. Dynamic Falling Particles (Petals / Leaves / Snowflakes / Summer Fireflies)
        self._draw_particles(canvas, (t_norm * fall_cycles) % 1.0, sway_px)

        # 7b. Ecological & Festive Visitors (Spring butterfly; Summer Yamagara family; Winter Santa, elves & Grinch)
        if (self.state.season in ("spring", "summer") and self.state.inactive < 6) or (
            self.state.season == "winter"
        ):
            self._draw_seasonal_visitors(canvas, t_norm, sway_px)

        # 8. Festive Fairy Lights & Rim Reflections
        if self.state.festive and self.lights:
            self._draw_festive_lights(canvas, t_norm, sway, sway_px)

        # Apply background styling if requested
        if self.state.background == "dark":
            bg = Image.new("RGBA", (self.cw, self.ch), (13, 17, 23, 255))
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

    def _draw_soil_season(self, canvas: Image.Image, t_norm: float, spring_month: Optional[int] = None):
        """Draw interior pot soil clipped to ellipse (545, 606, 188, 15.5)."""
        soil = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(soil)
        mx0, my0 = M + self.ax + 13, M + self.ay + 24
        inact = self.state.inactive

        if self.state.season == "spring":
            spr_m = spring_month if spring_month in (2, 3, 4) else (datetime.now().month if datetime.now().month in (2, 3, 4) else 3)
            # Rich dewy emerald moss dappled with fallen cherry petals; Feb adds melting snow & snowdrops
            draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(36, 78, 38, 190))
            if spr_m == 2 and inact < 3:
                draw.ellipse([mx0 - 156, my0 - 4.5, mx0 - 68, my0 + 8.5], fill=(240, 248, 255, 200))
                draw.ellipse([mx0 + 80, my0 - 4.8, mx0 + 156, my0 + 6.8], fill=(240, 248, 255, 200))
                draw.ellipse([mx0 - 142, my0 - 2.7, mx0 - 86, my0 + 5.7], fill=(255, 255, 255, 225))
                draw.ellipse([mx0 + 96, my0 - 3.0, mx0 + 144, my0 + 4.6], fill=(255, 255, 255, 225))
                for sx in (-86, -42, 58, 96):
                    sy = my0 + (5 if sx < 0 else 4)
                    draw.line([(mx0 + sx, sy), (mx0 + sx + 1, sy - 6), (mx0 + sx + 4, sy - 7)], fill=(61, 122, 62, 235), width=2)
                    draw.ellipse([mx0 + sx + 2.3, sy - 8.5, mx0 + sx + 6.7, sy - 2.0], fill=(248, 251, 255, 245))
            n_soil_p = 14 if spr_m == 2 else (38 if spr_m == 4 else 28)
            for i in range(n_soil_p):
                ang = (i * 2.39996)
                rad = math.sqrt((i + 1) / float(n_soil_p + 1))
                px = mx0 + math.cos(ang) * rad * 165
                py = my0 + math.sin(ang) * rad * 11.5
                draw.ellipse([px - 4, py - 2.5, px + 4, py + 2.5], fill=(255, 206, 220, 215))
        elif self.state.season == "summer":
            k1 = min(1.0, max(0.0, inact / 6.0))
            k2 = min(1.0, max(0.0, (inact - 6.0) / 8.0))
            r_s = int((38 + (125 - 38) * k1) + (165 - 125) * k2)
            g_s = int((86 + (115 - 86) * k1) + (135 - 115) * k2)
            b_s = int((42 + (55 - 42) * k1) + (78 - 55) * k2)
            draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(r_s, g_s, b_s, int(210 + 20 * k2)))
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
            # Natural winter moss/soil base matching Live Demo; snow cushions sit above root base in _draw_foliage
            if inact >= 8:
                draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(42, 46, 36, 215))
            else:
                draw.ellipse([mx0 - 188, my0 - 15.5, mx0 + 188, my0 + 15.5], fill=(32, 66, 34, 200))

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

        pal_lush = [(18, 38, 22), (24, 58, 32), (34, 78, 44), (44, 98, 56), (58, 122, 68)]
        pal_mid = [(26, 42, 24), (38, 58, 32), (54, 75, 40), (72, 92, 48), (94, 115, 60)]
        pal_dry = [(45, 40, 25), (68, 58, 36), (95, 80, 48), (125, 105, 62), (148, 125, 75)]
        km1 = min(1.0, max(0.0, inact / 6.0))
        km2 = min(1.0, max(0.0, (inact - 6.0) / 8.0))
        pal_moss = [
            (
                int((c0[0] + (c1[0] - c0[0]) * km1) + (c2[0] - c1[0]) * km2),
                int((c0[1] + (c1[1] - c0[1]) * km1) + (c2[1] - c1[1]) * km2),
                int((c0[2] + (c1[2] - c0[2]) * km1) + (c2[2] - c1[2]) * km2),
            )
            for c0, c1, c2 in zip(pal_lush, pal_mid, pal_dry)
        ]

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

    def _draw_winter_ground_snow(self, canvas: Image.Image):
        """Draw clean sculpted winter ground snow cushions avoiding hard-cut transparent GIF fringes."""
        snow_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(snow_img)
        gcx = M + self.ax + 14.0
        gy = M + self.ph - 6.0
        sc_x = min(1.0, self.cw / 1080.0)
        if self.state.background == "transparent":
            # Clean high-alpha snow cushions tucked smoothly around pot feet and gift landing spots
            drifts = [
                (gcx - 175.0 * sc_x, gy + 5.0, 92.0 * sc_x, 10.5),
                (gcx + 178.0 * sc_x, gy + 5.0, 88.0 * sc_x, 10.5),
                (gcx - 4.0, gy + 8.0, 170.0 * sc_x, 10.0),
            ]
            for mx, my, rx, ry in drifts:
                draw.ellipse([mx - rx, my - ry * 0.72, mx + rx, my + ry], fill=(224, 236, 250, 215))
                draw.ellipse([mx - rx * 0.86, my - ry * 0.85, mx + rx * 0.86, my + ry * 0.55], fill=(248, 252, 255, 242))
        else:
            mounds = [
                (gcx, gy + 6.0, 365.0 * sc_x, 25.0, 215),
                (gcx - 210.0 * sc_x, gy + 4.0, 155.0 * sc_x, 19.0, 195),
                (gcx + 210.0 * sc_x, gy + 4.0, 155.0 * sc_x, 19.0, 195),
                (gcx - 5.0, gy + 11.0, 220.0 * sc_x, 17.0, 225),
            ]
            for mx, my, rx, ry, max_a in mounds:
                draw.ellipse([mx - rx, my - ry, mx + rx, my + ry], fill=(226, 238, 252, int(max_a * 0.72)))
                draw.ellipse([mx - rx * 0.65, my - ry * 0.65, mx + rx * 0.65, my + ry * 0.65], fill=(248, 252, 255, max_a))
            snow_img = snow_img.filter(ImageFilter.GaussianBlur(radius=14))
        canvas.alpha_composite(snow_img)

    def _draw_ground_season(self, canvas: Image.Image, spring_month: Optional[int] = None):
        """Collect fallen sakura petals/blossoms, snowdrops, summer leaves, autumn leaf drifts & snow wisps on the ground."""
        if self.state.contrib < 10 and self.state.season != "winter":
            return
        g_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(g_img)
        season = self.state.season
        inact = self.state.inactive
        spr_m = spring_month if spring_month in (2, 3, 4) else (datetime.now().month if datetime.now().month in (2, 3, 4) else 3)
        gcx = M + self.ax + 14.0
        gy = M + self.ph - 6.0
        spread_x = min(365.0, self.cw * 0.34)
        pot_half = min(202.0, self.pw * 0.21)
        cf = min(1.0, max(0.42, self.state.contrib / 600.0))

        def R(seed: float) -> float:
            n = math.sin(seed * 12.9898) * 43758.5453
            return n - math.floor(n)

        items = []
        if season == "spring":
            mult_spr = 0.60 if spr_m == 2 else (1.32 if spr_m == 4 else 1.0)
            count = int((110 + (70 if self.state.streak >= 40 else 0) + (50 if inact >= 4 else 0)) * cf * mult_spr)
            if spr_m == 2:
                for si in range(10):
                    ang = R(si * 43.1 + 2.3) * TAU
                    sd = 0.2 + 0.7 * R(si * 17.7)
                    dx = math.cos(ang) * sd * (spread_x * 0.85)
                    py = gy + 9.0 + math.sin(ang) * sd * 21.0
                    if abs(dx) <= pot_half and py < gy:
                        py = gy + 2.0 + R(si * 5.1) * 15.0
                    items.append((py, gcx + dx, 5.0 + R(si * 7.9) * 5.0, 0.0, 0, 145, "snow"))
                for fi in range(9):
                    ang = R(fi * 29.7 + 1.1) * TAU
                    fd = 0.45 + 0.5 * R(fi * 11.3)
                    dx = math.cos(ang) * fd * (spread_x * 0.78)
                    py = gy + 7.0 + math.sin(ang) * fd * 19.0
                    if abs(dx) <= pot_half and py < gy:
                        py = gy + 2.0 + R(fi * 8.9) * 16.0
                    items.append((py, gcx + dx, 6.5 + R(fi * 13.3) * 2.5, 0.0, fi % 2, 240, "snowdrop"))
            for i in range(count):
                ang = R(i * 19.1 + 1.3) * TAU
                dd = R(i * 31.7 + 2.1) ** 0.72
                dx = math.cos(ang) * dd * spread_x
                py = gy + 8.0 + math.sin(ang) * dd * 26.0
                if abs(dx) <= pot_half and py < gy - 1.0:
                    py = gy + 1.5 + R(i * 7.3) * 20.0
                items.append((py, gcx + dx, 6.5 + R(i * 11.9) * 5.0, R(i * 23.3) * TAU, i % 5, int((155 + 90 * (1.0 - dd * 0.45))), "blossom" if R(i * 13.1) < 0.28 else "petal"))
        elif season == "summer":
            count = int((55 + (55 if inact >= 4 else 0)) * cf)
            for i in range(count):
                ang = R(i * 27.3 + 4.1) * TAU
                dd = R(i * 17.9 + 5.3) ** 0.75
                dx = math.cos(ang) * dd * (spread_x * 0.90)
                py = gy + 8.0 + math.sin(ang) * dd * 24.0
                if abs(dx) <= pot_half and py < gy - 1.0:
                    py = gy + 1.5 + R(i * 9.7) * 18.0
                items.append((py, gcx + dx, 7.5 + R(i * 15.1) * 5.0, R(i * 33.1) * TAU, i % 4, int(150 + 85 * (1.0 - dd * 0.4)), False))
        elif season == "autumn":
            count = int((160 + (90 if self.state.streak >= 40 else 0) + (70 if inact >= 4 else 0)) * cf)
            for i in range(count):
                ang = R(i * 21.7 + 3.7) * TAU
                dd = R(i * 37.1 + 6.9) ** 0.70
                dx = math.cos(ang) * dd * (spread_x * 1.03)
                py = gy + 8.0 + math.sin(ang) * dd * 27.0
                if abs(dx) <= pot_half and py < gy - 1.0:
                    py = gy + 1.5 + R(i * 5.9) * 21.0
                items.append((py, gcx + dx, 8.0 + R(i * 13.7) * 6.0, R(i * 29.9) * TAU, i % 5, int(165 + 85 * (1.0 - dd * 0.4)), False))
        elif season == "winter" and self.state.snow:
            n_gsn = max(12, int(round((16 + 34 * min(1.0, self.state.streak / 80.0)) * max(0.55, cf))))
            for i in range(n_gsn):
                ang = R(i * 14.3 + 9.1) * TAU
                dd = R(i * 22.9 + 1.7) ** 0.72
                dx = math.cos(ang) * dd * (spread_x * 0.95)
                py = gy + 10.0 + math.sin(ang) * dd * 20.0
                if abs(dx) <= pot_half and py < gy:
                    py = gy + 2.0 + R(i * 8.1) * 16.0
                items.append((py, gcx + dx, 5.0 + R(i * 6.7) * 6.0, 0.0, i % 3, int(165 + 75 * R(i * 4.3)), False))

        items.sort(key=lambda it: it[0])
        for py, px, d_sz, rot, var_i, al, kind_tag in items:
            ca, sa = math.cos(rot), math.sin(rot)
            if season == "spring":
                if kind_tag == "snow":
                    draw.ellipse([px - d_sz * 1.6, py - d_sz * 0.45, px + d_sz * 1.6, py + d_sz * 0.45], fill=(242, 248, 255, al))
                elif kind_tag == "snowdrop":
                    draw.line([(px, py), (px - 1.0, py - d_sz * 0.9), (px + 3.0, py - d_sz * 1.2)], fill=(61, 122, 62, al), width=2)
                    draw.line([(px, py), (px - 4.0, py - d_sz * 0.85)], fill=(61, 122, 62, al), width=2)
                    draw.ellipse([px + 1.2, py - d_sz * 1.25, px + 5.8, py - d_sz * 0.55], fill=(255, 255, 255, al))
                    draw.ellipse([px + 2.5, py - d_sz * 1.28, px + 4.5, py - d_sz * 1.05], fill=(158, 217, 156, al))
                elif kind_tag == "blossom":
                    p_col = (172, 122, 86, al) if inact >= 8 else (255, 198, 218, al)
                    for k in range(5):
                        ka = rot + k * TAU / 5.0
                        lx, ly = px + math.cos(ka) * d_sz * 0.48, py + math.sin(ka) * d_sz * 0.24
                        draw.ellipse([lx - d_sz * 0.34, ly - d_sz * 0.19, lx + d_sz * 0.34, ly + d_sz * 0.19], fill=p_col)
                    draw.ellipse([px - 1.5, py - 0.9, px + 1.5, py + 0.9], fill=(214, 72, 118, al))
                else:
                    col = (165, 115, 75, al) if inact >= 8 else ((232, 196, 204, al) if inact >= 4 else ((255, 204, 222, al) if var_i % 2 == 0 else (248, 176, 204, al)))
                    pr = d_sz * 0.78
                    pts_p = [(px + ca * pr, py + sa * pr * 0.50), (px - sa * pr * 0.45, py + ca * pr * 0.28), (px - ca * pr * 0.85, py - sa * pr * 0.42), (px + sa * pr * 0.45, py - ca * pr * 0.28)]
                    draw.polygon(pts_p, fill=col)
            elif season == "summer":
                cols_s = ((138, 92, 48), (110, 72, 34), (165, 128, 62), (96, 62, 28)) if inact >= 4 else ((44, 122, 48), (64, 146, 62), (82, 162, 74), (36, 98, 42))
                c_rgb = cols_s[var_i % len(cols_s)] + (al,)
                lr = d_sz * 0.85
                pts_l = [(px + ca * lr, py + sa * lr * 0.50), (px - sa * lr * 0.40, py + ca * lr * 0.25), (px - ca * lr, py - sa * lr * 0.50), (px + sa * lr * 0.40, py - ca * lr * 0.25)]
                draw.polygon(pts_l, fill=c_rgb)
                draw.line([(px - ca * lr * 0.7, py - sa * lr * 0.35), (px + ca * lr * 0.7, py + sa * lr * 0.35)], fill=(25, 58, 22, int(al * 0.55)), width=1)
            elif season == "autumn":
                cols_a = ((117, 60, 20), (94, 45, 12), (138, 80, 37), (72, 34, 8), (156, 100, 48)) if inact >= 8 else ((201, 42, 42), (217, 72, 15), (230, 119, 0), (250, 176, 5), (166, 30, 77))
                c_rgb = cols_a[var_i % len(cols_a)] + (al,)
                lr = d_sz * 0.92
                pts_l = [(px + ca * lr, py + sa * lr * 0.50), (px - sa * lr * 0.42, py + ca * lr * 0.26), (px - ca * lr, py - sa * lr * 0.50), (px + sa * lr * 0.42, py - ca * lr * 0.26)]
                draw.polygon(pts_l, fill=c_rgb)
                draw.line([(px - ca * lr * 0.72, py - sa * lr * 0.36), (px + ca * lr * 0.72, py + sa * lr * 0.36)], fill=(65, 24, 10, int(al * 0.55)), width=1)
            elif season == "winter":
                draw.ellipse([px - d_sz * 1.4, py - d_sz * 0.45, px + d_sz * 1.4, py + d_sz * 0.45], fill=(248, 252, 255, al))

        canvas.alpha_composite(g_img)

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

        # Compact top-3 language indicator row tucked cleanly below pot & ground gifts
        bar_y = min(self.ch - 18, my0 + 148)
        if bar_y > 0 and self.cw >= 320:
            try:
                from PIL import ImageFont
                leg_font = ImageFont.load_default(size=14)
            except TypeError:
                leg_font = None
            x_cursor = max(16, min(self.cw - 260, mx0 - 125))
            for name, pct, rgb in self._top_langs:
                label = f"{name} {int(round(pct))}%"
                if x_cursor + 82 > self.cw - 8:
                    break
                draw.ellipse([x_cursor, bar_y + 4, x_cursor + 9, bar_y + 13], fill=(rgb[0], rgb[1], rgb[2], 255))
                if self.state.background == "dark":
                    text_col = (230, 235, 242, 255)
                elif self.state.background == "light":
                    text_col = (85, 76, 82, 255)
                else:
                    text_col = (138, 146, 156, 255)
                draw.text((x_cursor + 13, bar_y), label, fill=text_col, font=leg_font, stroke_width=1, stroke_fill=text_col)
                x_cursor += 18 + len(label) * 7 + 12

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
        inact_drop = min(0.86, max(0.0, (inact - 1.0) / 13.0) * 0.86)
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
                sn2_k = min(1.0, max(0.35, (self._winter_sp - 0.35) / 0.45))
                if sn2_k < 0.99:
                    sn2_layer = self._masked_sn2.copy()
                    r_ch, g_ch, b_ch, a_ch = sn2_layer.split()
                    sn2_layer = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch.point(lambda p: int(p * sn2_k))))
                    foliage_img.alpha_composite(sn2_layer, (sx_off, M))
                else:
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

            # Plump layered white snow cushions atop pot moss (matches Live Demo position over root base)
            mx0, my0 = M + self.ax + 13, M + self.ay + 24
            q_sn = 0.42 if self.state.contrib < 10 else min(1.0, max(0.55, self._winter_sp * 1.15))

            def _r31(seed: float) -> float:
                n = math.sin(seed * 31.137 + 7.91) * 43758.5453
                return n - math.floor(n)

            for i in range(12):
                ox = (_r31(i * 4.1 + 1.0) * 2.0 - 1.0) * 150.0
                if abs(ox) < 24.0:
                    ox += -40.0 if ox < 0 else 40.0
                oy = (_r31(i * 7.3 + 2.0) * 2.0 - 1.0) * 5.0 + (7.5 if abs(ox) < 60.0 else 0.0)
                rx = (21.0 + 21.0 * _r31(i * 11.7 + 3.0)) * q_sn
                ry = (4.8 + 3.8 * _r31(i * 15.9 + 4.0)) * q_sn
                cx = max(mx0 - 175.0 + rx, min(mx0 + 175.0 - rx, mx0 + ox))
                cy = my0 + oy * 0.68
                draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(242, 248, 255, int(240 * q_sn)))
                draw.ellipse(
                    [cx - rx * 0.72, cy - ry * 0.85, cx + rx * 0.58, cy + ry * 0.35],
                    fill=(255, 255, 255, int(248 * q_sn)),
                )

            # Crisp 8-point icy frost sparkles along visible snow-laden branches (matches Live Demo)
            if grown:
                sk = min(120, max(0, self.state.streak))
                n_sp = max(4, min(36, int(round((5 + sk * 0.42) * max(0.45, self._winter_sp) * (0.55 if self.state.contrib < 50 else 1.0)))))
                step_sp = max(1, len(grown) // max(1, n_sp))
                for idx_s in range(0, min(len(grown), n_sp * step_sp), step_sp):
                    p = grown[idx_s]
                    droop = self._droop_px(p[0], p[1])
                    fx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                    fy = M + p[1] + droop
                    fh = 3.2 + (idx_s % 3) * 1.1
                    fd = fh * 0.55
                    glint_c = (238, 248, 255, 235)
                    draw.line([(fx - fh, fy), (fx + fh, fy)], fill=glint_c, width=1)
                    draw.line([(fx, fy - fh), (fx, fy + fh)], fill=glint_c, width=1)
                    draw.line([(fx - fd, fy - fd), (fx + fd, fy + fd)], fill=glint_c, width=1)
                    draw.line([(fx - fd, fy + fd), (fx + fd, fy - fd)], fill=glint_c, width=1)

        # Deterministic language-colored botanical blossom/dew highlights on canopy
        if self._top_langs and grown:
            n_acc = min(18 if season == "winter" else 36, max(6, len(grown) // 25))
            for i in range(n_acc):
                lang_rgb = self._top_langs[i % len(self._top_langs)][2]
                p = grown[(i * 19 + 3) % len(grown)]
                droop = self._droop_px(p[0], p[1])
                bx = M + p[0] + sway_px * (1.0 - p[1] / 520.0)
                by = M + p[1] + droop
                r_dot = 2.0 if season == "winter" else 3.5
                draw.ellipse([bx - r_dot, by - r_dot, bx + r_dot, by + r_dot], fill=(lang_rgb[0], lang_rgb[1], lang_rgb[2], 185 if season == "winter" else 210))
                if season != "winter":
                    draw.ellipse([bx - 1.4, by - 1.4, bx + 1.4, by + 1.4], fill=(255, 255, 255, 220))

        canvas.alpha_composite(foliage_img)

    def _draw_particles(self, canvas: Image.Image, t_norm: float, sway_px: float = 0.0, spring_month: Optional[int] = None):
        """Draw drifting seasonal particles: snow from sky; thaw droplets, petals & leaves strictly from tree branches."""
        part_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(part_img)
        season = self.state.season
        if season not in ("spring", "summer", "autumn", "winter"):
            return
        spr_m = spring_month if spring_month in (2, 3, 4) else (datetime.now().month if datetime.now().month in (2, 3, 4) else 3)

        def R(seed):
            n = math.sin(seed * 12.9898) * 43758.5453
            return n - math.floor(n)

        gy_base = M + self.ph - 6
        inact = self.state.inactive
        inact_gust = (inact / 14.0) * 44.0

        if season == "winter" and self.state.snow:
            win_dens = (0.45 + 0.55 * min(1.0, self.state.streak / 80.0)) * (0.55 if self.state.contrib < 50 else 1.0)
            n_parts = max(14, int(round(62 * win_dens)))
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

        # Spring petals/droplets and Autumn leaves MUST detach from grown canopy branches
        grown = self._get_grown_points()
        if not grown:
            return

        n_pts = len(grown)
        n_parts = 28 if (season == "spring" and spr_m == 2) else (62 if (season == "spring" and spr_m == 4) else 40)
        for i in range(n_parts):
            u = R(i * 29.3 + 7)
            phase = (t_norm + u) % 1.0
            # Sample evenly across the whole grown canopy (left, center, right, upper, lower)
            pt = grown[int(((i + 0.5) / float(n_parts)) * n_pts) % n_pts]
            x_start = M + pt[0] + sway_px * (1.0 - pt[1] / 520.0)
            y_start = M + pt[1] + self._droop_px(pt[0], pt[1])
            gy = gy_base + (R(i * 41.9) - 0.5) * 16.0

            apr_swirl = math.sin(phase * TAU * 1.5 + i) * 32.0 if (season == "spring" and spr_m == 4) else math.sin(phase * TAU * 2.0 + i) * 18.0
            apr_wind = 34.0 if (season == "spring" and spr_m == 4) else 0.0
            px = x_start + apr_swirl - (38.0 + apr_wind + inact_gust) * phase
            py = y_start + (gy - y_start) * phase
            fade = min(1.0, phase * 8.0 + 0.1) * min(1.0, (1.0 - phase) * 5.0)
            alpha = int(225 * fade)
            if alpha <= 2:
                continue

            rot = R(i * 13.7) * TAU + phase * TAU * 1.5
            ca, sa = math.cos(rot), math.sin(rot)

            if season == "spring":
                if spr_m == 2 and inact < 6 and i % 3 == 0:
                    # February thaw droplet glistening down from twig
                    dy_drop = y_start + (gy - y_start) * phase
                    draw.ellipse([x_start - 1.5, dy_drop - 3.2, x_start + 1.5, dy_drop + 3.2], fill=(175, 224, 255, int(alpha * 0.9)))
                else:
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
        pitch: float = 0.0,
        wing_val: Optional[float] = None,
        carry: Optional[str] = None,
        juvenile: bool = False,
    ):
        """Draw a Japanese Yamagara (Varied Tit) songbird with realistic plumage, pitch, and wing mechanics."""
        if not (-55 <= bx <= self.cw + 55 and -55 <= by <= self.ch + 55):
            return
        d = 1.0 if direction >= 0 else -1.0
        s = scale
        cp, sp = math.cos(pitch), math.sin(pitch)

        def pt(lx: float, ly: float) -> Tuple[float, float]:
            return bx + (lx * cp - ly * sp) * d * s, by + (lx * sp + ly * cp) * s

        def oval(cx: float, cy: float, rx: float, ry: float, ang: float = 0.0, steps: int = 14) -> List[Tuple[float, float]]:
            ca, sa = math.cos(ang), math.sin(ang)
            return [
                pt(cx + rx * math.cos(k) * ca - ry * math.sin(k) * sa, cy + rx * math.cos(k) * sa + ry * math.sin(k) * ca)
                for k in (i * TAU / steps for i in range(steps))
            ]

        if wing_val is None:
            w_leg = max(1, int(1.3 * s))
            draw.line([pt(-1.8, 3.6), pt(-3.4, 8.2), pt(-1.4, 8.6)], fill=(35, 32, 38, 255), width=w_leg)
            draw.line([pt(-3.4, 8.2), pt(-5.0, 8.4)], fill=(35, 32, 38, 255), width=w_leg)
            draw.line([pt(2.0, 3.6), pt(0.8, 8.2), pt(2.8, 8.6)], fill=(35, 32, 38, 255), width=w_leg)

        # Tail feathers & slate-blue-grey body
        draw.polygon([pt(-6.2, 0.5), pt(-17.8, 4.0), pt(-14.6, -1.4)], fill=(46, 53, 66, 255), outline=(24, 28, 36, 255))
        mantle = (114, 124, 136, 255) if juvenile else (93, 114, 138, 255)
        draw.polygon(oval(0.0, 0.0, 8.8, 5.7, -0.12), fill=mantle, outline=(29, 36, 48, 255))

        # Warm cinnamon-terracotta breast & snow-ivory underbelly
        breast = (230, 154, 92, 255) if juvenile else (223, 120, 56, 255)
        draw.polygon(oval(2.2, 1.6, 5.8, 3.9, -0.08), fill=breast)
        draw.polygon(oval(-0.4, 3.4, 4.8, 2.3, -0.05, steps=12), fill=(251, 246, 236, 255))

        # Charcoal crown/bib, warm nape spot, snow-white cheek patch, eye & slender beak
        cap = (54, 57, 66, 255) if juvenile else (35, 38, 46, 255)
        draw.polygon(oval(6.3, -3.8, 4.6, 4.6, steps=14), fill=cap, outline=(22, 24, 30, 255))
        draw.polygon(oval(3.8, -6.2, 1.5, 1.5, steps=8), fill=(236, 206, 168, 255))
        draw.polygon(oval(7.0, -3.1, 3.1, 2.6, -0.1, steps=12), fill=(252, 250, 246, 255))
        draw.polygon(oval(7.8, -4.1, 1.35, 1.35, steps=10), fill=(20, 18, 20, 255))
        ex, ey = pt(8.1, -4.5)
        draw.ellipse([ex - 0.6 * s, ey - 0.6 * s, ex + 0.6 * s, ey + 0.6 * s], fill=(255, 255, 255, 255))
        draw.polygon([pt(10.4, -4.4), pt(14.5, -3.3), pt(10.3, -2.3)], fill=(42, 44, 50, 255))

        if carry == "twig":
            draw.line([pt(11.6, -3.3), pt(20.0, -5.3)], fill=(110, 75, 43, 255), width=2)
        elif carry == "food":
            fx, fy = pt(14.3, -3.0)
            draw.ellipse([fx - 1.7 * s, fy - 1.7 * s, fx + 1.7 * s, fy + 1.7 * s], fill=(229, 72, 77, 255))

        if wing_val is None:
            draw.polygon(oval(-1.4, -0.5, 6.2, 2.7, -0.18, steps=12), fill=(74, 91, 112, 255), outline=(29, 36, 48, 255))
            draw.line([pt(-4.8, -1.1), pt(1.8, -1.8)], fill=(228, 235, 242, 255), width=max(1, int(1.1 * s)))
        else:
            wy = wing_val * 12.5
            draw.polygon([pt(2.0, -0.8), pt(-4.5, wy - 2.5), pt(-12.5, wy), pt(-7.5, wy * 0.45 + 2.0), pt(-3.5, 1.2)], fill=(85, 106, 130, 255), outline=(29, 36, 48, 255))
            draw.line([pt(0.2, -0.6), pt(-8.2, wy * 0.68)], fill=(228, 235, 242, 255), width=max(1, int(1.0 * s)))

    def _draw_bird_nest(self, draw: ImageDraw.ImageDraw, nx: float, ny: float, stage: int, t_norm: float, feed_boost: float = 0.0):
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
            fb = feed_boost
            for idx, cx in enumerate((-6, 0, 6)):
                chirp = fb * (1.2 + abs(math.sin(t_norm * TAU * 12.0 + idx * 1.5)) * 2.5) + (1.0 - fb) * 0.5 * abs(math.sin(t_norm * TAU * 4.0 + idx * 1.1))
                draw.ellipse([nx + (cx - 4.1) * ns, ny - (7.6 + chirp * 0.45) * ns, nx + (cx + 4.1) * ns, ny + (0.6 - chirp * 0.45) * ns], fill=(140, 126, 116, 255))
                draw.ellipse([nx + (cx - 2.7) * ns, ny - (7.1 + chirp * 0.45) * ns, nx + (cx + 2.7) * ns, ny - (1.7 + chirp * 0.45) * ns], fill=(246, 236, 224, 255))
                gape = 0.6 + fb * 0.8
                draw.polygon([(nx + (cx - 1.6 * gape) * ns, ny - (6.6 + chirp) * ns), (nx + cx * ns, ny - (10.2 + chirp * 1.2) * ns), (nx + (cx + 1.6 * gape) * ns, ny - (6.6 + chirp) * ns)], fill=(245, 159, 42, 255))

        draw.chord([nx - 17 * ns, ny - 11 * ns, nx + 17 * ns, ny + 11 * ns], start=0, end=180, fill=(110, 73, 41, 255), outline=(61, 38, 18, 255))
        draw.ellipse([nx - 13 * ns, ny - 1 * ns, nx - 4 * ns, ny + 3 * ns], fill=(86, 125, 56, 255))
        draw.ellipse([nx + 3 * ns, ny, nx + 13 * ns, ny + 4 * ns], fill=(86, 125, 56, 255))

    @staticmethod
    def _bird_perch_hop(u: float, p_a: Tuple[float, float], p_b: Tuple[float, float], mid_ax: float, arc_h: float = 24.0):
        """Seamless 1-periodic gravity-parabola hops + alert head-turn pauses across branches."""
        u = u % 1.0
        ax_p, ay_p = p_a
        bx_p, by_p = p_b
        if u < 0.32:
            b = 1.2 if u > 0.28 else 0.0
            d = (1 if bx_p >= ax_p else -1) if u > 0.22 else ((-1 if (1 if ax_p < mid_ax else -1) > 0 else 1) if 0.12 < u < 0.19 else (1 if ax_p < mid_ax else -1))
            return ax_p, ay_p + b, d, (-0.06 if u > 0.28 else -0.14), None
        if u < 0.42:
            q = (u - 0.32) / 0.10
            s = q * q * (3.0 - 2.0 * q)
            vy = -4.0 * arc_h * (1.0 - 2.0 * q)
            vx = bx_p - ax_p
            pitch = max(-0.4, min(0.38, math.atan2(vy * 0.04, abs(vx) + 40.0) * 0.7))
            wing = -0.55 if q > 0.85 else math.sin(q * TAU * 2.5) * 0.95
            return ax_p + vx * s, ay_p + (by_p - ay_p) * s - 4.0 * arc_h * q * (1.0 - q), (1 if vx >= 0 else -1), pitch, wing
        if u < 0.44:
            td = math.sin(((u - 0.42) / 0.02) * math.pi) * 1.6
            return bx_p, by_p + td, (1 if bx_p < mid_ax else -1), -0.18, None
        if u < 0.82:
            b2 = 1.2 if u > 0.78 else 0.0
            d2 = (1 if ax_p >= bx_p else -1) if u > 0.70 else ((-1 if (1 if bx_p < mid_ax else -1) > 0 else 1) if 0.55 < u < 0.63 else (1 if bx_p < mid_ax else -1))
            return bx_p, by_p + b2, d2, (-0.06 if u > 0.78 else -0.14), None
        if u < 0.92:
            q2 = (u - 0.82) / 0.10
            s2 = q2 * q2 * (3.0 - 2.0 * q2)
            vy2 = -4.0 * (arc_h * 0.9) * (1.0 - 2.0 * q2)
            vx2 = ax_p - bx_p
            pitch2 = max(-0.4, min(0.38, math.atan2(vy2 * 0.04, abs(vx2) + 40.0) * 0.7))
            wing2 = -0.55 if q2 > 0.85 else math.sin(q2 * TAU * 2.5) * 0.95
            return bx_p + vx2 * s2, by_p + (ay_p - by_p) * s2 - 4.0 * (arc_h * 0.9) * q2 * (1.0 - q2), (1 if vx2 >= 0 else -1), pitch2, wing2
        td2 = math.sin(((u - 0.92) / 0.02) * math.pi) * 1.6 if u < 0.94 else 0.0
        return ax_p, ay_p + td2, (1 if ax_p < mid_ax else -1), -0.14, None

    @staticmethod
    def _bird_visit_loop(
        u: float,
        entry: Tuple[float, float],
        perch: Tuple[float, float],
        exit_pt: Tuple[float, float],
        t_norm: float,
        carry_in: Optional[str] = None,
    ):
        """Seamless bounding flight: flap-burst -> glide -> pre-landing flare -> perch -> takeoff."""
        u = u % 1.0
        if u < 0.34:
            q = u / 0.34
            s = 1.0 - (1.0 - q) ** 2.1
            cx, cy = (entry[0] + perch[0]) * 0.5, min(entry[1], perch[1]) - 42.0
            inv = 1.0 - s
            bx = inv * inv * entry[0] + 2.0 * inv * s * cx + s * s * perch[0]
            by = inv * inv * entry[1] + 2.0 * inv * s * cy + s * s * perch[1]
            tx = 2.0 * inv * (cx - entry[0]) + 2.0 * s * (perch[0] - cx)
            ty = 2.0 * inv * (cy - entry[1]) + 2.0 * s * (perch[1] - cy)
            pitch = -0.26 if q > 0.80 else max(-0.42, min(0.42, math.atan2(ty, abs(tx) + 1.0) * 0.65))
            wing = None if q > 0.94 else (-0.78 if q > 0.80 else (0.24 if 0.46 < q < 0.68 else math.sin(t_norm * TAU * 10.0)))
            return bx, by, (1 if tx >= 0 else -1), pitch, wing, carry_in
        if u < 0.62:
            b = math.sin(((u - 0.34) / 0.28) * TAU) * 1.0
            d = (1 if perch[0] >= entry[0] else -1) if u < 0.48 else (1 if exit_pt[0] >= perch[0] else -1)
            return perch[0], perch[1] + b, d, -0.14, None, None
        if u < 0.95:
            q2 = (u - 0.62) / 0.33
            s2 = q2 ** 1.65
            cx2, cy2 = (perch[0] + exit_pt[0]) * 0.5, min(perch[1], exit_pt[1]) - 48.0
            inv2 = 1.0 - s2
            bx2 = inv2 * inv2 * perch[0] + 2.0 * inv2 * s2 * cx2 + s2 * s2 * exit_pt[0]
            by2 = inv2 * inv2 * perch[1] + 2.0 * inv2 * s2 * cy2 + s2 * s2 * exit_pt[1]
            tx2 = 2.0 * inv2 * (cx2 - perch[0]) + 2.0 * s2 * (exit_pt[0] - cx2)
            ty2 = 2.0 * inv2 * (cy2 - perch[1]) + 2.0 * s2 * (exit_pt[1] - cy2)
            pitch2 = max(-0.45, min(0.42, math.atan2(ty2, abs(tx2) + 1.0) * 0.65))
            wing2 = 0.24 if 0.55 < q2 < 0.76 else math.sin(t_norm * TAU * 10.0)
            return bx2, by2, (1 if tx2 >= 0 else -1), pitch2, wing2, None
        return None

    def _draw_gift_box(
        self,
        draw: ImageDraw.ImageDraw,
        cx: float,
        bot_y: float,
        w: float,
        h: float,
        box_col: Tuple[int, int, int],
        rib_col: Tuple[int, int, int],
        scale: float = 1.0,
        pat: str = "solid",
        tilt_ang: float = 0.0,
        vis_img: Optional[Image.Image] = None,
    ):
        """Draw a varied-size wrapped gift box with wrap pattern, lid & ribbon bow."""
        if not (-60 <= cx <= self.cw + 60 and 0 <= bot_y <= self.ch + 60):
            return
        if abs(tilt_ang) > 0.005 and vis_img is not None:
            buf_w, buf_h = max(140, int(w * scale + 60)), max(120, int(h * scale + 60))
            px, py = buf_w * 0.5, buf_h * 0.72
            g_buf = Image.new("RGBA", (buf_w, buf_h), (0, 0, 0, 0))
            g_draw = ImageDraw.Draw(g_buf)
            self._draw_gift_box(g_draw, px, py, w, h, box_col, rib_col, scale, pat)
            g_buf = g_buf.rotate(-math.degrees(tilt_ang), resample=Image.Resampling.BICUBIC, center=(px, py))
            vis_img.alpha_composite(g_buf, (int(round(cx - px)), int(round(bot_y - py))))
            return
        w *= scale
        h *= scale
        x0, y0 = cx - w * 0.5, bot_y - h
        sh_ry = max(3.0, w * 0.11)
        draw.ellipse([cx - w * 0.56, bot_y - sh_ry + 1.2, cx + w * 0.56, bot_y + sh_ry + 1.2], fill=(15, 10, 8, 76))
        draw.rectangle([x0, y0, x0 + w, bot_y], fill=box_col + (255,), outline=(20, 16, 18, 185))
        if pat == "dots" and w >= 18 and h >= 14:
            for dx_o in range(5, int(w) - 3, 7):
                for dy_o in range(5, int(h) - 3, 6):
                    ox = x0 + dx_o + (2 if (dy_o % 12) == 0 else 0)
                    oy = y0 + dy_o
                    draw.ellipse([ox - 1.2, oy - 1.2, ox + 1.2, oy + 1.2], fill=(255, 248, 220, 90))
        elif pat == "stripe":
            for sx_o in range(3, int(w) - 2, 7):
                draw.rectangle([x0 + sx_o, y0 + 1, x0 + sx_o + 2.4, bot_y - 1], fill=(255, 255, 255, 42))
        shade = (max(0, int(box_col[0] * 0.78)), max(0, int(box_col[1] * 0.78)), max(0, int(box_col[2] * 0.78)), 255)
        draw.rectangle([x0 + w * 0.68, y0 + 1, x0 + w - 1, bot_y - 1], fill=shade)
        lid_h = max(4.5, h * 0.26)
        draw.rectangle([x0 - 1.6, y0 - 1, x0 + w + 1.6, y0 - 1 + lid_h], fill=box_col + (255,), outline=(20, 16, 18, 195))
        rw = max(3.2, min(7.0, w * 0.16))
        rh = max(2.6, min(5.5, h * 0.14))
        draw.rectangle([cx - rw * 0.5, y0 - 1, cx + rw * 0.5, bot_y], fill=rib_col + (255,))
        draw.rectangle([x0, y0 + h * 0.46, x0 + w, y0 + h * 0.46 + rh], fill=rib_col + (255,))
        bow_r = max(3.2, min(5.5, w * 0.15))
        draw.ellipse([cx - bow_r * 1.9, y0 - 5.2, cx - 0.5, y0 - 1.0], outline=rib_col + (255,), width=2)
        draw.ellipse([cx + 0.5, y0 - 5.2, cx + bow_r * 1.9, y0 - 1.0], outline=rib_col + (255,), width=2)
        kn = max(1.8, rw * 0.42)
        draw.ellipse([cx - kn, y0 - 2.5 - kn, cx + kn, y0 - 2.5 + kn], fill=rib_col + (255,))

    @staticmethod
    def _draw_wooden_ladder(draw: ImageDraw.ImageDraw, x_bot: float, y_bot: float, x_top: float, y_top: float):
        """Draw a cedar wooden ladder leaned cleanly against the ceramic pot rim."""
        draw.ellipse([x_bot - 14, y_bot - 2.5, x_bot + 14, y_bot + 4.5], fill=(15, 12, 18, 66))
        dx, dy = x_top - x_bot, y_top - y_bot
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * 9.5, dx / length * 9.5
        for side in (-1.0, 1.0):
            p0 = (x_bot + side * nx, y_bot + side * ny)
            p1 = (x_top + side * nx, y_top + side * ny)
            draw.line([p0, p1], fill=(92, 56, 28, 255), width=5)
            draw.line([p0, p1], fill=(156, 102, 53, 255), width=3)
        for i in range(1, 7):
            t = i / 7.0
            rx, ry = x_bot + dx * t, y_bot + dy * t
            r0 = (rx - nx, ry - ny)
            r1 = (rx + nx, ry + ny)
            draw.line([r0, r1], fill=(92, 56, 28, 255), width=4)
            draw.line([r0, r1], fill=(184, 126, 69, 255), width=2)

    def _draw_santa_claus(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        foot_y: float,
        direction: int,
        walk_ph: float,
        bend: float,
        wave_ph: Optional[float],
        carry_slot: Optional[tuple],
    ):
        """Draw storybook-scale (~102px) jolly Santa Claus walking, placing gifts, and waving."""
        if not (-95 <= x <= self.cw + 95):
            return
        sc = 1.65
        d = sc if direction >= 0 else -sc
        stride = math.sin(walk_ph) * 5.2
        bob = abs(math.sin(walk_ph)) * 1.5
        cb, sb = math.cos(bend * 0.26), math.sin(bend * 0.26)

        def pt(lx: float, ly: float) -> Tuple[float, float]:
            rx = lx * cb - ly * sb
            ry = lx * sb + ly * cb
            return x + rx * d, foot_y - (11.0 + bob) * sc + ry * sc

        draw.ellipse([x - 16 * sc, foot_y - 2.3 * sc, x + 16 * sc, foot_y + 5.2 * sc], fill=(15, 12, 18, 72))
        for st in (stride, -stride):
            bx_b = x + (1.5 + st) * d
            draw.rectangle([bx_b - 3.4 * sc, foot_y - 10.5 * sc, bx_b + 3.4 * sc, foot_y - 0.5 * sc], fill=(31, 28, 36, 255))
            draw.ellipse([bx_b - 5.0 * sc, foot_y - 2.8 * sc, bx_b + 5.0 * sc, foot_y + 2.4 * sc], fill=(31, 28, 36, 255))
            draw.ellipse([bx_b - 4.2 * sc, foot_y - 12.5 * sc, bx_b + 4.2 * sc, foot_y - 8.5 * sc], fill=(250, 247, 242, 255))

        sx_c, sy_c = pt(-10.5, -18.5)
        draw.ellipse([sx_c - 9.8 * sc, sy_c - 13.5 * sc, sx_c + 9.8 * sc, sy_c + 13.5 * sc], fill=(140, 70, 34, 255), outline=(74, 35, 14, 255))

        # Curved velvet coat + scalloped plush white fur trim + belt buckle
        draw.polygon(
            [pt(-11, -1), pt(-12.5, -12), pt(-8, -27), pt(8, -27), pt(13.2, -12), pt(12, -1)],
            fill=(201, 42, 42, 255),
            outline=(109, 19, 19, 255),
        )
        for fx in (-10, -5, 0, 5, 10):
            cx_f, cy_f = pt(fx, -1.2)
            draw.ellipse([cx_f - 3.4 * sc, cy_f - 3.4 * sc, cx_f + 3.4 * sc, cy_f + 3.4 * sc], fill=(252, 250, 246, 255))
        draw.polygon([pt(1.8, -26), pt(5.6, -26), pt(5.6, -2), pt(1.8, -2)], fill=(252, 250, 246, 255))
        draw.polygon([pt(-11.8, -13.5), pt(11.8, -13.5), pt(11.8, -9.7), pt(-11.8, -9.7)], fill=(34, 30, 38, 255))
        draw.polygon([pt(1.0, -14.0), pt(6.2, -14.0), pt(6.2, -9.2), pt(1.0, -9.2)], fill=(245, 197, 66, 255))

        # Expressive face, fluffy cloud beard, curly mustache, catchlight eye & drooping hat
        hx, hy = pt(1.2, -33.8)
        draw.ellipse([hx - 7.2 * sc, hy - 7.2 * sc, hx + 7.2 * sc, hy + 7.2 * sc], fill=(251, 211, 182, 255))
        rcx, rcy = pt(4.2, -33.2)
        draw.ellipse([rcx - 1.8 * sc, rcy - 1.8 * sc, rcx + 1.8 * sc, rcy + 1.8 * sc], fill=(242, 139, 139, 255))
        for b_idx, b_x in enumerate((-3.2, 1.5, 5.6)):
            bx_f, by_f = pt(b_x, -29.2 + (2.5 if b_idx == 1 else 0))
            draw.ellipse([bx_f - 4.2 * sc, by_f - 4.2 * sc, bx_f + 4.2 * sc, by_f + 4.2 * sc], fill=(252, 250, 246, 255))
        bx_t, by_t = pt(1.5, -24.5)
        draw.ellipse([bx_t - 4.2 * sc, by_t - 4.2 * sc, bx_t + 4.2 * sc, by_t + 4.2 * sc], fill=(252, 250, 246, 255))
        m1x, m1y = pt(4.0, -31.3)
        draw.ellipse([m1x - 4.5 * sc, m1y - 1.6 * sc, m1x + 4.5 * sc, m1y + 1.6 * sc], fill=(252, 250, 246, 255))
        nx_c, ny_c = pt(6.6, -33.3)
        draw.ellipse([nx_c - 1.5 * sc, ny_c - 1.5 * sc, nx_c + 1.5 * sc, ny_c + 1.5 * sc], fill=(224, 108, 108, 255))
        ex, ey = pt(5.2, -35.6)
        draw.ellipse([ex - 1.2 * sc, ey - 1.2 * sc, ex + 1.2 * sc, ey + 1.2 * sc], fill=(31, 27, 29, 255))
        draw.ellipse([ex - 0.3 * sc, ey - 0.8 * sc, ex + 0.5 * sc, ey], fill=(255, 255, 255, 255))

        draw.polygon([pt(-6, -38.5), pt(-2, -48), pt(5, -47), pt(9, -41.5), pt(8, -37.5)], fill=(201, 42, 42, 255))
        draw.polygon([pt(-5, -41), pt(-11, -38), pt(-10.5, -32.5), pt(-5, -36)], fill=(201, 42, 42, 255))
        for h_x in (-5.5, -2.3, 0.9, 4.1, 7.3):
            hfx, hfy = pt(h_x, -38.2)
            draw.ellipse([hfx - 2.5 * sc, hfy - 2.5 * sc, hfx + 2.5 * sc, hfy + 2.5 * sc], fill=(252, 250, 246, 255))
        px, py = pt(-10.5, -32.2)
        draw.ellipse([px - 3.1 * sc, py - 3.1 * sc, px + 3.1 * sc, py + 3.1 * sc], fill=(252, 250, 246, 255))

        ax_s, ay_s = pt(4.5, -22.5)
        if wave_ph == "rope":
            hx_a, hy_a = pt(7.5, -49.0)
            draw.line([(ax_s, ay_s), (hx_a, hy_a)], fill=(201, 42, 42, 255), width=7)
            draw.ellipse([hx_a - 2.6 * sc, hy_a - 2.6 * sc, hx_a + 2.6 * sc, hy_a + 2.6 * sc], fill=(252, 250, 246, 255))
        elif carry_slot is not None:
            hx_a, hy_a = pt(14.0, -15.0)
            draw.line([(ax_s, ay_s), (hx_a, hy_a)], fill=(201, 42, 42, 255), width=7)
            draw.ellipse([hx_a - 2.4 * sc, hy_a - 2.4 * sc, hx_a + 2.4 * sc, hy_a + 2.4 * sc], fill=(252, 250, 246, 255))
            gx_a, gy_a = pt(19.5, -8.5)
            self._draw_gift_box(draw, gx_a, gy_a, carry_slot[2], carry_slot[3], carry_slot[4], carry_slot[5], 0.86, carry_slot[6])
        elif wave_ph is not None:
            wy = -29.5 + math.sin(wave_ph) * 5.0
            hx_a, hy_a = pt(12.5, wy)
            draw.line([(ax_s, ay_s), (hx_a, hy_a)], fill=(201, 42, 42, 255), width=7)
            draw.ellipse([hx_a - 2.4 * sc, hy_a - 2.4 * sc, hx_a + 2.4 * sc, hy_a + 2.4 * sc], fill=(252, 250, 246, 255))
        else:
            hx_a, hy_a = pt(6.5 + stride * 0.45, -11.5)
            draw.line([(ax_s, ay_s), (hx_a, hy_a)], fill=(201, 42, 42, 255), width=7)
            draw.ellipse([hx_a - 2.2 * sc, hy_a - 2.2 * sc, hx_a + 2.2 * sc, hy_a + 2.2 * sc], fill=(252, 250, 246, 255))

    @staticmethod
    def _draw_festive_rope(draw: ImageDraw.ImageDraw, x_top: float, y_top: float, x_bot: float, y_bot: float):
        """Draw braided natural brown hemp rope hanging from above for Santa rappel visits."""
        draw.line([(x_top, y_top), (x_bot, y_bot)], fill=(115, 73, 38, 255), width=5)
        for k in range(1, 16):
            if k % 2 == 0:
                u0, u1 = (k - 1) / 16.0, k / 16.0
                draw.line(
                    [(x_top + (x_bot - x_top) * u0, y_top + (y_bot - y_top) * u0), (x_top + (x_bot - x_top) * u1, y_top + (y_bot - y_top) * u1)],
                    fill=(171, 121, 70, 255),
                    width=3,
                )

    def _draw_reindeer_sleigh(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        foot_y: float,
        direction: int,
        pitch: float,
        gallop_ph: float,
        santa_in_sleigh: bool,
    ):
        """Draw Santa's crimson sleigh pulled by two prancing reindeer with glowing Rudolph nose."""
        if not (-280 <= x <= self.cw + 280):
            return
        d = 1.0 if direction >= 0 else -1.0
        sc = 1.38
        cp, sp = math.cos(pitch), math.sin(pitch)

        def pt(lx: float, ly: float) -> Tuple[float, float]:
            return x + (lx * cp - ly * sp) * d * sc, foot_y + (lx * sp + ly * cp) * sc

        def oval(cx: float, cy: float, rx: float, ry: float, ang: float = 0.0) -> List[Tuple[float, float]]:
            ca, sa = math.cos(ang), math.sin(ang)
            return [pt(cx + rx * math.cos(k) * ca - ry * math.sin(k) * sa, cy + rx * math.cos(k) * sa + ry * math.sin(k) * ca) for k in (i * TAU / 12 for i in range(12))]

        for ri, (ox, oy, is_lead) in enumerate(((84.0, -4.0, True), (44.0, -2.0, False))):
            leg = math.sin(gallop_ph + ri * 1.15) * 6.5
            draw.line([pt(ox - 7, oy - 9), pt(ox - 9 - leg, oy)], fill=(110, 67, 33, 255), width=4)
            draw.line([pt(ox + 7, oy - 9), pt(ox + 9 + leg, oy)], fill=(110, 67, 33, 255), width=4)
            coat_col = (140, 88, 43, 255) if is_lead else (120, 73, 34, 255)
            draw.polygon(oval(ox, oy - 12, 12.5, 6.2, -0.08), fill=coat_col, outline=(61, 35, 13, 255))
            draw.polygon(oval(ox + 7.5, oy - 11, 4.2, 3.4, 0.2), fill=(232, 213, 188, 255))
            draw.polygon([pt(ox + 6, oy - 13), pt(ox + 13, oy - 24), pt(ox + 18, oy - 23), pt(ox + 11, oy - 10)], fill=coat_col)
            draw.polygon(oval(ox + 15.5, oy - 24.5, 6.0, 3.8, 0.12), fill=coat_col, outline=(61, 35, 13, 255))
            draw.line([pt(ox + 13, oy - 27), pt(ox + 10, oy - 36)], fill=(196, 154, 108, 255), width=3)
            draw.line([pt(ox + 11.5, oy - 32), pt(ox + 15, oy - 35)], fill=(196, 154, 108, 255), width=3)
            draw.line([pt(ox + 14, oy - 28), pt(ox + 17, oy - 36)], fill=(196, 154, 108, 255), width=3)
            draw.line([pt(ox + 7, oy - 16), pt(ox + 12, oy - 11)], fill=(217, 43, 43, 255), width=3)
            draw.polygon(oval(ox + 12.2, oy - 10.8, 1.8, 1.8), fill=(245, 197, 66, 255))
            draw.polygon(oval(ox + 16.5, oy - 25.2, 1.1, 1.1), fill=(24, 20, 20, 255))
            if is_lead:
                draw.polygon(oval(ox + 21.5, oy - 24.2, 4.5, 4.5), fill=(255, 60, 60, 115))
                draw.polygon(oval(ox + 21.5, oy - 24.2, 2.2, 2.2), fill=(255, 59, 59, 255))
            else:
                draw.polygon(oval(ox + 21.4, oy - 24.2, 1.7, 1.7), fill=(43, 29, 20, 255))

        draw.line([pt(-10, -26), pt(54, -14), pt(94, -16)], fill=(245, 197, 66, 215), width=2)
        draw.line([pt(-48, -2), pt(14, -2), pt(24, -6), pt(24, -14)], fill=(224, 168, 46, 255), width=4)
        draw.line([pt(-36, -2), pt(-34, -12)], fill=(224, 168, 46, 255), width=4)
        draw.line([pt(-4, -2), pt(-2, -12)], fill=(224, 168, 46, 255), width=4)

        gx1, gy1 = pt(-31, -26)
        self._draw_gift_box(draw, gx1, gy1, 20, 16, (47, 158, 68), (255, 212, 59), sc, "dots")
        gx2, gy2 = pt(-21, -28)
        self._draw_gift_box(draw, gx2, gy2, 17, 20, (28, 126, 214), (255, 255, 255), sc, "stripe")

        if santa_in_sleigh:
            draw.polygon(oval(-8, -27, 11.6, 11.6), fill=(201, 42, 42, 255))
            draw.polygon(oval(-5.5, -42.5, 8.4, 8.4), fill=(251, 211, 182, 255))
            draw.polygon(oval(-3, -36.5, 7.8, 6.2), fill=(252, 250, 246, 255))
            draw.polygon([pt(-14.5, -48), pt(-5, -62), pt(4, -49)], fill=(201, 42, 42, 255))
            draw.polygon([pt(-15, -50), pt(4.5, -50), pt(4.5, -45.8), pt(-15, -45.8)], fill=(252, 250, 246, 255))
            draw.polygon(oval(-16, -41, 3.2, 3.2), fill=(252, 250, 246, 255))
            draw.polygon(oval(-3, -43.5, 1.2, 1.2), fill=(31, 26, 24, 255))
            draw.polygon(oval(-4.5, -41, 2.2, 2.2), fill=(235, 105, 105, 115))

        draw.polygon(
            [pt(-44, -26), pt(-36, -10), pt(-12, -8), pt(14, -8), pt(20, -16), pt(12, -24), pt(-18, -20)],
            fill=(184, 29, 36, 255),
            outline=(245, 197, 66, 255),
        )

    def _draw_elf(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        foot_y: float,
        direction: int,
        walk_ph: float,
        hat_col: Tuple[int, int, int],
        tunic_col: Tuple[int, int, int],
        reach_up: bool,
        carry_slot: Optional[tuple],
        carry_ladder: bool = False,
        fall_amt: float = 0.0,
    ):
        """Draw a storybook-scale (~64px) Holiday Elf with articulated knees and snow-brace fall."""
        if not (-130 <= x <= self.cw + 130):
            return
        sc = 1.48
        d = sc if direction >= 0 else -sc
        f = max(0.0, min(1.0, fall_amt))
        stride = math.sin(walk_ph) * 4.4
        bob = abs(math.sin(walk_ph)) * 1.4
        hip_x = -3.5 * f
        hip_y = -(8.5 + bob) * (1.0 - f) - 3.2 * f
        lean = -0.42 * f
        ca, sa = math.cos(lean), math.sin(lean)

        def up(lx: float, ly: float) -> Tuple[float, float]:
            ux, uy = hip_x + lx * ca - ly * sa, hip_y + lx * sa + ly * ca
            return x + ux * d, foot_y + uy * sc

        def uoval(lx: float, ly: float, rx: float, ry: float, n: int = 12) -> List[Tuple[float, float]]:
            return [up(lx + rx * math.cos(k), ly + ry * math.sin(k)) for k in (i * TAU / n for i in range(n))]

        draw.ellipse([x - (10.5 + f * 4.5) * sc - f * 2.0 * d, foot_y - (1.6 + f * 0.4) * sc, x + (10.5 + f * 4.5) * sc - f * 2.0 * d, foot_y + (4.0 + f * 0.8) * sc], fill=(15, 12, 18, 64))
        if f > 0.04:
            kick = abs(math.sin(walk_ph * 1.25)) * 2.0
            kx1, ky1 = hip_x + 6.2 * f + stride * (1.0 - f), hip_y - 2.4 * f
            fx1, fy1 = hip_x + 11.2 * f + (-2.5 + stride) * (1.0 - f), -1.0
            kx2, ky2 = hip_x + 8.0 * f - stride * (1.0 - f), hip_y - 3.8 * f - kick * f
            fx2, fy2 = hip_x + 13.0 * f + (2.5 - stride) * (1.0 - f), -1.4 - kick * 1.1 * f
            for p_hip, p_k, p_f in (
                ((x + (hip_x - 1.5) * d, foot_y + hip_y * sc), (x + kx1 * d, foot_y + ky1 * sc), (x + fx1 * d, foot_y + fy1 * sc)),
                ((x + (hip_x + 1.5) * d, foot_y + hip_y * sc), (x + kx2 * d, foot_y + ky2 * sc), (x + fx2 * d, foot_y + fy2 * sc)),
            ):
                draw.line([p_hip, p_k, p_f], fill=(250, 247, 242, 255), width=4)
                draw.line([p_hip, p_k, p_f], fill=(214, 51, 51, 255), width=2)
            for fx_b, fy_b in ((fx1, fy1), (fx2, fy2)):
                bx_e, by_e = x + (fx_b + 1.5) * d, foot_y + (fy_b + 0.4) * sc
                draw.ellipse([bx_e - 4.0 * sc, by_e - 2.0 * sc, bx_e + 4.0 * sc, by_e + 2.0 * sc], fill=hat_col + (255,))
                bt_x, bt_y = x + (fx_b + 4.8) * d, foot_y + (fy_b - 0.6) * sc
                draw.ellipse([bt_x - 1.2 * sc, bt_y - 1.2 * sc, bt_x + 1.2 * sc, bt_y + 1.2 * sc], fill=(245, 197, 66, 255))
        else:
            ty_s = foot_y - (8.5 + bob) * sc
            draw.line([(x - 2.5 * d, ty_s), (x + (-2.5 + stride) * d, foot_y - sc)], fill=(250, 247, 242, 255), width=4)
            draw.line([(x + 2.5 * d, ty_s), (x + (2.5 - stride) * d, foot_y - sc)], fill=(214, 51, 51, 255), width=3)
            for st in (stride, -stride):
                ex_s = x + (1.2 + st) * d
                draw.ellipse([ex_s - 4.2 * sc, foot_y - 2.2 * sc, ex_s + 4.2 * sc, foot_y + 1.8 * sc], fill=hat_col + (255,))
                bx_tip = x + (5.2 + st) * d
                draw.ellipse([bx_tip - 1.2 * sc, foot_y - 2.2 * sc, bx_tip + 1.2 * sc, foot_y], fill=(245, 197, 66, 255))

        if f > 0.12:
            bx_a, by_a = -3.5 - 8.2 * f, -13.0 + 10.5 * f
            draw.line([up(-3.2, -13.5), up(bx_a, by_a)], fill=tunic_col + (255,), width=4)
            draw.polygon(uoval(bx_a, by_a, 1.6, 1.6, 8), fill=(251, 211, 182, 255))

        draw.polygon([up(-7.8, 0), up(-6.2, -9), up(-5.2, -16.5), up(5.2, -16.5), up(6.5, -9), up(7.8, 0)], fill=tunic_col + (255,), outline=(24, 44, 29, 255))
        draw.polygon([up(-5.5, -16.5), up(-2.5, -13.5), up(0, -16.0), up(2.5, -13.5), up(5.5, -16.5)], fill=(250, 247, 242, 255))
        draw.polygon([up(-6.5, -6.5), up(6.5, -6.5), up(6.5, -4.1), up(-6.5, -4.1)], fill=(31, 29, 32, 255))
        draw.polygon([up(0.5 - 1.6, -7.2), up(0.5 + 1.6, -7.2), up(0.5 + 1.6, -3.8), up(0.5 - 1.6, -3.8)], fill=(245, 197, 66, 255))

        draw.polygon(uoval(0.5, -22.2, 5.4, 5.4), fill=(251, 211, 182, 255))
        draw.polygon([up(-3.8, -22.8), up(-8.8, -25.2), up(-3.5, -20.2)], fill=(251, 211, 182, 255))
        draw.polygon(uoval(2.6, -21.4, 1.3, 1.3, 8), fill=(242, 139, 139, 255))
        if f > 0.35:
            draw.line([up(1.6, -24.2), up(3.6, -23.1), up(1.6, -22.0)], fill=(30, 27, 29, 255), width=2)
            draw.polygon(uoval(3.0, -19.8, 1.0, 1.2, 8), fill=(201, 74, 74, 255))
        else:
            draw.polygon(uoval(3.1, -23.2, 1.1, 1.1, 8), fill=(30, 27, 29, 255))
            draw.polygon(uoval(3.4, -23.5, 0.4, 0.4, 6), fill=(255, 255, 255, 255))

        draw.polygon([up(-5.5, -25.5), up(-3 - f * 2.0, -35), up(-7.5 - f * 2.5, -36.5 + f * 2.0), up(2, -36), up(6.2, -25.5)], fill=hat_col + (255,), outline=(24, 44, 29, 255))
        draw.polygon(uoval(0.4, -26.0, 6.0, 1.9), fill=(252, 250, 246, 255))
        draw.polygon(uoval(-7.6 - f * 2.5, -36.2 + f * 2.0, 1.9, 1.9, 8), fill=(245, 197, 66, 255))

        if carry_ladder:
            l0, l1 = up(-22, -18), up(22, -14)
            self._draw_wooden_ladder(draw, l0[0], l0[1], l1[0], l1[1])

        arm_y = -22.5 if reach_up else (-11.5 - f * 9.5 if f > 0.25 else -11.5)
        draw.line([up(2.5, -14.0), up(9.5, arm_y)], fill=tunic_col + (255,), width=5)
        draw.polygon(uoval(9.8, arm_y, 1.6, 1.6, 8), fill=(251, 211, 182, 255))
        if carry_slot is not None:
            gp = up(12.0, arm_y + 2.5)
            self._draw_gift_box(draw, gp[0], gp[1], carry_slot[2], carry_slot[3], carry_slot[4], carry_slot[5], 0.78, carry_slot[6])

    def _draw_grinch(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        foot_y: float,
        direction: int = 1,
        walk_ph: float = 0.0,
        crouch: float = 0.0,
        pose: str = "sneak",
        grin_amt: float = 1.0,
        carry_slot: Optional[tuple] = None,
        bag_count: int = 0,
        look_back: bool = False,
        overlay_img: Optional[Image.Image] = None,
    ):
        """Draw the Dr. Seuss storybook Grinch (~108px tall): tall Z-bent shaggy green legs, high flared Santa coat, fine fur, curled brow & spindly claws."""
        d = 1.60 if direction >= 0 else -1.60
        tiptoe = pose in ("sneak", "sprint")
        stride = math.sin(walk_ph) * (4.8 if tiptoe else 3.2)
        lift_l = max(0.0, math.sin(walk_ph)) * (3.0 if tiptoe else 1.1)
        lift_r = max(0.0, -math.sin(walk_ph)) * (3.0 if tiptoe else 1.1)
        bob = abs(math.sin(walk_ph)) * (1.6 if tiptoe else 0.9)
        cr = crouch or 0.0

        draw.ellipse([x - 32, foot_y - 6, x + 32, foot_y + 7], fill=(12, 16, 12, 68))

        def gp_pt(lx: float, ly: float) -> Tuple[float, float]:
            return (x + lx * d, foot_y + ly * 1.60)

        def spik_poly(pt_fn, pts: List[Tuple[float, float]], col, outline=(184, 194, 206, 255), r_out: float = 1.8):
            cx_p = sum(p[0] for p in pts) / len(pts)
            cy_p = sum(p[1] for p in pts) / len(pts)
            base_pts = [pt_fn(p[0], p[1]) for p in pts]
            sc_f = 1.60
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                for s_i in range(4):
                    px = a[0] + (b[0] - a[0]) * (s_i / 4.0)
                    py = a[1] + (b[1] - a[1]) * (s_i / 4.0)
                    ox, oy = px - cx_p, py - cy_p
                    ol = math.hypot(ox, oy) or 1.0
                    cx0, cy0 = pt_fn(px + (ox / ol) * 0.35, py + (oy / ol) * 0.35)
                    rr = r_out * 0.72 * sc_f
                    draw.ellipse([cx0 - rr, cy0 - rr, cx0 + rr, cy0 + rr], fill=outline)
            draw.polygon(base_pts, fill=col)
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                for s_i in range(4):
                    px = a[0] + (b[0] - a[0]) * (s_i / 4.0)
                    py = a[1] + (b[1] - a[1]) * (s_i / 4.0)
                    cx0, cy0 = pt_fn(px, py)
                    rr = r_out * 0.64 * sc_f
                    draw.ellipse([cx0 - rr, cy0 - rr, cx0 + rr, cy0 + rr], fill=col)
                    if s_i % 2 == 1:
                        ox, oy = px - cx_p, py - cy_p
                        ol = math.hypot(ox, oy) or 1.0
                        ux, uy = ox / ol, oy / ol
                        draw.polygon([
                            pt_fn(px - uy * r_out * 0.36, py + ux * r_out * 0.36),
                            pt_fn(px + ux * r_out * 1.28, py + uy * r_out * 1.28),
                            pt_fn(px + uy * r_out * 0.36, py - ux * r_out * 0.36),
                        ], fill=col)

        # 1. Tall skinny Z-bent shaggy green legs + sleek curled red bell slippers
        hip_y = -25.5 - bob + cr * 3.0
        legs = [
            (-3.5, hip_y, 1.2 + stride * 0.5, -13.8 - lift_l * 0.4, -6.5 + stride * 0.85, -2.6 - lift_l, True),
            (2.0, hip_y, 8.0 - stride * 0.5, -14.5 - lift_r * 0.4, 0.5 - stride * 0.85, -2.4 - lift_r, False),
        ]
        for hx, hy, kx, ky, ax, ay, is_back in legs:
            dark_g = (74, 125, 30, 255) if is_back else (95, 158, 41, 255)
            lit_g = (89, 145, 38, 255) if is_back else (118, 186, 54, 255)
            ink_g = (36, 64, 14, 255)
            leg_poly = [
                gp_pt(hx - 2.0, hy), gp_pt(kx + 2.0, ky - 1.0), gp_pt(kx + 2.6, ky + 0.6),
                gp_pt(ax + 1.4, ay), gp_pt(ax - 1.5, ay), gp_pt(kx - 1.0, ky + 0.4), gp_pt(hx - 3.8, hy + 1.6),
            ]
            draw.polygon(leg_poly, fill=dark_g, outline=ink_g)
            draw.polygon([
                gp_pt(ax - 1.4, ay - 2.8), gp_pt(ax - 3.4, ay - 4.6), gp_pt(ax - 1.0, ay - 5.6),
                gp_pt(ax - 3.0, ay - 7.6), gp_pt(ax - 0.4, ay - 8.6), gp_pt(kx - 0.9, ky + 0.6),
            ], fill=lit_g)
            sx, sy = ax, ay + 2.4
            shoe_col = (168, 30, 30, 255) if is_back else (207, 37, 37, 255)
            shoe_poly = [
                gp_pt(sx - 3.5, sy), gp_pt(sx + 3.2, sy + 0.7), gp_pt(sx + 10.5, sy - 0.4),
                gp_pt(sx + 14.0, sy - 1.8), gp_pt(sx + 13.8, sy - 5.2), gp_pt(sx + 11.2, sy - 6.2),
                gp_pt(sx + 9.2, sy - 3.0), gp_pt(sx + 6.5, sy - 2.4), gp_pt(sx + 1.5, sy - 3.8), gp_pt(sx - 3.2, sy - 3.4),
            ]
            draw.polygon(shoe_poly, fill=shoe_col, outline=(74, 13, 13, 255))
            bx, by = gp_pt(sx + 11.2, sy - 6.2)
            draw.ellipse([bx - 2.0, by - 2.0, bx + 2.0, by + 2.0], fill=(255, 224, 71, 255), outline=(158, 120, 8, 255))
            spik_poly(gp_pt, [(sx - 3.4, sy - 3.4), (sx - 0.8, sy - 4.0), (sx + 1.6, sy - 3.8), (sx + 2.0, sy - 2.4), (sx - 0.8, sy - 2.2), (sx - 3.2, sy - 2.4)], (255, 255, 255, 255), r_out=1.05)

        # 2. High perched hunched torso pivot (~42-deg forward sneaky lean)
        lean = 0.42 + cr * 0.20
        ct, st = math.cos(lean), math.sin(lean)
        ox, oy = -0.5, hip_y + 1.0

        def up(lx: float, ly: float) -> Tuple[float, float]:
            rx = lx * ct - ly * st
            ry = lx * st + ly * ct
            return (x + (ox + rx) * d, foot_y + (oy + ry) * 1.60)

        def uoval(lx: float, ly: float, rx: float, ry: float, n: int = 12) -> List[Tuple[float, float]]:
            return [up(lx + math.cos(i * TAU / n) * rx, ly + math.sin(i * TAU / n) * ry) for i in range(n)]

        if bag_count > 0 or pose == "sprint":
            b_sc = min(1.85, 0.66 + bag_count * 0.18)
            sack_poly = [
                up(-12.5 - 1.0 * b_sc, -10.5 - 12.0 * b_sc),
                up(-12.5 - 12.5 * b_sc, -10.5 - 3.0 * b_sc),
                up(-12.5 - 11.0 * b_sc, -10.5 + 9.0 * b_sc),
                up(-12.5 - 2.0 * b_sc, -10.5 + 12.0 * b_sc),
                up(-12.5 + 7.5 * b_sc, -10.5 + 7.0 * b_sc),
                up(-12.5 + 8.0 * b_sc, -10.5 - 3.0 * b_sc),
                up(-12.5 + 3.0 * b_sc, -10.5 - 11.0 * b_sc),
            ]
            draw.polygon(sack_poly, fill=(139, 96, 54, 255), outline=(77, 49, 22, 255))
            draw.polygon(uoval(-12.5 - 4.0 * b_sc, -10.5 + 2.0 * b_sc, 3.8 * b_sc, 3.6 * b_sc), fill=(158, 113, 67, 255))
            draw.line([up(-12.5 - 3.2 * b_sc, -10.5 - 11.5 * b_sc), up(-12.5 + 2.8 * b_sc, -10.5 - 11.5 * b_sc)], fill=(201, 42, 42, 255), width=2)
            if bag_count > 0:
                draw.polygon([
                    up(-12.5 - 3.2 * b_sc, -10.5 - 17.0 * b_sc),
                    up(-12.5 + 1.8 * b_sc, -10.5 - 17.0 * b_sc),
                    up(-12.5 + 1.8 * b_sc, -10.5 - 12.2 * b_sc),
                    up(-12.5 - 3.2 * b_sc, -10.5 - 12.2 * b_sc),
                ], fill=(28, 126, 214, 255), outline=(20, 40, 80, 255))

        # 3. Flared Crimson Santa Coat + Wide Diagonal Black Belt + Feathery White Fur Trim
        coat_poly = [
            up(-16.0, -1.0), up(-14.2, -8.0), up(-11.5, -15.5), up(-7.2, -21.5),
            up(5.8, -22.8), up(9.5, -17.5), up(9.2, -8.0), up(8.2, -0.5), up(-3.5, 2.2),
        ]
        draw.polygon(coat_poly, fill=(201, 37, 37, 255), outline=(79, 13, 13, 255))
        draw.polygon([up(-13.2, -8.5), up(-2.5, -7.2), up(8.4, -9.5), up(8.7, -13.4), up(-2.5, -10.8), up(-11.6, -12.4)], fill=(27, 25, 30, 255), outline=(13, 12, 16, 255))
        spik_poly(up, [(-16.2, -1.2), (-10.0, 0.6), (-3.0, 1.1), (3.5, 0.6), (8.4, -0.6), (7.9, 1.8), (1.0, 2.5), (-7.5, 2.2), (-15.8, 1.2)], (255, 255, 255, 255), r_out=1.75)
        spik_poly(up, [(-7.0, -21.0), (-2.2, -23.0), (3.0, -23.4), (6.8, -21.4), (5.8, -18.6), (0.5, -19.2), (-6.0, -18.4)], (255, 255, 255, 255), r_out=1.65)

        # 4. Expressive Dr. Seuss Grinch Head + Curled Brow + Tall Crumpled Hat
        hx_dir = -1.0 if look_back else 1.0
        h_rot = -lean * 0.76
        ch, sh_ang = math.cos(h_rot), math.sin(h_rot)

        def hp(lx: float, ly: float) -> Tuple[float, float]:
            px, py = lx * hx_dir, ly
            rx = px * ch - py * sh_ang
            ry = px * sh_ang + py * ch
            return up(4.8 + rx, -24.2 + ry)

        def hoval(lx: float, ly: float, rx: float, ry: float, n: int = 12) -> List[Tuple[float, float]]:
            return [hp(lx + math.cos(i * TAU / n) * rx, ly + math.sin(i * TAU / n) * ry) for i in range(n)]

        head_poly = [
            hp(-5.2, 2.8), hp(-7.8, 1.4), hp(-5.2, -1.0), hp(-7.2, -3.2),
            hp(-4.2, -9.2), hp(1.5, -11.8), hp(8.6, -10.2), hp(13.8, -7.8),
            hp(16.0, -5.8), hp(14.2, -2.8), hp(12.2, 0.2), hp(7.4, 1.6), hp(2.0, 1.4), hp(-1.2, 2.9),
        ]
        draw.polygon(head_poly, fill=(97, 161, 43, 255), outline=(36, 64, 14, 255))
        draw.line([hp(1.4, -1.8), hp(-0.6, 0.8)], fill=(45, 80, 18, 255), width=1)
        draw.polygon(hoval(15.8, -5.8, 1.2, 0.85, 8), fill=(42, 74, 16, 255))
        g_c = 1.8 + max(0.0, min(1.0, grin_amt)) * 2.2
        draw.line([hp(14.0, -2.9), hp(9.4, -0.3), hp(4.4, -2.4 - g_c * 0.32)], fill=(29, 54, 10, 255), width=2)
        draw.polygon(hoval(9.6, -7.5, 2.35, 1.5, 10), fill=(245, 207, 56, 255), outline=(29, 51, 10, 255))
        draw.polygon(hoval(10.2, -7.4, 0.78, 1.15, 8), fill=(20, 16, 14, 255))
        draw.line([hp(6.4, -9.4), hp(9.6, -8.2), hp(12.6, -9.5)], fill=(22, 26, 18, 255), width=2)
        draw.line([hp(7.8, -9.9), hp(6.5, -12.8), hp(9.8, -12.6)], fill=(22, 26, 18, 255), width=2)

        spik_poly(hp, [(-6.8, -13.2), (-1.5, -15.6), (4.5, -15.6), (10.4, -13.2), (9.9, -11.4), (4.0, -13.0), (-1.8, -12.8), (-6.4, -11.2)], (255, 255, 255, 255), r_out=1.45)
        draw.polygon([hp(-4.8, -14.2), hp(-5.0, -22.2), hp(2.2, -27.2), hp(7.8, -22.0), hp(9.0, -14.0)], fill=(201, 37, 37, 255), outline=(87, 16, 16, 255))
        draw.polygon([hp(-3.6, -24.6), hp(-11.8, -25.2), hp(-13.8, -19.8), hp(-4.5, -21.2)], fill=(201, 37, 37, 255), outline=(87, 16, 16, 255))
        spik_poly(hp, [(-15.2, -20.8), (-12.6, -21.4), (-11.8, -18.2), (-14.2, -17.6)], (255, 255, 255, 255), r_out=1.55)

        # 5. Extended Crimson Sleeve + Crisp White Cuff + Spindly Green Fingers gripping front of gift
        hand_x, hand_y, f_ang = 16.5, -11.5, 0.0
        if pose == "peek":
            hand_x, hand_y, f_ang = 13.0, -20.5 + math.sin(walk_ph) * 1.5, -0.4
        elif pose == "shhh":
            hand_x, hand_y, f_ang = 12.5, -28.0, -0.9
        elif pose == "sneak":
            hand_x, hand_y, f_ang = 16.5, -14.5 + math.sin(walk_ph * 1.6) * 1.6, -0.15
        elif pose == "sprint":
            hand_x, hand_y, f_ang = -6.0, -19.5, -2.2

        sleeve_poly = [up(-0.5, -19.5), up(3.8, -19.2), up(hand_x - 2.0, hand_y - 1.6), up(hand_x - 3.4, hand_y + 2.2), up(1.2, -11.8)]
        draw.polygon(sleeve_poly, fill=(201, 37, 37, 255), outline=(79, 13, 13, 255))
        spik_poly(up, [(hand_x - 4.0, hand_y - 2.4), (hand_x - 1.2, hand_y - 2.4), (hand_x - 0.9, hand_y + 2.6), (hand_x - 3.8, hand_y + 2.6)], (255, 255, 255, 255), r_out=1.45)

        cf, sf = math.cos(f_ang), math.sin(f_ang)
        def fp(lx: float, ly: float) -> Tuple[float, float]:
            return up((hand_x - 0.2) + lx * cf - ly * sf, hand_y + lx * sf + ly * cf)

        if carry_slot is not None:
            gp_c = fp(7.8, 6.8)
            self._draw_gift_box(draw, gp_c[0], gp_c[1], carry_slot[2], carry_slot[3], carry_slot[4], carry_slot[5], 0.70, carry_slot[6], -0.22, overlay_img)
        hand_poly = [
            fp(0.0, -1.6), fp(2.8, -5.8), fp(3.9, -5.4), fp(2.7, -1.4),
            fp(9.8, -1.5), fp(10.0, -0.7), fp(3.6, -0.1),
            fp(10.8, 0.9), fp(10.6, 1.7), fp(3.5, 1.2),
            fp(9.4, 3.2), fp(9.0, 3.9), fp(2.4, 2.3), fp(0.0, 2.0),
        ]
        draw.polygon(hand_poly, fill=(99, 166, 43, 255), outline=(36, 64, 14, 255))

    def _draw_uguisu(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        y: float,
        scale: float = 1.56,
        direction: int = 1,
        pitch: float = 0.0,
        wing_val: Optional[float] = None,
    ):
        """Draw a plump olive-moss Uguisu (Japanese Bush Warbler) silently hopping on Feb budding branches."""
        d = scale if direction >= 0 else -scale
        cp, sp = math.cos(pitch), math.sin(pitch)

        def pt(lx: float, ly: float) -> Tuple[float, float]:
            return x + (lx * cp - ly * sp) * d, y + (lx * sp + ly * cp) * scale

        def oval(cx: float, cy: float, rx: float, ry: float, ang: float = 0.0) -> List[Tuple[float, float]]:
            ca, sa = math.cos(ang), math.sin(ang)
            return [pt(cx + rx * math.cos(k) * ca - ry * math.sin(k) * sa, cy + rx * math.cos(k) * sa + ry * math.sin(k) * ca) for k in (i * TAU / 12 for i in range(12))]

        if wing_val is None:
            draw.line([pt(-1.8, 3.6), pt(-3.2, 8.0), pt(-1.2, 8.4)], fill=(43, 38, 32, 255), width=2)
            draw.line([pt(2.0, 3.6), pt(0.8, 8.0), pt(2.8, 8.4)], fill=(43, 38, 32, 255), width=2)
        draw.polygon([pt(-6.5, 0.4), pt(-16.8, 3.2), pt(-14.2, -1.6)], fill=(75, 92, 43, 255), outline=(35, 43, 20, 255))
        draw.polygon(oval(0.0, 0.0, 8.6, 5.5, -0.10), fill=(99, 120, 59, 255), outline=(35, 43, 20, 255))
        draw.polygon(oval(2.0, 1.8, 5.6, 3.4, -0.06), fill=(236, 231, 207, 255))
        draw.polygon(oval(6.0, -3.6, 4.4, 4.4), fill=(109, 131, 66, 255), outline=(35, 43, 20, 255))
        draw.line([pt(2.8, -5.2), pt(9.2, -5.0)], fill=(235, 230, 207, 255), width=2)
        draw.polygon(oval(7.6, -3.8, 1.25, 1.25), fill=(24, 22, 20, 255))
        draw.polygon(oval(7.9, -4.1, 0.42, 0.42), fill=(255, 255, 255, 255))
        draw.polygon([pt(10.0, -4.2), pt(14.0, -3.1), pt(9.9, -2.2)], fill=(61, 53, 44, 255))
        if wing_val is None:
            draw.polygon(oval(-1.4, -0.5, 6.0, 2.5, -0.16), fill=(82, 101, 48, 255), outline=(35, 43, 20, 255))
        else:
            wy = wing_val * 11.5
            draw.polygon([pt(2.0, -0.8), pt(-5.0, wy - 2.2), pt(-12.0, wy), pt(-7.0, wy * 0.45 + 2.0), pt(-3.5, 1.2)], fill=(89, 110, 52, 255), outline=(35, 43, 20, 255))

    def _draw_swallow(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        y: float,
        scale: float = 1.50,
        direction: int = 1,
        pitch: float = 0.0,
        wing_val: Optional[float] = None,
    ):
        """Draw a streamlined Barn Swallow (Tsubame) swooping through April Sakura Fubuki petals."""
        d = scale if direction >= 0 else -scale
        cp, sp = math.cos(pitch), math.sin(pitch)

        def pt(lx: float, ly: float) -> Tuple[float, float]:
            return x + (lx * cp - ly * sp) * d, y + (lx * sp + ly * cp) * scale

        def oval(cx: float, cy: float, rx: float, ry: float, ang: float = 0.0) -> List[Tuple[float, float]]:
            ca, sa = math.cos(ang), math.sin(ang)
            return [pt(cx + rx * math.cos(k) * ca - ry * math.sin(k) * sa, cy + rx * math.cos(k) * sa + ry * math.sin(k) * ca) for k in (i * TAU / 12 for i in range(12))]

        draw.polygon([pt(-6.0, 0.0), pt(-20.5, -3.2), pt(-11.8, 0.5), pt(-19.8, 4.6), pt(-6.0, 1.5)], fill=(28, 37, 65, 255), outline=(14, 19, 36, 255))
        draw.polygon(oval(0.0, 0.0, 9.2, 4.4, -0.08), fill=(36, 49, 84, 255), outline=(14, 19, 36, 255))
        draw.polygon(oval(1.5, 1.8, 6.5, 2.7, -0.04), fill=(251, 246, 236, 255))
        draw.polygon(oval(7.2, -2.2, 4.0, 4.0), fill=(36, 49, 84, 255), outline=(14, 19, 36, 255))
        draw.polygon(oval(8.2, -0.8, 2.8, 2.2, -0.10), fill=(184, 74, 42, 255))
        draw.polygon(oval(8.6, -2.5, 1.15, 1.15), fill=(18, 18, 22, 255))
        draw.polygon([pt(10.8, -2.8), pt(14.5, -1.8), pt(10.6, -1.0)], fill=(38, 40, 48, 255))
        wy = (wing_val if wing_val is not None else 0.35) * 14.5
        draw.polygon([pt(3.2, -1.2), pt(-3.5, wy - 2.6), pt(-15.5, wy), pt(-7.5, wy * 0.4 + 2.0), pt(-3.8, 1.0)], fill=(28, 37, 65, 255), outline=(14, 19, 36, 255))

    @staticmethod
    def _eval_butterfly_loop(
        pts: List[Tuple[float, float]],
        t_norm: float,
        phase_shift: float,
        sip_idx: int,
        b_idx: int,
    ) -> Tuple[float, float, int, float, float]:
        """Evaluate closed Catmull-Rom spline + multi-harmonic wing flutter; bit-exact at t_norm=0 and 1."""
        def cat_pt(t_raw: float) -> Tuple[float, float]:
            t = t_raw % 1.0
            if sip_idx >= 0:
                tc, dw = sip_idx / float(len(pts)), 0.075
                d = ((t - tc + 1.5) % 1.0) - 0.5
                if abs(d) < dw:
                    s = d / dw
                    t = (tc + (s * s * s * 0.68 + s * 0.32) * dw) % 1.0
            n = len(pts)
            f = t * n
            i1 = int(f) % n
            lt = f - math.floor(f)
            p0, p1, p2, p3 = pts[(i1 - 1) % n], pts[i1], pts[(i1 + 1) % n], pts[(i1 + 2) % n]
            t2 = lt * lt
            t3 = t2 * lt
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * lt + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * lt + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            k1, k2 = 5 + b_idx * 2, 7 + b_idx * 2
            x += math.sin(t * TAU * k1 + b_idx * 1.9) * 8.5
            y += math.cos(t * TAU * k2 + b_idx * 1.3) * 5.8
            return x, y

        u0 = (t_norm + phase_shift) % 1.0
        px, py = cat_pt(u0)
        p_next, p_prev = cat_pt(u0 + 0.006), cat_pt(u0 - 0.006)
        vx, vy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        paused = sip_idx >= 0 and math.hypot(vx, vy) < 2.2
        flap_freq = 7 + (b_idx % 5)
        flap = (0.36 + 0.36 * abs(math.sin(u0 * TAU * 4.0 + b_idx))) if paused else (0.22 + 0.78 * abs(math.cos(u0 * TAU * flap_freq + b_idx * 1.1)))
        direction = 1 if (paused or vx >= 0.0) else -1
        tilt = -0.12 if paused else max(-0.42, min(0.42, math.atan2(vy, abs(vx) + 0.5) * 0.55))
        return px, py, direction, tilt, flap

    @staticmethod
    def _draw_butterfly(
        draw: ImageDraw.ImageDraw,
        bfx: float,
        bfy: float,
        flap: float,
        col_main: Tuple[int, int, int, int],
        col_dot: Tuple[int, int, int, int],
        scale: float = 1.0,
    ):
        """Draw a fluttering spring pollinator butterfly."""
        for side in (-1, 1):
            wx = side * flap * 13.5 * scale
            draw.polygon(
                [(bfx, bfy), (bfx + wx, bfy - 11 * scale), (bfx + wx * 1.08, bfy + 2 * scale), (bfx + wx * 0.45, bfy + 7 * scale)],
                fill=col_main,
                outline=(44, 22, 10, 230),
            )
            draw.ellipse([bfx + wx * 0.55 - 1.8 * scale, bfy - 5.2 * scale, bfx + wx * 0.55 + 1.8 * scale, bfy - 1.6 * scale], fill=col_dot)
        draw.ellipse([bfx - 1.5 * scale, bfy - 4.6 * scale, bfx + 1.5 * scale, bfy + 4.6 * scale], fill=(43, 29, 20, 255))

    @staticmethod
    def _draw_honeybee(draw: ImageDraw.ImageDraw, x: float, y: float, direction: int, wing_flap: float):
        """Draw a tiny fuzzy golden honeybee pollinating spring cherry blossoms."""
        d = 1.12 if direction >= 0 else -1.12
        draw.ellipse([x - 4.4, y - 8.6 - wing_flap * 2.5, x + 2.0, y - 0.5], fill=(235, 248, 255, 195), outline=(160, 190, 220, 180))
        draw.ellipse([x - 1.5, y - 7.6 + wing_flap * 1.5, x + 3.8, y], fill=(235, 248, 255, 195), outline=(160, 190, 220, 180))
        draw.ellipse([x - 5.8, y - 3.8, x + 5.8, y + 3.8], fill=(245, 159, 0, 255), outline=(43, 29, 20, 255))
        draw.rectangle([x - 3.2, y - 3.2, x - 1.6, y + 3.2], fill=(35, 27, 22, 255))
        draw.rectangle([x - 0.4, y - 3.4, x + 1.2, y + 3.4], fill=(35, 27, 22, 255))
        draw.ellipse([x + 4.8 * d - 2.4, y - 2.6, x + 4.8 * d + 2.4, y + 2.2], fill=(35, 27, 22, 255))

    @staticmethod
    def _draw_bonbori_lantern(draw: ImageDraw.ImageDraw, x: float, ground_y: float):
        """Draw a cozy Hanami Bonbori paper lantern beside the pot in dark mode."""
        draw.ellipse([x - 11, ground_y - 2, x + 11, ground_y + 4], fill=(12, 10, 14, 85))
        draw.line([(x, ground_y), (x, ground_y - 24)], fill=(74, 48, 30, 255), width=3)
        draw.line([(x - 7, ground_y), (x, ground_y - 8), (x + 7, ground_y)], fill=(74, 48, 30, 255), width=2)
        for gr, ga in ((34, 14), (26, 22), (19, 34), (13, 52)):
            draw.ellipse([x - gr, ground_y - 34 - gr, x + gr, ground_y - 34 + gr], fill=(255, 210, 145, ga))
        draw.polygon(
            [(x - 7.5, ground_y - 43), (x + 7.5, ground_y - 43), (x + 9.5, ground_y - 34), (x + 7.5, ground_y - 25), (x - 7.5, ground_y - 25), (x - 9.5, ground_y - 34)],
            fill=(255, 242, 222, 255),
            outline=(61, 38, 22, 255),
        )
        draw.rectangle([x - 7.2, ground_y - 43, x + 7.2, ground_y - 39.6], fill=(247, 131, 172, 255))
        draw.rectangle([x - 7.2, ground_y - 28.4, x + 7.2, ground_y - 25.0], fill=(247, 131, 172, 255))
        draw.rectangle([x - 8.5, ground_y - 45.2, x + 8.5, ground_y - 42.8], fill=(44, 29, 19, 255))
        draw.rectangle([x - 8.5, ground_y - 25.2, x + 8.5, ground_y - 23.0], fill=(44, 29, 19, 255))

    def _draw_seasonal_visitors(
        self,
        canvas: Image.Image,
        t_norm: float,
        sway_px: float,
        winter_mode: Optional[str] = None,
        spring_month: Optional[int] = None,
    ):
        """Draw spring pollinators/birds (Feb/Mar/Apr), summer Yamagara family, and winter Santa/Elves."""
        t_norm = t_norm % 1.0
        vis_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(vis_img)
        grown = self._get_grown_points()

        # 1. Summer: Woven nest + Yamagara bird family (May: pair/eggs; June: chicks/feeding; July+: 6 birds)
        if self.state.season == "summer" and self.state.contrib >= 10 and self.state.streak >= 5 and self.state.inactive < 6 and grown:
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
            v2u = (t_norm + 0.25) % 1.0
            feed_b = 1.0 if (stage == 6 and 0.30 <= v2u <= 0.60) else 0.0
            self._draw_bird_nest(draw, nx, ny, stage, t_norm, feed_b)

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
                bx, by, d, ptc, wg = self._bird_perch_hop(t_norm, (nx - 25, ny - 3), gp(min(3, len(perches) - 1)), mid_ax, 22.0)
                self._draw_mejiro_bird(draw, bx, by, scale=1.60, direction=d, pitch=ptc, wing_val=wg)
                vis = self._bird_visit_loop((t_norm + 0.15) % 1.0, (self.cw + 75.0, 125.0), (nx + 25, ny - 3), (-75.0, 75.0), t_norm, "twig")
                if vis:
                    self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.58, direction=vis[2], pitch=vis[3], wing_val=vis[4], carry=vis[5])
            elif stage == 6:
                bx, by, d, ptc, wg = self._bird_perch_hop(t_norm, (nx - 25, ny - 4), gp(min(1, len(perches) - 1)), mid_ax, 24.0)
                self._draw_mejiro_bird(draw, bx, by, scale=1.62, direction=d, pitch=ptc, wing_val=wg)
                vis = self._bird_visit_loop(v2u, (-75.0, 285.0), (nx + 25, ny - 4), (self.cw + 75.0, 70.0), t_norm, "food")
                if vis:
                    self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.60, direction=vis[2], pitch=vis[3], wing_val=vis[4], carry=vis[5])
            else:
                st = self.state.streak
                n_fam = 6 if st >= 40 else (5 if st >= 30 else (4 if st >= 20 else (3 if st >= 12 else (2 if st >= 7 else 1))))
                if n_fam >= 1:
                    bx, by, d, ptc, wg = self._bird_perch_hop(t_norm, gp(0), gp(1), mid_ax, 24.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.62, direction=d, pitch=ptc, wing_val=wg)
                if n_fam >= 2:
                    vis = self._bird_visit_loop((t_norm + 0.16) % 1.0, (-75.0, 205.0), gp(4), (self.cw + 75.0, 65.0), t_norm)
                    if vis:
                        self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.58, direction=vis[2], pitch=vis[3], wing_val=vis[4])
                if n_fam >= 3:
                    bx, by, d, ptc, wg = self._bird_perch_hop((t_norm + 0.56) % 1.0, gp(2), gp(4), mid_ax, 26.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.54, direction=d, pitch=ptc, wing_val=wg)
                if n_fam >= 4:
                    vis = self._bird_visit_loop((t_norm + 0.92) % 1.0, (self.cw + 75.0, 85.0), gp(0), (-75.0, 355.0), t_norm)
                    if vis:
                        self._draw_mejiro_bird(draw, vis[0], vis[1], scale=1.44, direction=vis[2], pitch=vis[3], wing_val=vis[4], juvenile=True)
                if n_fam >= 5:
                    bx, by, d, ptc, wg = self._bird_perch_hop((t_norm + 0.30) % 1.0, gp(5), gp(3), mid_ax, 26.0)
                    self._draw_mejiro_bird(draw, bx, by, scale=1.48, direction=d, pitch=ptc, wing_val=wg, juvenile=True)
                if n_fam >= 6:
                    a5 = t_norm * TAU
                    rx5 = min(365.0, self.cw * 0.35)
                    fx5 = mid_ax + math.sin(a5) * rx5
                    fy5 = 148.0 + math.sin(2.0 * a5) * 74.0 - math.cos(a5) * 30.0
                    vx5 = math.cos(a5) * rx5
                    vy5 = 2.0 * math.cos(2.0 * a5) * 74.0 + math.sin(a5) * 30.0
                    p5 = max(-0.42, min(0.42, math.atan2(vy5, abs(vx5) + 1.0) * 0.65))
                    wing5 = 0.24 if math.cos(a5 * 4.0) > 0.35 else math.sin(t_norm * TAU * 10.0)
                    self._draw_mejiro_bird(draw, fx5, fy5, scale=1.40, direction=(1 if vx5 >= 0 else -1), pitch=p5, wing_val=wing5, juvenile=True)

        # 2. Winter (Nov/Dec/Jan): Larger varied-size holiday gifts + Santa (walk/rope/sleigh) + Elves OR Storybook Grinch heist
        if self.state.season == "winter" and self.state.contrib >= 10:
            mx0 = M + self.ax + 13
            pot_top_y = M + self.ay + 24
            ground_y = M + self.ph - 8
            gift_slots = [
                (mx0 - 213, ground_y + 1, 72, 34, (201, 42, 42), (245, 197, 66), "stripe", 715.0, 0.0),
                (mx0 - 251, ground_y - 11, 34, 52, (43, 122, 61), (250, 240, 202), "dots", 703.0, 0.0),
                (mx0 + 203, ground_y + 2, 70, 34, (28, 126, 214), (255, 212, 59), "solid", 716.0, 0.0),
                (mx0 + 241, ground_y - 11, 34, 52, (201, 42, 42), (255, 255, 255), "dots", 703.0, 0.0),
                (mx0 - 113, ground_y + 8, 50, 28, (28, 126, 214), (255, 212, 59), "stripe", 722.0, 0.0),
                (mx0 + 47, ground_y - 2, 38, 34, (43, 122, 61), (250, 240, 202), "dots", 712.0, 0.0),
                (mx0 - 133, pot_top_y - 10, 35, 24, (224, 49, 49), (255, 212, 59), "stripe", 596.0, 0.0),
                (mx0 - 87, pot_top_y + 15, 37, 23, (230, 119, 0), (255, 243, 191), "solid", 621.0, -0.04),
                (mx0 - 5, ground_y + 13, 58, 26, (12, 166, 120), (255, 243, 191), "stripe", 727.0, 0.0),
                (mx0 - 69, ground_y + 26, 38, 25, (201, 42, 42), (255, 255, 255), "dots", 740.0, -0.05),
                (mx0 + 69, pot_top_y - 5, 30, 28, (25, 113, 194), (255, 255, 255), "dots", 601.0, 0.0),
                (mx0 - 225, ground_y - 33, 42, 36, (230, 119, 0), (248, 249, 250), "solid", 715.25, -0.04),
                (mx0 + 9, pot_top_y + 17, 38, 20, (201, 42, 42), (255, 212, 59), "stripe", 623.0, 0.04),
                (mx0 + 141, pot_top_y + 6, 40, 28, (47, 158, 68), (255, 243, 191), "dots", 612.0, 0.0),
                (mx0 - 39, pot_top_y - 8, 29, 25, (43, 138, 62), (255, 212, 59), "solid", 598.0, 0.0),
                (mx0 - 51, ground_y - 3, 34, 40, (156, 54, 181), (255, 212, 59), "solid", 711.0, 0.0),
                (mx0 - 157, pot_top_y + 8, 40, 23, (217, 72, 15), (255, 243, 191), "dots", 614.0, -0.05),
                (mx0 + 251, ground_y + 19, 46, 27, (43, 122, 61), (250, 240, 202), "dots", 733.0, 0.04),
                (mx0 + 83, pot_top_y + 14, 34, 23, (240, 140, 0), (255, 255, 255), "solid", 620.0, 0.05),
                (mx0 - 271, ground_y + 19, 42, 26, (25, 113, 194), (255, 255, 255), "stripe", 733.0, -0.05),
                (mx0 - 17, ground_y - 13, 36, 23, (240, 140, 0), (255, 255, 255), "solid", 727.25, 0.04),
                (mx0 - 95, pot_top_y - 8, 24, 19, (174, 62, 201), (255, 255, 255), "solid", 621.25, -0.06),
                (mx0 + 27, ground_y + 27, 36, 22, (230, 119, 0), (255, 243, 191), "solid", 741.0, 0.05),
                (mx0 + 87, ground_y + 10, 40, 31, (181, 23, 158), (255, 212, 59), "stripe", 724.0, 0.0),
                (mx0 + 207, ground_y - 32, 46, 25, (156, 54, 181), (255, 212, 59), "stripe", 716.25, -0.03),
                (mx0 + 145, pot_top_y - 22, 28, 20, (201, 42, 42), (255, 212, 59), "stripe", 612.25, 0.05),
                (mx0 - 189, ground_y + 22, 36, 22, (245, 159, 0), (155, 28, 28), "dots", 736.0, 0.06),
                (mx0 + 167, ground_y + 22, 36, 23, (224, 49, 49), (255, 243, 191), "stripe", 736.0, -0.05),
                (mx0 - 151, pot_top_y - 15, 26, 23, (25, 113, 194), (255, 255, 255), "solid", 614.25, 0.05),
                (mx0 - 219, ground_y - 69, 25, 20, (12, 166, 120), (255, 243, 191), "solid", 715.5, 0.06),
            ]
            n_gifts = min(len(gift_slots), 8 + self.state.streak // 4 + (2 if self.state.contrib >= 300 else 0))
            inact = self.state.inactive
            seed_sum = sum(ord(c) for c in self.state.username) + self.state.contrib
            hidden_idxs = set()
            wt = t_norm
            act_slot_idx = None
            targets_override = None

            if inact >= 10 and winter_mode in (None, "grinch"):
                is_grinch = True
                team_big = False
                w_mode = "grinch"
                steal_count = n_gifts
            elif winter_mode is not None:
                is_grinch = (winter_mode == "grinch")
                team_big = (winter_mode == "team")
                w_mode = "walk" if team_big else ("sleigh" if winter_mode == "sleigh" else winter_mode)
                if not is_grinch:
                    steal_count = 0
                elif inact >= 6:
                    steal_count = min(n_gifts, 2)
                elif n_gifts <= 3:
                    steal_count = 1
                else:
                    steal_count = 2 if (seed_sum % 2 == 0) else 1
            else:
                # 4-act Winter timeline (54s @ 270f/5fps): 6s Sleigh -> 7s gap -> 6s Rope -> 7s gap -> 6s Team -> 7s gap -> 6s Grinch -> 9s gap (2s head + 7s tail)
                i_a, i_b, i_c = n_gifts - 3, n_gifts - 2, n_gifts - 1
                if t_norm < 0.037:
                    wt = 0.99
                    is_grinch, team_big, w_mode = False, False, "walk"
                    hidden_idxs.update((i_a, i_b, i_c))
                elif t_norm < 0.148:
                    wt = (t_norm - 0.037) / 0.111
                    is_grinch, team_big, w_mode = False, False, "sleigh"
                    act_slot_idx = i_a
                    hidden_idxs.update((i_b, i_c))
                    if wt < 0.52:
                        hidden_idxs.add(i_a)
                elif t_norm < 0.278:
                    wt = 0.99
                    is_grinch, team_big, w_mode = False, False, "walk"
                    hidden_idxs.update((i_b, i_c))
                elif t_norm < 0.389:
                    wt = (t_norm - 0.278) / 0.111
                    is_grinch, team_big, w_mode = False, False, "rope"
                    act_slot_idx = i_b
                    hidden_idxs.add(i_c)
                    if wt < 0.52:
                        hidden_idxs.add(i_b)
                elif t_norm < 0.519:
                    wt = 0.99
                    is_grinch, team_big, w_mode = False, False, "walk"
                    hidden_idxs.add(i_c)
                elif t_norm < 0.630:
                    wt = (t_norm - 0.519) / 0.111
                    is_grinch, team_big, w_mode = False, True, "walk"
                    act_slot_idx = i_c
                    if wt < 0.72:
                        hidden_idxs.add(i_c)
                elif t_norm < 0.759:
                    wt = 0.99
                    is_grinch, team_big, w_mode = False, False, "walk"
                elif t_norm < 0.870:
                    wt = (t_norm - 0.759) / 0.111
                    is_grinch, team_big, w_mode = True, False, "grinch"
                    steal_count = 3
                    targets_override = [i_a, i_b, i_c]
                else:
                    wt = 0.99
                    is_grinch, team_big, w_mode = True, False, "grinch"
                    steal_count = 3
                    targets_override = [i_a, i_b, i_c]
                    hidden_idxs.update((i_a, i_b, i_c))

            if is_grinch:
                if targets_override is not None:
                    win_span = 0.48
                    for k, g_idx in enumerate(targets_override):
                        thr = 0.47 if len(targets_override) == 1 else (0.30 + (k + 0.55) * (win_span / float(len(targets_override))))
                        if wt >= thr:
                            hidden_idxs.add(g_idx)
                elif steal_count <= 2:
                    if steal_count >= 1 and wt >= 0.47:
                        hidden_idxs.add(n_gifts - 1)
                    if steal_count >= 2 and wt >= 0.65:
                        hidden_idxs.add(n_gifts - 2)
                else:
                    win_span = 0.48
                    for k in range(steal_count):
                        if wt >= 0.30 + (k + 0.55) * (win_span / float(steal_count)):
                            hidden_idxs.add(n_gifts - 1 - k)
                vis_slots = [slot for idx_g, slot in enumerate(gift_slots[:n_gifts]) if idx_g not in hidden_idxs]
            else:
                if winter_mode is not None and team_big and wt < 0.72:
                    hidden_idxs.add(min(12, n_gifts - 1))
                vis_slots = [slot for idx_g, slot in enumerate(gift_slots[:n_gifts]) if idx_g not in hidden_idxs]
            vis_slots.sort(key=lambda s: s[7])
            for slot in vis_slots:
                self._draw_gift_box(draw, slot[0], slot[1], slot[2], slot[3], slot[4], slot[5], 1.0, slot[6], slot[8], vis_img)

            # Wooden ladder + Santa (walk / rope / sleigh) + Elves OR Storybook Grinch heist
            if wt < 0.96:
                foot_y = ground_y + 10
                if is_grinch:
                    if targets_override is not None:
                        targets_g = [gift_slots[idx_g] for idx_g in targets_override]
                    else:
                        targets_g = [gift_slots[n_gifts - 1 - k] for k in range(steal_count)]
                    t1_g = targets_g[0]
                    t2_g = targets_g[1] if steal_count >= 2 else t1_g
                    g_flip = (seed_sum % 2 == 1)
                    g_start = float(self.cw + 100) if g_flip else -100.0
                    g_stop = max(float(mx0 + 68), float(t1_g[0]) + 42.0) if g_flip else min(float(mx0 - 72), float(t1_g[0]) - 42.0)
                    g_end = g_start
                    g_dir = -1 if g_flip else 1
                    g_walk = wt * TAU * 7.0
                    g_crouch, g_pose, g_grin, g_carry, g_look = 0.12, "sneak", 0.6, None, False
                    if steal_count <= 2:
                        bag_cnt = (1 if wt >= 0.47 else 0) + (1 if (steal_count >= 2 and wt >= 0.65) else 0)
                        if wt < 0.24:
                            q1 = wt / 0.24
                            gx = g_start + (g_stop - g_start) * (1.0 - (1.0 - q1) ** 2.0)
                            g_crouch, g_pose, g_grin = 0.18, "sneak", 0.55
                        elif wt < 0.38:
                            q2 = (wt - 0.24) / 0.14
                            gx = g_stop
                            g_crouch, g_grin = 0.35, 1.0
                            g_pose = "shhh" if q2 < 0.55 else "peek"
                            g_dir = 1 if t1_g[0] >= gx else -1
                        elif wt < 0.56:
                            q3 = (wt - 0.38) / 0.18
                            grab_x = float(t1_g[0]) + (-30.0 if t1_g[0] >= g_stop else 30.0)
                            gx = g_stop + (grab_x - g_stop) * min(1.0, q3 / 0.50) if q3 < 0.50 else grab_x
                            g_dir = 1 if t1_g[0] >= gx else -1
                            g_pose, g_crouch, g_grin = "grab", (0.25 if q3 < 0.50 else 0.15), 1.0
                            g_carry = t1_g if (0.50 <= q3 < 0.78) else None
                        elif wt < 0.74:
                            q4 = (wt - 0.56) / 0.18
                            prev_x = float(t1_g[0]) + (-30.0 if t1_g[0] >= g_stop else 30.0)
                            if steal_count >= 2:
                                grab2_x = float(t2_g[0]) + (-30.0 if t2_g[0] >= prev_x else 30.0)
                                gx = prev_x + (grab2_x - prev_x) * min(1.0, q4 / 0.45) if q4 < 0.45 else grab2_x
                                g_dir = 1 if t2_g[0] >= gx else -1
                                g_pose = "sneak" if q4 < 0.45 else "grab"
                                g_crouch, g_grin = (0.25 if q4 < 0.45 else 0.15), 1.0
                                g_carry = t2_g if (0.45 <= q4 < 0.78) else None
                            else:
                                gx, g_pose, g_crouch, g_grin = prev_x, "peek", 0.12, 1.0
                                g_dir = 1 if g_flip else -1
                        else:
                            q5 = (wt - 0.74) / 0.22
                            depart_x = (float(t2_g[0]) + (-30.0 if t2_g[0] >= g_stop else 30.0)) if steal_count >= 2 else (float(t1_g[0]) + (-30.0 if t1_g[0] >= g_stop else 30.0))
                            gx = depart_x + (g_end - depart_x) * (q5 ** 2.0)
                            g_dir = 1 if g_end >= depart_x else -1
                            g_pose, g_walk, g_crouch, g_grin, g_look = "sprint", wt * TAU * 12.0, 0.22, 1.0, (q5 < 0.55)
                    else:
                        win_span = 0.48
                        bag_cnt = sum(1 for k in range(steal_count) if wt >= 0.30 + (k + 0.55) * (win_span / float(steal_count)))
                        if wt < 0.20:
                            q1 = wt / 0.20
                            gx = g_start + (g_stop - g_start) * (1.0 - (1.0 - q1) ** 2.0)
                            g_crouch, g_pose, g_grin = 0.18, "sneak", 0.6
                        elif wt < 0.30:
                            q2 = (wt - 0.20) / 0.10
                            gx, g_crouch, g_grin = g_stop, 0.35, 1.0
                            g_pose = "shhh" if q2 < 0.55 else "peek"
                            g_dir = 1 if t1_g[0] >= gx else -1
                        elif wt < 0.78:
                            seg_len = win_span / float(steal_count)
                            rel = (wt - 0.30) / seg_len
                            k_idx = min(steal_count - 1, int(rel))
                            k_sub = rel - k_idx
                            cur_t = targets_g[k_idx]
                            prev_s = targets_g[k_idx - 1] if k_idx > 0 else None
                            prev_x = float(prev_s[0]) + (-28.0 if prev_s[0] >= g_stop else 28.0) if prev_s else g_stop
                            grab_x = float(cur_t[0]) + (-28.0 if cur_t[0] >= prev_x else 28.0)
                            if k_sub < 0.45:
                                gx = prev_x + (grab_x - prev_x) * (k_sub / 0.45)
                                g_pose, g_walk, g_crouch = "sneak", wt * TAU * (8.5 + steal_count * 0.4), 0.22
                            else:
                                gx, g_pose, g_crouch = grab_x, "grab", 0.16
                                g_carry = cur_t if k_sub < 0.82 else None
                            g_dir = 1 if cur_t[0] >= gx else -1
                            g_grin = 1.0
                        else:
                            q5 = (wt - 0.78) / 0.18
                            last_s = targets_g[-1]
                            depart_x = float(last_s[0]) + (-28.0 if last_s[0] >= g_stop else 28.0)
                            gx = depart_x + (g_end - depart_x) * (q5 ** 2.0)
                            g_dir = 1 if g_end >= depart_x else -1
                            g_pose, g_walk, g_crouch, g_grin, g_look = "sprint", wt * TAU * 13.0, 0.24, 1.0, (q5 < 0.55)
                    self._draw_grinch(draw, gx, foot_y + 5, g_dir, g_walk, g_crouch, g_pose, g_grin, g_carry, bag_cnt, g_look, vis_img)
                else:
                    l_bot_x, l_top_x = mx0 + 191.0, mx0 + 155.0
                    l_bot_y, l_top_y = float(foot_y - 2), float(pot_top_y - 3)
                    if not team_big and 0.20 <= wt <= 0.74:
                        self._draw_wooden_ladder(draw, l_bot_x, l_bot_y, l_top_x, l_top_y)

                    s_front = (mx0 + 60.0) if team_big else (mx0 - 65.0)
                    s_drop = 0.72 if team_big else 0.52
                    s_slot = None if team_big else (gift_slots[act_slot_idx] if act_slot_idx is not None else gift_slots[2])
                    if w_mode == "rope":
                        rope_x, front_x = mx0 - 295.0, s_front
                        s_bend, s_wave, s_walk, s_carry = 0.0, None, 0.0, (s_slot if wt < s_drop else None)
                        if wt < 0.28:
                            qr = wt / 0.28
                            sy = -75.0 + (foot_y + 75.0) * (1.0 - (1.0 - qr) ** 2.0)
                            sx = rope_x + math.sin(qr * TAU) * 5.0
                            s_wave = "rope"
                            self._draw_festive_rope(draw, rope_x, 0.0, sx + 12.0, sy - 81.0)
                        elif wt < 0.66:
                            q2 = (wt - 0.28) / 0.38
                            self._draw_festive_rope(draw, rope_x, 0.0, rope_x + math.sin(q2 * TAU) * 3.0, foot_y - 102.0)
                            sy = foot_y
                            if q2 < 0.24:
                                sx, s_walk = rope_x + (front_x - rope_x) * (q2 / 0.24), wt * TAU * 6.0
                            elif q2 < 0.76:
                                sx = front_x
                                s_bend = math.sin(((q2 - 0.24) / 0.31) * math.pi) if q2 < 0.55 else 0.0
                                s_wave = wt * TAU * 8.0 if q2 >= 0.58 else None
                            else:
                                sx, s_walk = front_x + (rope_x - front_x) * ((q2 - 0.76) / 0.24), wt * TAU * 6.0
                        else:
                            qo = (wt - 0.66) / 0.30
                            sy = foot_y - (foot_y + 90.0) * (qo ** 2.0)
                            sx = rope_x + math.sin(qo * TAU) * 5.0
                            s_wave = "rope"
                            self._draw_festive_rope(draw, rope_x, 0.0, sx + 12.0, sy - 81.0)
                        self._draw_santa_claus(draw, sx, sy, 1, s_walk, s_bend, s_wave, s_carry)
                    elif w_mode == "sleigh":
                        sl_start_x, sl_park_x, sl_end_x = -210.0, mx0 - 447.0, float(self.cw + 240)
                        if wt < 0.30:
                            qs = wt / 0.30
                            es = 1.0 - (1.0 - qs) ** 2.0
                            sl_x = sl_start_x + (sl_park_x - sl_start_x) * es
                            sl_y = 75.0 + (foot_y - 75.0) * es - math.sin(qs * math.pi) * 90.0
                            self._draw_reindeer_sleigh(draw, sl_x, sl_y, 1, 0.18 * (1.0 - qs), wt * TAU * 5.0, True)
                        elif wt < 0.66:
                            self._draw_reindeer_sleigh(draw, sl_park_x, foot_y, 1, 0.0, 0.0, False)
                            qm = (wt - 0.30) / 0.36
                            st_front = s_front
                            walk_p = qm / 0.25 if qm < 0.25 else ((1.0 - qm) / 0.25 if qm > 0.75 else 1.0)
                            walk_x = sl_park_x + (st_front - sl_park_x) * walk_p
                            b_st = math.sin(((qm - 0.25) / 0.37) * math.pi) if 0.25 <= qm <= 0.62 else 0.0
                            w_st = wt * TAU * 8.0 if 0.64 < qm < 0.85 else None
                            self._draw_santa_claus(draw, walk_x, foot_y, 1, (wt * TAU * 6.0 if (qm < 0.25 or qm > 0.75) else 0.0), b_st, w_st, s_slot if wt < s_drop else None)
                        else:
                            qe = (wt - 0.66) / 0.30
                            ee = qe ** 2.0
                            sl_x = sl_park_x + (sl_end_x - sl_park_x) * ee
                            sl_y = foot_y + (55.0 - foot_y) * ee - math.sin(qe * math.pi) * 85.0
                            self._draw_reindeer_sleigh(draw, sl_x, sl_y, 1, -0.26, wt * TAU * 5.0, True)
                    else:
                        s_start, s_stop, s_end = -95.0, s_front, float(self.cw + 95)
                        if wt < 0.28:
                            q = wt / 0.28
                            sx = s_start + (s_stop - s_start) * (1.0 - (1.0 - q) ** 2.0)
                            s_bend, s_wave, s_carry = 0.0, None, s_slot
                        elif wt < 0.68:
                            q2 = (wt - 0.28) / 0.40
                            sx = s_stop
                            s_bend = math.sin((q2 / 0.56) * math.pi) if (s_slot and q2 < 0.56) else 0.0
                            s_wave = wt * TAU * 8.0 if (q2 >= 0.60 or not s_slot) else None
                            s_carry = s_slot if q2 < 0.52 else None
                        else:
                            q3 = (wt - 0.68) / 0.28
                            sx = s_stop + (s_end - s_stop) * (q3 ** 2.0)
                            s_bend, s_wave, s_carry = 0.0, (wt * TAU * 8.0 if q3 < 0.22 else None), None
                        self._draw_santa_claus(draw, sx, foot_y, 1, wt * TAU * 6.0, s_bend, s_wave, s_carry)

                    if team_big:
                        big_slot = gift_slots[act_slot_idx] if act_slot_idx is not None else gift_slots[min(12, n_gifts - 1)]
                        start_cx, trip_cx, place_cx, exit_cx = float(self.cw + 130), mx0 + 350.0, float(big_slot[0]), float(self.cw + 130)
                        sep = big_slot[2] * 0.5 + 14.0
                        box_y, box_tilt, reach_both, fall_amt = float(big_slot[1]), 0.0, False, 0.0
                        e1y = e2y = foot_y
                        e1d, e2d, e1w, e2w = 1, -1, 0.0, 0.0
                        if wt < 0.28:
                            qa = wt / 0.28
                            cx = start_cx + (trip_cx - start_cx) * (1.0 - (1.0 - qa) ** 2.0)
                            box_y = foot_y - 22.0 + abs(math.sin(wt * TAU * 4.5)) * 3.0
                            box_tilt = math.sin(wt * TAU * 4.5) * 0.07
                            e1x, e2x = cx - sep, cx + sep
                            e1w, e2w = wt * TAU * 8.0, wt * TAU * 8.0 + 1.5
                        elif wt < 0.45:
                            qf = (wt - 0.28) / 0.17
                            spraw = math.sin(min(1.0, qf / 0.40) * math.pi * 0.5)
                            cx = trip_cx
                            fall_amt = spraw
                            drop_f = min(1.0, qf / 0.35)
                            bnc = abs(math.sin(qf * math.pi * 3.0)) * 11.0 * (1.0 - qf) if qf < 0.55 else 0.0
                            box_y = (foot_y - 22.0) + 22.0 * drop_f - bnc
                            box_tilt = 0.20 * (1.0 - qf * 0.4) * math.sin(drop_f * math.pi * 0.5 + 0.4)
                            e1x, e2x = cx - sep - spraw * 16.0, cx + sep + spraw * 16.0
                            e1w, e2w = wt * TAU * 5.0, wt * TAU * 5.0 + 1.2
                            if qf < 0.65:
                                for pf in range(6):
                                    pa = pf * TAU / 6.0 + 0.3
                                    pr = qf * 36.0
                                    draw.ellipse([cx + math.cos(pa) * pr - 4.0, foot_y - 6.0 - abs(math.sin(pa)) * pr * 0.45 - 4.0, cx + math.cos(pa) * pr + 4.0, foot_y - 6.0 - abs(math.sin(pa)) * pr * 0.45 + 4.0], fill=(255, 255, 255, int(180 * (1.0 - qf / 0.65))))
                            if qf > 0.22:
                                for st_i in range(2):
                                    sx_star = (e1x - 6.0 if st_i == 0 else e2x + 6.0) + math.cos(wt * TAU * 7.0 + st_i * 2.0) * 8.0
                                    sy_star = foot_y - 44.0 + math.sin(wt * TAU * 7.0 + st_i * 2.0) * 4.0
                                    draw.ellipse([sx_star - 3.0, sy_star - 3.0, sx_star + 3.0, sy_star + 3.0], fill=(255, 212, 59, 255))
                        elif wt < 0.62:
                            qu = (wt - 0.45) / 0.17
                            stand, lift = min(1.0, qu / 0.55), max(0.0, (qu - 0.55) / 0.45)
                            cx = trip_cx
                            fall_amt = 1.0 - stand
                            box_y = foot_y - 22.0 * lift
                            box_tilt = 0.12 * (1.0 - lift)
                            e1x, e2x = cx - sep - (1.0 - stand) * 16.0, cx + sep + (1.0 - stand) * 16.0
                        elif wt < 0.72:
                            qk = (wt - 0.62) / 0.10
                            cx = trip_cx + (place_cx - trip_cx) * (1.0 - (1.0 - qk) ** 2.0)
                            lower = (qk - 0.65) / 0.35 if qk > 0.65 else 0.0
                            box_y = (foot_y - 22.0) + (float(big_slot[1]) - (foot_y - 22.0)) * lower
                            box_tilt = big_slot[8] * lower
                            e1x, e2x = cx - sep - lower * 6.0, cx + sep + lower * 6.0
                            e1w = (wt * TAU * 8.0) if qk < 0.65 else 0.0
                            e2w = (wt * TAU * 8.0 + 1.5) if qk < 0.65 else 0.0
                        elif wt < 0.82:
                            qh = (wt - 0.72) / 0.10
                            cx = place_cx
                            e1x, e2x = cx - sep - 10.0, cx + sep + 10.0
                            reach_both = True
                            hop = abs(math.sin(qh * math.pi)) * 14.0
                            e1y = e2y = foot_y - hop
                        else:
                            qo = (wt - 0.82) / 0.14
                            ex = place_cx + (exit_cx - place_cx) * (qo ** 2.0)
                            cx = place_cx
                            e1x, e2x = ex - 14.0, ex + 14.0
                            e1d = e2d = 1
                            e1w, e2w = wt * TAU * 9.0, wt * TAU * 9.0 + 1.8

                        if wt < 0.72:
                            self._draw_gift_box(draw, cx, box_y, big_slot[2], big_slot[3], big_slot[4], big_slot[5], 1.0, big_slot[6], box_tilt, vis_img)
                        self._draw_elf(draw, e1x, e1y, e1d, e1w, (201, 42, 42), (43, 122, 61), reach_both, None, False, fall_amt)
                        self._draw_elf(draw, e2x, e2y, e2d, e2w, (43, 122, 61), (201, 42, 42), reach_both, None, False, fall_amt)
                    else:
                        e1_start, e1_stop, e1_end = float(self.cw + 75), l_bot_x + 18.0, -75.0
                        if wt < 0.20:
                            q1 = wt / 0.20
                            e1x = e1_start + (e1_stop - e1_start) * (1.0 - (1.0 - q1) ** 2.0)
                        elif wt <= 0.74:
                            e1x = e1_stop
                        else:
                            q1o = (wt - 0.74) / 0.22
                            e1x = e1_stop + (e1_end - e1_stop) * (q1o ** 2.0)
                        e1_carry_lad = wt < 0.20 or wt > 0.74
                        self._draw_elf(draw, e1x, foot_y, -1, wt * TAU * 8.0, (201, 42, 42), (43, 122, 61), 0.20 <= wt <= 0.74, None, e1_carry_lad)

                        e2_start, e2_base, e2_end = float(self.cw + 125), l_bot_x - 10.0, -125.0
                        if wt < 0.24:
                            qc = wt / 0.24
                            e2x = e2_start + (e2_base - e2_start) * (1.0 - (1.0 - qc) ** 2.0)
                            e2y, e2_walk, e2_reach = foot_y, wt * TAU * 8.0, False
                        elif wt < 0.44:
                            climb = ((wt - 0.24) / 0.20) * 0.72
                            e2x = l_bot_x + (l_top_x - l_bot_x) * climb + 4.0
                            e2y = l_bot_y + (l_top_y - l_bot_y) * climb
                            e2_walk, e2_reach = climb * 30.0, False
                        elif wt < 0.56:
                            climb = 0.72
                            e2x = l_bot_x + (l_top_x - l_bot_x) * climb + 4.0
                            e2y = l_bot_y + (l_top_y - l_bot_y) * climb
                            e2_walk, e2_reach = 0.0, True
                        elif wt < 0.72:
                            climb = 0.72 * (1.0 - (wt - 0.56) / 0.16)
                            e2x = l_bot_x + (l_top_x - l_bot_x) * climb + 4.0
                            e2y = l_bot_y + (l_top_y - l_bot_y) * climb
                            e2_walk, e2_reach = climb * 30.0, False
                        else:
                            qo = (wt - 0.72) / 0.24
                            e2x = e2_base + (e2_end - e2_base) * (qo ** 2.0)
                            e2y, e2_walk, e2_reach = foot_y, wt * TAU * 8.0, False
                        e2_gift = gift_slots[1] if (winter_mode is not None and wt < 0.52) else None
                        self._draw_elf(draw, e2x, e2y, -1, e2_walk, (43, 122, 61), (201, 42, 42), e2_reach, e2_gift)

        # 3. Spring (Feb: Uguisu; Mar: landing Butterflies, Bees & Bonbori/Sun; Apr: Swooping Swallows & Butterfly)
        if self.state.season == "spring" and self.state.contrib >= 10 and self.state.streak >= 5 and self.state.inactive < 6 and grown:
            spr_m = spring_month if spring_month in (2, 3, 4) else (datetime.now().month if datetime.now().month in (2, 3, 4) else 3)

            def to_spr(pt: Tuple[float, float], y_off: float = -10.0) -> Tuple[float, float]:
                return M + pt[0] + sway_px * (1.0 - pt[1] / 520.0), M + pt[1] + self._droop_px(pt[0], pt[1]) + y_off

            spr_zones = [
                [p for p in grown if p[0] < self.ax - 210 and 300 < p[1] < 410],
                [p for p in grown if self.ax - 210 <= p[0] < self.ax - 65 and 165 < p[1] < 245],
                [p for p in grown if self.ax - 65 <= p[0] <= self.ax + 65 and 60 < p[1] < 145],
                [p for p in grown if self.ax + 20 <= p[0] <= self.ax + 130 and 205 < p[1] < 290],
                [p for p in grown if self.ax + 145 < p[0] <= self.ax + 290 and 145 < p[1] < 235],
            ]
            s_perches = [to_spr(sorted(z, key=lambda p: p[1])[0]) for z in spr_zones if z]
            if not s_perches:
                s_perches = [to_spr(grown[0])]
            mid_ax = M + self.ax

            def gps(i: int) -> Tuple[float, float]:
                return s_perches[i % len(s_perches)]

            if spr_m == 2:
                ux, uy, ud, upt, uwg = self._bird_perch_hop(t_norm, gps(0), gps(min(1, len(s_perches) - 1)), mid_ax, 22.0)
                self._draw_uguisu(draw, ux, uy, scale=1.56, direction=ud, pitch=upt, wing_val=uwg)
            elif self.state.streak >= 10:
                if spr_m == 3 and self.state.background == "dark":
                    self._draw_bonbori_lantern(draw, M + self.ax - 226.0, M + self.ph - 5.0)
                sx_sc = min(1.0, self.cw / 1080.0)
                sy_sc = min(1.0, self.ch / 770.0)
                mx = M + self.ax
                p_c, p_r = gps(min(2, len(s_perches) - 1)), gps(min(4, len(s_perches) - 1))
                b_specs = [
                    ([(mx - 58 * sx_sc, 56 * sy_sc), (p_c[0], min(205 * sy_sc, p_c[1] - 6)), (mx + 225 * sx_sc, 118 * sy_sc), (mx + 255 * sx_sc, 220 * sy_sc), (mx + 38 * sx_sc, 176 * sy_sc), (mx - 235 * sx_sc, 198 * sy_sc)], 0.00, 1, (0, 153, 255, 245), (231, 245, 255, 245), 1.24),
                    ([(mx + 215 * sx_sc, 195 * sy_sc), (mx + 145 * sx_sc, 58 * sy_sc), (p_r[0], min(225 * sy_sc, p_r[1] - 6)), (mx - 25 * sx_sc, 112 * sy_sc), (mx - 250 * sx_sc, 165 * sy_sc), (mx - 125 * sx_sc, 68 * sy_sc)], 0.42, 2, (255, 72, 0, 245), (255, 243, 191, 245), 1.16),
                ]
                for bi, (pts_b, ph_b, sip_b, c_a, c_b, sc_b) in enumerate(b_specs):
                    bx_i, by_i, _, _, fl_i = self._eval_butterfly_loop(pts_b, t_norm, ph_b, sip_b, bi)
                    self._draw_butterfly(draw, bx_i, by_i, fl_i, c_a, c_b, sc_b)
                if spr_m == 3:
                    hb_a, hb_b = gps(min(1, len(s_perches) - 1)), gps(min(4, len(s_perches) - 1))
                    bh1, bh2 = t_norm * TAU * 2.0, (t_norm + 0.5) * TAU * 2.0
                    w_bee = math.sin(t_norm * TAU * 16.0)
                    self._draw_honeybee(draw, hb_a[0] + math.cos(bh1) * 24.0, hb_a[1] + math.sin(bh1 * 2.0) * 12.0, -1 if math.sin(bh1) > 0 else 1, w_bee)
                    self._draw_honeybee(draw, hb_b[0] + math.cos(bh2) * 22.0, hb_b[1] + math.sin(bh2 * 2.0) * 11.0, -1 if math.sin(bh2) > 0 else 1, -w_bee)
                else:
                    sw1 = self._bird_visit_loop(t_norm, (-75.0, 175.0), gps(min(4, len(s_perches) - 1)), (self.cw + 75.0, 85.0), t_norm)
                    if sw1:
                        self._draw_swallow(draw, sw1[0], sw1[1], scale=1.52, direction=sw1[2], pitch=sw1[3], wing_val=sw1[4])
                    sw2 = self._bird_visit_loop((t_norm + 0.52) % 1.0, (self.cw + 75.0, 135.0), gps(min(1, len(s_perches) - 1)), (-75.0, 255.0), t_norm)
                    if sw2:
                        self._draw_swallow(draw, sw2[0], sw2[1], scale=1.46, direction=sw2[2], pitch=sw2[3], wing_val=sw2[4])

        canvas.alpha_composite(vis_img)

    def _draw_festive_lights(self, canvas: Image.Image, t_norm: float, sway: float, sway_px: float):
        """Draw fairy lights with harmonic twinkle and specular rim reflections."""
        light_img = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(light_img)

        inact = self.state.inactive
        pwr = max(0.20, 1.0 - (inact / 13.0) * 0.72)
        dead_thresh = max(0.0, (inact - 1.5) / 14.0 * 0.60)
        now = t_norm * max(1, int(round((self.state.frames * max(20, int(round(1000.0 / max(1, self.state.fps) / 10.0)) * 10) / 1000.0) / 6.4))) * TAU
        for i, p in enumerate(self.lights):
            is_dead = inact > 1 and (((p["ph"] * 997.0 + i * 37.0) % 1.0) < dead_thresh)
            s_tw = math.sin(now * p["spd"] + p["ph"])
            tw = ((s_tw - 0.10) / 0.90) ** 1.6 if s_tw > 0.10 else 0.0
            b = (0.76 + 0.28 * s_tw) * pwr
            droop = self._droop_px(p["x"], p["y"])
            lx = M + p["x"] + sway_px * (1.0 - p["y"] / 520.0)
            ly = M + p["y"] + droop
            c = p["c"]

            if is_dead:
                draw.ellipse([lx - 1.8, ly - 1.8, lx + 1.8, ly + 1.8], fill=(max(20, c[0] // 4), max(20, c[1] // 4), max(20, c[2] // 4), 120))
                continue

            # Outer halo and vibrant jewel backing (contrasts sharply even against thick white snow)
            r_outer = max(5.5, 14.5 * b)
            r_inner = max(4.8, 8.6 * b)
            draw.ellipse([lx - r_outer, ly - r_outer, lx + r_outer, ly + r_outer], fill=(c[0], c[1], c[2], int(95 * b)))
            draw.ellipse([lx - r_inner, ly - r_inner, lx + r_inner, ly + r_inner], fill=(c[0], c[1], c[2], min(240, max(145, int(215 * b)))))

            # Live Demo 4-point starlight flare & colored diagonal rays on twinkling bulbs
            flare = max(0.32 if (i % 2 == 0 and inact < 8) else 0.0, tw) * pwr
            if flare > 0.14:
                gl = (7.6 + 8.8 * flare)
                dgl = gl * 0.58
                draw.line([(lx - dgl, ly - dgl), (lx + dgl, ly + dgl)], fill=(c[0], c[1], c[2], min(245, max(165, int(225 * flare)))), width=2)
                draw.line([(lx - dgl, ly + dgl), (lx + dgl, ly - dgl)], fill=(c[0], c[1], c[2], min(245, max(165, int(225 * flare)))), width=2)
                draw.line([(lx - gl, ly), (lx + gl, ly)], fill=(255, 255, 255, min(255, max(175, int(248 * flare)))), width=2 if flare > 0.50 else 1)
                draw.line([(lx, ly - gl), (lx, ly + gl)], fill=(255, 255, 255, min(255, max(175, int(248 * flare)))), width=2 if flare > 0.50 else 1)

            # High-contrast saturated jewel rim + bright filament center
            draw.ellipse([lx - 5.4, ly - 5.4, lx + 5.4, ly + 5.4], fill=(max(0, c[0] // 3), max(0, c[1] // 3), max(0, c[2] // 3), 220))
            draw.ellipse([lx - 4.6, ly - 4.6, lx + 4.6, ly + 4.6], fill=(c[0], c[1], c[2], 255))
            draw.ellipse([lx - 2.1, ly - 2.1, lx + 2.1, ly + 2.1], fill=(255, 255, 255, 255))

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
