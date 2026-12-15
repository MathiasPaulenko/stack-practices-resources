"""Minimal copyable example: add a sheet to an existing workbook."""

import pandas as pd

path = "append-demo.xlsx"
summary = pd.DataFrame({"name": ["Alice", "Bob"], "score": [85, 92]})
notes = pd.DataFrame({"note": ["added after the file existed"]})

summary.to_excel(path, sheet_name="Summary", index=False, engine="openpyxl")
with pd.ExcelWriter(path, mode="a", engine="openpyxl", if_sheet_exists="new") as writer:
    notes.to_excel(writer, sheet_name="Notes", index=False)

print("wrote append-demo.xlsx with sheets: Summary, Notes")
