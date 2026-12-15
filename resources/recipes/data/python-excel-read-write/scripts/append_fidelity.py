"""Measure what survives when appending a sheet to an existing workbook."""

import json
import shutil
import zipfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook, Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.drawing.image import Image
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from PIL import Image as PILImage

BASE = Path("append-base.xlsx")


def create_base(path: Path) -> None:
    image_path = Path("append-pixel.png")
    PILImage.new("RGB", (24, 24), (26, 86, 219)).save(image_path)

    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append(["Name", "Score"])
    ws.append(["Alice", 85])
    ws.append(["Bob", 92])

    ws["A1"].fill = PatternFill(start_color="1a56db", end_color="1a56db", fill_type="solid")
    ws["A1"].font = Font(color="FFFFFF", bold=True)
    ws.column_dimensions["A"].width = 22
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:B3"
    ws["D1"] = "=SUM(B2:B3)"

    validation = DataValidation(type="whole", operator="between", formula1="0", formula2="100")
    ws.add_data_validation(validation)
    validation.add("B2:B100")

    green = PatternFill(start_color="00ff00", end_color="00ff00", fill_type="solid")
    ws.conditional_formatting.add(
        "B2:B3",
        CellIsRule(operator="greaterThan", formula=["90"], fill=green),
    )

    chart = BarChart()
    chart.type = "col"
    chart.title = "Scores"
    chart.add_data(Reference(ws, min_col=2, min_row=1, max_row=3), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=3))
    chart.legend = None
    ws.add_chart(chart, "F2")
    ws.add_image(Image(str(image_path)), "F18")

    wb.save(path)
    wb.close()


def inspect_workbook(path: Path) -> dict:
    wb = load_workbook(path)
    ws = wb["Report"]
    with zipfile.ZipFile(path) as archive:
        chart_parts = [name for name in archive.namelist() if name.startswith("xl/charts/chart")]
        media_parts = [name for name in archive.namelist() if name.startswith("xl/media/")]

    result = {
        "appended_sheet": "Added" in wb.sheetnames,
        "header_fill": bool(ws["A1"].fill and ws["A1"].fill.start_color.rgb),
        "column_width": ws.column_dimensions["A"].width == 22,
        "freeze_panes": ws.freeze_panes == "A2",
        "autofilter": ws.auto_filter.ref == "A1:B3",
        "formula_string": ws["D1"].value == "=SUM(B2:B3)",
        "data_validation": len(ws.data_validations.dataValidation) == 1,
        "conditional_formatting": len(list(ws.conditional_formatting)) == 1,
        "simple_chart": len(ws._charts) == 1 and len(chart_parts) == 1,
        "simple_image": len(ws._images) == 1 and len(media_parts) == 1,
        "sheetnames": wb.sheetnames,
    }
    wb.close()
    return result


def append_with_openpyxl(source: Path, target: Path) -> None:
    shutil.copy(source, target)
    wb = load_workbook(target)
    wb.create_sheet("Added").append(["added by openpyxl"])
    wb.save(target)
    wb.close()


def append_with_pandas(source: Path, target: Path) -> None:
    shutil.copy(source, target)
    frame = pd.DataFrame({"note": ["added by pandas"]})
    with pd.ExcelWriter(target, mode="a", engine="openpyxl", if_sheet_exists="new") as writer:
        frame.to_excel(writer, sheet_name="Added", index=False)


def main() -> None:
    create_base(BASE)
    openpyxl_target = Path("append-openpyxl.xlsx")
    pandas_target = Path("append-pandas.xlsx")
    append_with_openpyxl(BASE, openpyxl_target)
    append_with_pandas(BASE, pandas_target)

    data = {
        "base_file": str(BASE),
        "modes": {
            "openpyxl": inspect_workbook(openpyxl_target),
            "pandas": inspect_workbook(pandas_target),
        },
        "not_measured": ["macros", "pivot_tables", "shapes_and_form_controls"],
        "scope_note": (
            "The measured chart and image are simple openpyxl-created objects. Survival here does not "
            "prove that macros, pivot tables, shapes, form controls, or unsupported Excel extensions survive."
        ),
    }
    Path("append-fidelity.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    lines = ["feature,openpyxl append,pandas append"]
    keys = [
        "appended_sheet",
        "header_fill",
        "column_width",
        "freeze_panes",
        "autofilter",
        "formula_string",
        "data_validation",
        "conditional_formatting",
        "simple_chart",
        "simple_image",
    ]
    for key in keys:
        lines.append(
            f"{key},{data['modes']['openpyxl'][key]},{data['modes']['pandas'][key]}"
        )
    lines.append("not measured: macros, pivot tables, shapes and form controls")
    transcript = "\n".join(lines) + "\n"
    Path("append-fidelity-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
