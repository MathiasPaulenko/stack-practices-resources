"""Optional HTML-to-PDF boundary example.

WeasyPrint is not part of requirements.txt because it needs native Pango/GLib
libraries on Windows. This script renders the same regional summary when those
libraries are installed and otherwise exits with a clear skip message.
"""

from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
OUTPUT_DIR = ROOT / "output"


def main() -> None:
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as exc:
        print(f"Skipped WeasyPrint example: {exc}")
        print("Install the native Pango/GLib runtime or use the HTML-to-PDF guide instead.")
        return

    orders = pd.read_csv(DATA_PATH)
    orders["amount"] = orders["quantity"] * orders["unit_price"]
    summary = orders.groupby("region", as_index=False)["amount"].sum().sort_values("amount", ascending=False)
    rows = "".join(
        f"<tr><td>{escape(row.region)}</td><td>${row.amount:,.2f}</td></tr>"
        for row in summary.itertuples(index=False)
    )
    html = f"""
    <html>
      <head><style>
        body {{ font-family: sans-serif; margin: 18mm; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #c8d0d8; padding: 6px; }}
        th {{ background: #24292f; color: white; }}
      </style></head>
      <body>
        <h1>Operations revenue report - Q3 2026</h1>
        <table><tr><th>Region</th><th>Revenue</th></tr>{rows}</table>
      </body>
    </html>
    """
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = OUTPUT_DIR / "weasyprint_summary.pdf"
    HTML(string=html).write_pdf(output_path)
    print(f"Created {output_path}")


if __name__ == "__main__":
    main()
