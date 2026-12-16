"""Render Bridge V5 fixed entry point for Atelier Wave 2 & Wave 3 showcase scenes.

Invoked by Render Bridge V5 (``atelier-python-v1``) as:
    blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
        --python build_scene.py -- --out <output_dir>
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys


def _ensure_repo_on_path():
    root = str(Path(__file__).resolve().parent)
    if root not in sys.path:
        sys.path.insert(0, root)


def parse_args(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Build Atelier Wave 3 / Wave 2 Render Bridge scene.")
    parser.add_argument("--out", required=True, type=Path, help="Output directory for scene.blend & qualification.json")
    parser.add_argument(
        "--preset",
        default="crimson_vanguard",
        choices=["crimson_vanguard", "wave2_action_showcase", "wave2_vertical_reel"],
        help="Render Bridge preset",
    )
    parser.add_argument("--fps", type=int, default=None, help="Override timeline FPS")
    parser.add_argument("--no-exr", action="store_true", help="Disable MultiLayer EXR compositor output node")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic terrain/VFX seed")
    return parser.parse_args(argv)


def main(argv=None):
    _ensure_repo_on_path()
    args = parse_args(argv)
    if args.preset == "crimson_vanguard":
        from studio.wave3_crimson_vanguard import build_crimson_vanguard_scene

        qualification = build_crimson_vanguard_scene(
            args.out,
            fps=args.fps or 24,
            enable_exr=not args.no_exr,
            seed=args.seed,
            save_blend=True,
        )
    else:
        from studio.wave2_render_bridge import build_wave2_showcase_scene

        qualification = build_wave2_showcase_scene(
            args.out,
            preset=args.preset,
            fps=args.fps,
            enable_exr=not args.no_exr,
            seed=args.seed,
            save_blend=True,
        )
    print(
        f"RENDER BRIDGE BUILD OK: preset={qualification['preset']} "
        f"frames={qualification['frame_start']}-{qualification['frame_end']} "
        f"camera={qualification['camera']} exr={qualification['exr_configured']}",
        flush=True,
    )
    return qualification


if __name__ == "__main__":
    main()
