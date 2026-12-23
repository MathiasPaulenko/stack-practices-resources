"""Generate deterministic SVG payloads for the lazy-loading lab.

The SVGs are intentionally larger than a normal placeholder so the network
harness measures a visible byte difference. Their content is fixture noise,
not editorial imagery.
"""

from pathlib import Path
import random

OUT = Path(__file__).parent / "images"
WIDTH = 800
HEIGHT = 450

DEMO_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">
  <rect width="640" height="360" fill="{bg}"/>
  <text x="320" y="180" font-family="system-ui, sans-serif" font-size="42"
        font-weight="600" fill="#f1f5f9" text-anchor="middle"
        dominant-baseline="middle">Image {n}</text>
</svg>
"""

DEMO_COLORS = [
    "#0f766e", "#0e7490", "#1d4ed8", "#6d28d9", "#a21caf", "#be185d",
    "#b91c1c", "#c2410c", "#a16207", "#4d7c0f", "#15803d", "#0f766e",
]


def payload_svg(seed: int, label: str, target_shapes: int = 420) -> str:
    rng = random.Random(seed)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#172033"/>',
    ]
    for _ in range(target_shapes):
        x = rng.randrange(0, WIDTH)
        y = rng.randrange(0, HEIGHT)
        radius = rng.randrange(2, 18)
        color = rng.choice(["#38bdf8", "#a7f3d0", "#fda4af", "#fde68a", "#c4b5fd"])
        opacity = rng.randrange(12, 48) / 100
        parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" opacity="{opacity}"/>')
    parts.append(
        f'<text x="400" y="225" font-family="Arial, sans-serif" font-size="42" font-weight="700" '
        f'fill="#ffffff" text-anchor="middle" dominant-baseline="middle">{label}</text>'
    )
    parts.append("</svg>\n")
    return "".join(parts)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for index, color in enumerate(DEMO_COLORS):
        (OUT / f"img-{index}.svg").write_text(
            DEMO_TEMPLATE.format(bg=color, n=index), encoding="utf-8"
        )
    (OUT / "fallback.svg").write_text(
        DEMO_TEMPLATE.format(bg="#475569", n="missing"), encoding="utf-8"
    )
    for index in range(1, 7):
        (OUT / f"photo-{index}.svg").write_text(
            payload_svg(index, f"Fixture {index}"), encoding="utf-8"
        )
    (OUT / "hero-large.svg").write_text(payload_svg(90, "Hero fixture", 520), encoding="utf-8")
    (OUT / "cls-photo.svg").write_text(payload_svg(91, "CLS fixture", 520), encoding="utf-8")
    print("Wrote 21 deterministic SVG fixtures")


if __name__ == "__main__":
    main()
