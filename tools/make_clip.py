"""Makes a GIF of the pictures that the scene recorder saved, and an MP4 too when ffmpeg is installed.

    python tools/make_clip.py                  the newest clip
    python tools/make_clip.py "<folder>"       that clip
    options: --width 480   smaller GIF    --fps 15   another speed    --colors 128   smaller file

The pictures are in screenshots/sumoScenes in the user folder of BeamNG, "Open its folder" in the recorder shows it.
Needs Pillow (pip install pillow). How to make the pictures: docs/scene-recorder.md
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

CLIPS = os.path.join(os.environ.get("LOCALAPPDATA", ""), "BeamNG", "BeamNG.drive", "current", "screenshots", "sumoScenes")


def frames_of(folder):
    return sorted(glob.glob(os.path.join(glob.escape(folder), "[0-9][0-9][0-9][0-9].png")))


def newest(root):
    folders = [f for f in glob.glob(os.path.join(root, "*")) if os.path.isdir(f) and frames_of(f)]
    return max(folders, default=None)  # their names start with the date


def make_gif(files, target, fps, width, colors):
    pictures = []
    for file in files:
        with Image.open(file) as image:
            image = image.convert("RGB")
            if width and width < image.width:
                image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
            pictures.append(image)
    # one palette for all pictures, or the colours flicker
    step = max(1, len(pictures) // 8)
    sample = pictures[::step][:8]
    sheet = Image.new("RGB", (sample[0].width, sample[0].height * len(sample)))
    for i, image in enumerate(sample):
        sheet.paste(image, (0, i * image.height))
    palette = sheet.quantize(colors)
    pictures = [image.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG) for image in pictures]
    # a GIF counts in steps of 10 ms, at least 20
    pictures[0].save(target, save_all=True, append_images=pictures[1:], duration=max(20, round(100 / fps) * 10), loop=0, optimize=False)


def make_mp4(folder, target, fps):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(folder, "%04d.png"),
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", target], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?")
    parser.add_argument("--fps", type=float)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--colors", type=int, default=256, choices=range(2, 257), metavar="2-256")
    options = parser.parse_args()
    folder = options.folder or newest(CLIPS)
    files = frames_of(folder) if folder else []
    if not files:
        sys.exit(f"No pictures found in {folder or CLIPS}. Make a clip in the scene recorder first.")
    fps = options.fps
    if not fps:
        try:
            with open(os.path.join(folder, "clip.json"), encoding="utf8") as file:
                fps = float(json.load(file)["fps"])
        except (OSError, ValueError, KeyError):
            fps = 20
    target = os.path.normpath(folder) + ".gif"
    make_gif(files, target, fps, options.width, options.colors)
    print(f"{target} ({len(files)} pictures, {os.path.getsize(target) / 1e6:.1f} MB)")
    if shutil.which("ffmpeg"):
        target = os.path.normpath(folder) + ".mp4"
        make_mp4(folder, target, fps)
        print(target)
    else:
        print("ffmpeg is not installed, so there is no MP4. The GIF does not need it.")


if __name__ == "__main__":
    main()
