"""
Command Line Interface for Sakura Bonsai.
"""

import sys
import os
import argparse
import json
import logging

from .models import BonsaiState, resolve_season
from .collector import GitHubCollector
from .animator import render_bonsai_gif, render_bonsai_png

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("sakura_bonsai")

def main():
    parser = argparse.ArgumentParser(
        prog="sakura-bonsai",
        description="🌸 Sakura Bonsai: A living, breathing GitHub activity bonsai tree for your profile README."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. render command
    p_render = subparsers.add_parser("render", help="Render an animated GIF or still PNG")
    p_render.add_argument("--user", "-u", type=str, default="bonsai-user", help="GitHub username")
    p_render.add_argument("--token", "-t", type=str, default=None, help="GitHub Personal Access Token (or GITHUB_TOKEN env var)")
    p_render.add_argument("--output", "-o", type=str, default="bonsai.gif", help="Output GIF or PNG path")
    p_render.add_argument("--theme", type=str, default="Tokoname", help="Pot theme (Tokoname, Natural, Dark, etc.)")
    p_render.add_argument("--pack", "-p", type=str, default="default", help="Art pack name or custom directory path (default, code, minimal, or path)")
    p_render.add_argument("--contrib", "-c", type=int, default=None, help="Override total contributions")
    p_render.add_argument("--streak", type=int, default=None, help="Override commit streak")
    p_render.add_argument("--inactive", "-i", type=int, default=None, help="Override inactive days")
    p_render.add_argument("--festive", action="store_true", default=None, help="Enable festive fairy lights")
    p_render.add_argument("--no-festive", dest="festive", action="store_false", help="Disable festive fairy lights")
    p_render.add_argument("--bg", type=str, default="transparent", choices=["transparent", "dark", "light"], help="Background style")
    p_render.add_argument("--scale", type=float, default=1.0, help="Scale factor (e.g. 0.52 for crisp README size)")
    p_render.add_argument("--frames", "-f", type=int, default=66, help="Number of animation frames in looping GIF")
    p_render.add_argument("--fps", type=int, default=5, help="Frames per second")
    p_render.add_argument("--still", action="store_true", help="Render a still PNG instead of GIF")
    p_render.add_argument("--strict", action="store_true", help="Fail if live GitHub stats cannot be fetched (disallow mock fallback)")

    # 2. collect command
    p_collect = subparsers.add_parser("collect", help="Fetch and inspect GitHub contribution stats")
    p_collect.add_argument("--user", "-u", type=str, required=True, help="GitHub username")
    p_collect.add_argument("--token", "-t", type=str, default=None, help="GitHub token")
    p_collect.add_argument("--output", "-o", type=str, default=None, help="Output JSON path")
    p_collect.add_argument("--strict", action="store_true", help="Fail if live GitHub stats cannot be fetched (disallow mock fallback)")

    # 3. demo command
    p_demo = subparsers.add_parser("demo", help="Generate sample animations for all 4 seasons")
    p_demo.add_argument("--dir", "-d", type=str, default="examples", help="Output directory")

    args = parser.parse_args()

    if args.command == "collect":
        collector = GitHubCollector(token=args.token)
        stats = collector.collect(args.user, allow_mock=not args.strict)
        output_json = json.dumps(stats, indent=2)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(output_json)
            logger.info(f"Saved stats to {args.output}")
        else:
            print(output_json)

    elif args.command == "render":
        # Collect stats if username provided and no explicit overrides
        contrib = args.contrib
        streak = args.streak
        inactive = args.inactive
        longest_streak = 0
        consistency_pct = 0.0
        data_source = "manual"
        langs = {}

        if contrib is None or streak is None:
            collector = GitHubCollector(token=args.token)
            logger.info(f"Fetching GitHub stats for @{args.user}...")
            stats = collector.collect(args.user, allow_mock=not args.strict)
            if contrib is None:
                contrib = stats.get("contrib", 450)
            if streak is None:
                streak = stats.get("streak", 25)
            if inactive is None:
                inactive = stats.get("inactive", 0)
            longest_streak = stats.get("longest_streak", 0)
            consistency_pct = stats.get("consistency_pct", 0.0)
            data_source = stats.get("source", "unknown")
            langs = stats.get("languages", {})
            if stats.get("is_fallback"):
                logger.warning(f"⚠️ Using fallback stats ({data_source}): {stats.get('warning', '')}")

        state = BonsaiState(
            username=args.user,
            contrib=contrib,
            streak=streak,
            longest_streak=longest_streak,
            consistency_pct=consistency_pct,
            inactive=inactive or 0,
            data_source=data_source,
            season="auto",
            theme=args.theme,
            pack=args.pack,
            festive=args.festive,
            background=args.bg,
            scale=args.scale,
            frames=args.frames,
            fps=args.fps,
            languages=langs
        )

        logger.info(
            f"🌸 Bonsai: @{state.username} | {state.stage_name} | Contrib: {state.contrib} | "
            f"Streak: {state.streak}d (Best: {state.longest_streak}d, Consistency: {state.consistency_pct}%) | "
            f"Inactive: {state.inactive}d | Season: {state.season.title()} | Theme: {state.theme} | Source: {state.data_source}"
        )

        if args.still or args.output.lower().endswith(".png"):
            out = render_bonsai_png(state, args.output)
            logger.info(f"✅ Rendered still PNG: {out}")
        else:
            out = render_bonsai_gif(state, args.output)
            logger.info(f"✅ Rendered looping GIF: {out}")

    elif args.command == "demo":
        out_dir = args.dir
        os.makedirs(out_dir, exist_ok=True)
        seasons = ["spring", "summer", "autumn", "winter"]
        for s in seasons:
            festive = True if s == "winter" else False
            st = BonsaiState(
                username="demo-user",
                contrib=900,
                streak=90,
                inactive=0,
                season=s,
                festive=festive,
                frames=128 if s == "winter" else 64,
                fps=10,
                scale=0.55,
                background="transparent"
            )
            out_file = os.path.join(out_dir, f"sample_{s}.gif")
            logger.info(f"Generating {s} demo -> {out_file}...")
            render_bonsai_gif(st, out_file)
        logger.info(f"🎉 Demo complete! All seasons generated in {out_dir}")

if __name__ == "__main__":
    main()
