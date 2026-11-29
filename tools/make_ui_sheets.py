"""把三个页面的截图拼成一张对照图（上方大图 + 下方两张小图）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

VARIANTS = {
    "v1": "v1",
    "v2": "v2-warm",
    "v3": "v3-dense-light",
}

GAP = 16
BG = (233, 236, 241)
SMALL_W = 712
SMALL_H = 445


def build(prefix: str, name: str) -> None:
    big = Image.open(DOCS / f"{name}-software.png").convert("RGB")
    dl = Image.open(DOCS / f"{name}-download.png").convert("RGB").resize(
        (SMALL_W, SMALL_H), Image.LANCZOS
    )
    st = Image.open(DOCS / f"{name}-settings.png").convert("RGB").resize(
        (SMALL_W, SMALL_H), Image.LANCZOS
    )
    width = big.width
    height = big.height + GAP + SMALL_H
    canvas = Image.new("RGB", (width, height), BG)
    canvas.paste(big, (0, 0))
    canvas.paste(dl, (0, big.height + GAP))
    canvas.paste(st, (SMALL_W + GAP, big.height + GAP))
    out = DOCS / f"{prefix}-all.png"
    canvas.save(out, optimize=True)
    print(out.name, canvas.size, f"{out.stat().st_size / 1024:.0f} KB")


def main() -> int:
    for prefix, name in VARIANTS.items():
        build(prefix, name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
