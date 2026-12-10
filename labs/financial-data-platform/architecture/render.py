#!/usr/bin/env python3
"""Render local SVGs with isolated headless Chrome and verify aspect ratios.

Uses only Python's standard library plus an installed Chrome/Chromium binary.
Does not access a personal browser profile. No network assets are required.
"""

import argparse
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", help="Path to Chrome or Chromium")
    parser.add_argument("--only", action="append", help="Render a file stem; repeat for multiple files")
    args = parser.parse_args()
    chrome = args.chrome or shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        candidate = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if candidate.is_file():
            chrome = str(candidate)
    if not chrome:
        parser.error("Install Chrome/Chromium or supply --chrome /path/to/browser")
    paths = [ROOT/f"{stem}.svg" for stem in args.only] if args.only else sorted(ROOT.glob("[0-9][0-9]-*.svg"))
    if not paths:
        parser.error("No SVG diagrams found; run generate_diagrams.py first")
    with TemporaryDirectory(prefix="financial-data-diagrams-") as temp_dir:
        temp = Path(temp_dir)
        for source in paths:
            svg = ET.parse(source).getroot()
            width, height = int(svg.attrib["width"]), int(svg.attrib["height"])
            output = temp/f"{source.stem}.png"
            command = [
                chrome, "--headless", "--disable-background-networking", "--disable-component-update",
                "--disable-extensions", "--disable-sync", "--no-first-run", "--no-default-browser-check",
                "--hide-scrollbars", f"--user-data-dir={temp/'profile'}",
                f"--window-size={width},{height}", "--force-device-scale-factor=1.5",
                f"--screenshot={output}", source.resolve().as_uri(),
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=40)
            if result.returncode != 0 or not output.exists():
                raise RuntimeError(f"Render failed for {source.name}: {result.stderr[-2000:]}")
            data = output.read_bytes()
            if data[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError(f"Not PNG: {source.name}")
            actual = struct.unpack(">II", data[16:24])
            expected = (round(width*1.5), round(height*1.5))
            if actual != expected:
                raise RuntimeError(f"Bad render size: {source.name}: {actual}, expected {expected}")
            destination = source.with_suffix(".png")
            shutil.copyfile(output, destination)
            print(f"{destination.name}: {actual[0]} x {actual[1]}", flush=True)


if __name__ == "__main__":
    main()
