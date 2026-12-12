"""Assemble a PNG sequence in numeric order for a local review."""
import argparse
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pattern", help="FFmpeg image sequence, e.g. build/frame-%04d.png")
    parser.add_argument("output")
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    if args.fps < 1:
        parser.error("fps must be positive")
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-framerate", str(args.fps),
                    "-i", args.pattern, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", args.output], check=True)


if __name__ == "__main__":
    main()
