#!/usr/bin/env python3
"""Check the article package without accessing services or requiring third-party modules."""

import argparse
import ast
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
DOCS = ROOT.parent
ARTICLE = DOCS / "wechat-domain-relationships-from-use-cases-to-data-design.md"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def markdown_checks(paths):
    links = 0
    json_blocks = 0
    for path in paths:
        value = path.read_text(encoding="utf-8")
        opened = False
        prose = []
        for number, line in enumerate(value.splitlines(), 1):
            require(line == line.rstrip(), f"Trailing whitespace: {path.name}:{number}")
            if line.startswith("```"):
                opened = not opened
                continue
            if not opened:
                prose.append(line)
        require(not opened, f"Unclosed code fence: {path.name}")
        for target in re.findall(r"!?\[[^\]\n]*\]\(([^)\n]+)\)", "\n".join(prose)):
            target = target.strip().strip("<>")
            if target.startswith(("https://", "http://", "#", "mailto:")):
                continue
            local = target.split("#", 1)[0]
            require(not Path(local).is_absolute(), f"Absolute document link: {path.name}")
            require((path.parent / local).is_file(), f"Broken link in {path.name}: {target}")
            links += 1
        for block in re.findall(r"```json\n(.*?)\n```", value, flags=re.DOTALL):
            json.loads(block)
            json_blocks += 1
    body = ARTICLE.read_text(encoding="utf-8")
    require(len(re.findall(r"!\[", body)) == 15, "Expected fourteen figures and one cover in article")
    require(len(re.findall(r"^# ", body, flags=re.MULTILINE)) == 1, "Expected one article title")
    print(f"Markdown: {len(paths)} documents, {links} local links, {json_blocks} valid JSON blocks")


def image_checks():
    images = sorted(ROOT.glob("[0-9][0-9]-*.svg"))
    require(len(images) == 15, "Expected exactly fifteen SVG files")
    require(len(list(ROOT.glob("[0-9][0-9]-*.png"))) == 15, "Expected exactly fifteen PNG files")
    for path in images:
        node = ET.parse(path).getroot()
        require(node.tag == "{http://www.w3.org/2000/svg}svg", f"Not SVG: {path.name}")
        width, height = int(node.attrib["width"]), int(node.attrib["height"])
        png = path.with_suffix(".png").read_bytes()
        require(png[:8] == b"\x89PNG\r\n\x1a\n", f"Not PNG: {path.stem}")
        actual = struct.unpack(">II", png[16:24])
        require(actual == (round(width * 1.5), round(height * 1.5)), f"Wrong image dimensions: {path.stem}")
    print("Images: 15 SVG/PNG pairs, XML and exact 1.5x dimensions checked")


def source_checks():
    scripts = sorted(ROOT.glob("*.py"))
    for path in scripts:
        ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    with TemporaryDirectory(prefix="domain-relation-validate-") as directory:
        temporary = Path(directory)
        generator = temporary / "generate_diagrams.py"
        shutil.copyfile(ROOT / generator.name, generator)
        shutil.copyfile(ROOT / "figure_common.py", temporary / "figure_common.py")
        subprocess.run([sys.executable, str(generator)], check=True, capture_output=True, timeout=20)
        expected = sorted(path.name for path in ROOT.glob("[0-9][0-9]-*.svg"))
        actual = sorted(path.name for path in temporary.glob("*.svg"))
        require(actual == expected, "Generator output file names do not match")
        for name in expected:
            require((temporary / name).read_bytes() == (ROOT / name).read_bytes(), f"Stale SVG: {name}")
    print(f"Sources: {len(scripts)} Python files parsed; all SVGs reproduce byte for byte")


def sensitivity_checks(forbidden):
    paths = [ARTICLE, *ROOT.glob("*.md"), *ROOT.glob("*.svg"), *ROOT.glob("*.py"), *ROOT.glob("*.sql"), *ROOT.glob("*.json")]
    patterns = [
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}\b",
        r"\bAKIA[A-Z0-9]{16}\b",
        r"\bsk-[A-Za-z0-9_-]{30,}\b",
        r"https?://[^\s/]*(?:larksuite\.com|feishu\.cn)/",
    ]
    for path in paths:
        value = path.read_text(encoding="utf-8")
        for pattern in patterns:
            require(not re.search(pattern, value), f"Sensitive pattern requires review: {path.name}")
        for word in forbidden:
            require(word.casefold() not in value.casefold(), f"Forbidden term requires review: {path.name}")
        if path.suffix != ".py":
            require(not re.search(r"/Users/[^/\s]+/", value), f"Personal filesystem path: {path.name}")
            require(not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", value), f"IP address requires review: {path.name}")
    print(f"Sensitivity: {len(paths)} text assets scanned; common credentials, private links and supplied terms absent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forbid", action="append", default=[], help="Additional term that must not appear; repeat as needed")
    args = parser.parse_args()
    markdown_checks([ARTICLE, ROOT / "README.md", ROOT / "sources-and-editorial-notes.md", ROOT / "GLOSSARY.md", DOCS / "articles/README.md", DOCS / "wechat-many-to-many-domain-modeling-payments.md", DOCS / "many-to-many-domain-modeling-assets/README.md"])
    image_checks()
    source_checks()
    sensitivity_checks(args.forbid)
    report = json.loads((ROOT / "validation-results.json").read_text())
    require(report["case_count"] == len(report["cases"]) == 15, "Expected fifteen experiment groups")
    require(all(c["result"] == "passed" for c in report["cases"]), "Experiment report contains a failure")
    print("Evidence report: 15 passed experiment groups")
    print("PASS: document package checks (not service or integration tests)")


if __name__ == "__main__":
    main()
