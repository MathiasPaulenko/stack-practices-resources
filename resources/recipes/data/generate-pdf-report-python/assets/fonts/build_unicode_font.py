"""Build the small Noto Sans SC subsets used by the report generators.

The generated fonts are committed so readers do not need fontTools or a Windows
font installation to run the harness. Rebuild them only when the fixture or the
report vocabulary changes.
"""

from __future__ import annotations

import os
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONT_DIR = Path(__file__).resolve().parent
ROOT = FONT_DIR.parent.parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
SOURCE = Path(os.environ.get("NOTO_SANS_SC_SOURCE", r"C:\Windows\Fonts\NotoSansSC-VF.ttf"))

REPORT_TEXT = (
    "Operations revenue report - Q3 2026 Generated from data/orders_report_fixture.csv "
    "orders net revenue top region Order Region Customer Product Qty Amount subtotal "
    "Grand total Page of North South East West USD Net revenue by region "
    "StackPractices companion harness Validated operations revenue report"
)


def unicode_universe() -> list[int]:
    dataset_text = DATA_PATH.read_text(encoding="utf-8")
    chars = set(REPORT_TEXT + dataset_text)
    for codepoint in range(0x20, 0x250):
        chars.add(chr(codepoint))
    for codepoint in range(0x2000, 0x2070):
        chars.add(chr(codepoint))
    return sorted(ord(char) for char in chars if ord(char) >= 0x20)


def build_weight(weight: int, output_name: str, unicodes: list[int]) -> None:
    if not SOURCE.exists():
        raise FileNotFoundError(
            f"Noto Sans SC variable font not found at {SOURCE}. "
            "Set NOTO_SANS_SC_SOURCE to the font path."
        )

    font = TTFont(SOURCE)
    instantiateVariableFont(font, {"wght": weight}, inplace=True)
    options = subset.Options()
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.notdef_outline = True
    options.recalc_bounds = True
    options.drop_tables += ["FFTM"]

    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    output = FONT_DIR / output_name
    font.save(output)
    print(f"Wrote {output.name}: {output.stat().st_size} bytes")


def main() -> None:
    unicodes = unicode_universe()
    build_weight(400, "NotoSansSC-Regular.subset.ttf", unicodes)
    build_weight(700, "NotoSansSC-Bold.subset.ttf", unicodes)


if __name__ == "__main__":
    main()
