"""
Animator and GIF Encoder for Sakura Bonsai.
Compiles procedural frames into looping animated GIFs and PNG snapshots.
"""

import os
from typing import List, Optional
from PIL import Image

from .models import BonsaiState
from .renderer import BonsaiRenderer

def render_bonsai_gif(state: BonsaiState, output_path: str) -> str:
    """Render a complete looping animated GIF of Sakura Bonsai."""
    renderer = BonsaiRenderer(state)
    frames: List[Image.Image] = []

    num_frames = state.frames
    for i in range(num_frames):
        t_norm = i / float(num_frames)
        frame = renderer.render_frame(t_norm)

        # Convert frame for GIF encoding:
        # If transparent, quantize with transparency; else RGB
        if state.background == "transparent":
            # Pillow palette conversion with alpha preservation
            alpha = frame.split()[3]
            frame_rgb = frame.convert("RGB")
            frame_p = frame_rgb.convert("P", palette=Image.Palette.ADAPTIVE, colors=255)
            # Mask out transparent pixels
            mask = Image.eval(alpha, lambda a: 255 if a <= 128 else 0)
            frame_p.paste(255, mask)
            frame_p.info["transparency"] = 255
            frames.append(frame_p)
        else:
            frames.append(frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))

    # Align frame duration to GIF 10ms centiseconds so playback matches real-time demo speed
    duration_ms = max(20, int(round(1000.0 / max(1, state.fps) / 10.0)) * 10)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=duration_ms,
        loop=0,
        disposal=2 if state.background == "transparent" else 1,
        optimize=True
    )
    return output_path

def render_bonsai_png(state: BonsaiState, output_path: str) -> str:
    """Render a single still PNG snapshot of the bonsai."""
    renderer = BonsaiRenderer(state)
    frame = renderer.render_frame(0.0)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    frame.save(output_path, format="PNG", optimize=True)
    return output_path
