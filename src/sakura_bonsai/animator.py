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
    raw_frames: List[Image.Image] = []
    num_frames = max(1, state.frames)
    for i in range(num_frames):
        t_norm = i / float(num_frames)
        raw_frames.append(renderer.render_frame(t_norm))

    # Build a shared global palette across representative frames to cut GIF size & prevent flicker
    sample_idxs = sorted({0, num_frames // 4, num_frames // 2, (3 * num_frames) // 4})
    sample_idxs = [idx for idx in sample_idxs if idx < len(raw_frames)]
    cols = 2 if len(sample_idxs) > 1 else 1
    rows = 2 if len(sample_idxs) > 2 else 1
    rw, rh = renderer.cw, renderer.ch
    sheet = Image.new("RGB", (rw * cols, rh * rows))
    for k, idx in enumerate(sample_idxs):
        sheet.paste(raw_frames[idx].convert("RGB"), ((k % cols) * rw, (k // cols) * rh))
    pal_count = 255 if state.background == "transparent" else 256
    shared_pal = sheet.quantize(colors=pal_count, method=Image.Quantize.MEDIANCUT)

    frames: List[Image.Image] = []
    for frame in raw_frames:
        if state.background == "transparent":
            alpha = frame.split()[3]
            frame_p = frame.convert("RGB").quantize(palette=shared_pal, dither=Image.Dither.NONE)
            mask = Image.eval(alpha, lambda a: 255 if a <= 128 else 0)
            frame_p.paste(255, mask)
            frame_p.info["transparency"] = 255
            frames.append(frame_p)
        else:
            frames.append(frame.convert("RGB").quantize(palette=shared_pal, dither=Image.Dither.NONE))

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
