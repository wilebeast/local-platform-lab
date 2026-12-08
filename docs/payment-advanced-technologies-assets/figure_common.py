#!/usr/bin/env python3
"""Generate original advanced payment technology diagrams using only the Python standard library."""

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BG, INK, MUTED = "#F6F4EF", "#142E3B", "#526773"
TEAL, BLUE, ORANGE, RED = "#16796F", "#2B5F9E", "#B56724", "#B34944"
PALE, SKY, WARM, ROSE = "#E6F1ED", "#EAF0F8", "#FBEDD9", "#F8E8E4"


class Figure:
    def __init__(self, number, title, subtitle, height=1400, width=1200):
        self.width, self.height = width, height
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
            f'<title>{escape(title)}</title>',
            f'<desc>{escape(subtitle)}</desc>',
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#526773"/></marker></defs>',
            '<style>text{font-family:"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif} .line{fill:none;stroke:#526773;stroke-width:3;stroke-linejoin:round;stroke-linecap:round;marker-end:url(#arrow)}</style>',
            f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        ]
        if number is not None:
            self.rect(60, 48, 70, 52, TEAL, radius=15)
            self.text(95, 84, f"{number:02d}", 29, "#FFFFFF", weight=700, anchor="middle")
            self.text(150, 84, "支付技术 · 从难题到机制", 26, MUTED)
            self.text(60, 151, title, 40, INK, weight=700)
            self.text(60, 195, subtitle, 27, MUTED)

    def rect(self, x, y, w, h, fill="#FFFFFF", stroke=None, radius=22, dash=None):
        attrs = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"{attrs}/>')

    def text(self, x, y, value, size=30, color=INK, weight=400, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def lines(self, x, y, values, size=30, color=INK, gap=45, weight=400, anchor="start"):
        for i, value in enumerate(values):
            self.text(x, y + i * gap, value, size, color, weight, anchor)

    def arrow(self, points):
        self.parts.append(f'<polyline points="{points}" class="line"/>')

    def box(self, x, y, w, h, title, lines=(), fill="#FFFFFF", accent=TEAL, title_size=32, body_size=29):
        self.rect(x, y, w, h, fill, accent)
        self.text(x + 28, y + 50, title, title_size, accent, weight=700)
        self.lines(x + 28, y + 101, lines, body_size, gap=44)

    def note(self, values, y=None, fill=PALE, color=TEAL):
        if y is None:
            y = self.height - 165
        self.rect(60, y, self.width - 120, 112, fill)
        self.lines(86, y + 43, values, 28, color, gap=40, weight=600)

    def save(self, name):
        footer_color = "#CFE7E2" if name == "00-cover" else MUTED
        self.text(60, self.height - 18, "支付技术原理｜教学推演，非生产部署或性能实测", 22, footer_color)
        (ROOT / f"{name}.svg").write_text("\n".join(self.parts + ["</svg>"]) + "\n", encoding="utf-8")
