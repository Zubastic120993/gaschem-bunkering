#!/usr/bin/env python3
"""Generate Bunkering Monitor app icon (1024px PNG, ROB Calculator style)."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

# Bunkering app palette (app/static/style.css)
NAVY = (26, 47, 74, 255)          # #1a2f4a
NAVY_DARK = (21, 38, 56, 255)     # #152638
OUTLINE = (92, 122, 148, 255)     # muted steel blue
PANEL = (26, 47, 74, 255)
HFO = (139, 105, 20, 255)         # #8b6914
HFO_LIGHT = (196, 158, 58, 255)
MGO = (45, 90, 74, 255)           # #2d5a4a
MGO_LIGHT = (74, 130, 110, 255)
TANK = (200, 210, 220, 255)
METER = (226, 232, 244, 255)
BG = (12, 18, 34, 255)


def draw_icon(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), BG)
    draw = ImageDraw.Draw(img)
    m = size / 1024

    def s(v: float) -> int:
        return int(round(v * m))

    # Rounded panel (same layout as ROB Calculator)
    draw.rounded_rectangle(
        (s(64), s(64), s(960), s(960)),
        radius=s(180),
        fill=PANEL,
        outline=OUTLINE,
        width=max(1, s(8)),
    )

    # Monitor strip — level bars suggesting live readings
    bar_y = s(180)
    bar_h = s(28)
    bar_w = s(120)
    gap = s(24)
    start_x = s(512) - (3 * bar_w + 2 * gap) // 2
    for i, (fill, width_frac) in enumerate(
        ((HFO, 0.85), (MGO, 0.62), (METER, 0.74))
    ):
        x0 = start_x + i * (bar_w + gap)
        draw.rounded_rectangle(
            (x0, bar_y, x0 + bar_w, bar_y + bar_h),
            radius=s(6),
            fill=(40, 58, 82, 255),
        )
        inner_w = int(bar_w * width_frac)
        draw.rounded_rectangle(
            (x0 + s(4), bar_y + s(4), x0 + s(4) + inner_w - s(8), bar_y + bar_h - s(4)),
            radius=s(4),
            fill=fill,
        )

    # Dual bunker tanks (HFO left, MGO right)
    tank_top = s(320)
    tank_bottom = s(780)
    tank_w = s(200)
    left_x = s(280)
    right_x = s(544)

    def draw_tank(x0: int, fill_color: tuple[int, int, int, int], fill_top: int) -> None:
        x1 = x0 + tank_w
        draw.rounded_rectangle(
            (x0, tank_top, x1, tank_bottom),
            radius=s(24),
            fill=TANK,
            outline=(148, 163, 184, 255),
            width=max(1, s(6)),
        )
        draw.rounded_rectangle(
            (x0 + s(12), fill_top, x1 - s(12), tank_bottom - s(12)),
            radius=s(16),
            fill=fill_color,
        )
        # Gauge tick marks
        for tick in range(5):
            ty = tank_top + s(40) + tick * s(95)
            draw.line((x1 + s(8), ty, x1 + s(28), ty), fill=METER, width=max(1, s(4)))

    draw_tank(left_x, HFO, s(430))
    draw_tank(right_x, MGO, s(500))

    # Tank caps
    for x0 in (left_x, right_x):
        draw.rounded_rectangle(
            (x0 + s(30), tank_top - s(36), x0 + tank_w - s(30), tank_top + s(8)),
            radius=s(10),
            fill=(148, 163, 184, 255),
        )

    # Bunker hose / connection (echoes ROB fuel droplet placement)
    hose_y = s(820)
    draw.rounded_rectangle(
        (s(360), hose_y, s(664), hose_y + s(36)),
        radius=s(18),
        fill=(96, 116, 136, 255),
    )
    draw.ellipse(
        (s(430), s(790), s(490), s(850)),
        fill=HFO_LIGHT,
    )
    draw.ellipse(
        (s(534), s(790), s(594), s(850)),
        fill=MGO_LIGHT,
    )

    return img


def main() -> int:
    project = Path(__file__).resolve().parent.parent
    out = project / "app" / "static" / "icon-512.png"
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)

    icon = draw_icon(1024)
    icon.save(out, "PNG")
    print(f"Icon saved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
