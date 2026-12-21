"""Extract paginated HTML tables into stable CSV rows with BeautifulSoup."""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag


class TableExtractionError(ValueError):
    """Raised when no usable table can be extracted."""


class TableValidationError(ValueError):
    """Raised when extracted rows do not satisfy the declared contract."""


@dataclass(frozen=True)
class Cell:
    text: str
    tag: str
    href: str | None = None
    data_attrs: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtractionResult:
    headers: list[str]
    records: list[dict[str, str]]
    header_row_count: int
    width: int

    @property
    def row_count(self) -> int:
        return len(self.records)


def direct_rows(table: Tag) -> list[Tag]:
    return [row for row in table.find_all("tr") if row.find_parent("table") is table]


def row_cells(row: Tag) -> list[Tag]:
    return [
        cell
        for cell in row.find_all(["th", "td"])
        if cell.find_parent("tr") is row
    ]


def positive_span(tag: Tag, name: str) -> int:
    try:
        return max(1, int(tag.get(name, 1) or 1))
    except (TypeError, ValueError):
        return 1


def attr_text(value: object) -> str:
    if isinstance(value, list):
        return " ".join(str(part) for part in value)
    return str(value)


def cell_content(tag: Tag, base_url: str) -> Cell:
    text = " ".join(tag.stripped_strings).replace("\xa0", " ")
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    text = re.sub(r"\s+", " ", text).strip()
    link = tag.find("a", href=True)
    href = urljoin(base_url, link["href"]) if link else None
    data_attrs = {
        name: attr_text(value)
        for name, value in tag.attrs.items()
        if name.startswith("data-")
    }
    return Cell(text=text, tag=tag.name, href=href, data_attrs=data_attrs)


def rowspan_zero_length(row: Tag, rows: list[Tag], row_index: int) -> int:
    """Return the rows remaining in the row group for rowspan=0."""
    parent = row.parent
    if parent is None or parent.name not in {"thead", "tbody", "tfoot"}:
        return len(rows) - row_index

    group_indexes = [
        index for index, candidate in enumerate(rows) if candidate.parent is parent
    ]
    if not group_indexes:
        return len(rows) - row_index
    return max(group_indexes) + 1 - row_index


def expand_table(table: Tag, base_url: str = "") -> list[list[Cell | None]]:
    """Expand rowspan/colspan into a rectangular grid without shifting cells."""
    grid: dict[tuple[int, int], Cell] = {}
    max_row = 0
    max_col = 0
    rows = direct_rows(table)

    for row_index, row in enumerate(rows):
        col_index = 0
        for tag in row_cells(row):
            while (row_index, col_index) in grid:
                col_index += 1

            raw_rowspan = str(tag.get("rowspan", "")).strip()
            rowspan = (
                rowspan_zero_length(row, rows, row_index)
                if raw_rowspan == "0"
                else positive_span(tag, "rowspan")
            )
            colspan = min(1000, positive_span(tag, "colspan"))
            content = cell_content(tag, base_url)

            for r in range(row_index, row_index + rowspan):
                for c in range(col_index, col_index + colspan):
                    grid[(r, c)] = content

            col_index += colspan
            max_row = max(max_row, row_index + rowspan)
            max_col = max(max_col, col_index)

    if not grid:
        return []

    return [
        [grid.get((row_index, col_index)) for col_index in range(max_col)]
        for row_index in range(max_row)
    ]


def meaningful_cells(row: list[Cell | None]) -> list[Cell]:
    return [cell for cell in row if cell is not None and cell.text]


def looks_like_header(row: list[Cell | None]) -> bool:
    cells = meaningful_cells(row)
    if not cells:
        return False
    th_count = sum(cell.tag == "th" for cell in cells)
    if len(cells) == 1:
        return th_count == 1
    return th_count >= 2 and th_count / len(cells) >= 0.6


def section_label(row: list[Cell | None]) -> str | None:
    if len(row) < 2 or any(cell is None for cell in row):
        return None
    identities = {id(cell) for cell in row}
    texts = {cell.text for cell in row if cell is not None}
    if len(identities) == 1 and len(texts) == 1 and next(iter(texts)):
        return next(iter(texts))
    return None


def detect_header_rows(grid: list[list[Cell | None]]) -> int:
    count = 0
    while count < len(grid) and looks_like_header(grid[count]):
        if count > 0 and section_label(grid[count]) is not None:
            break
        count += 1
    return count


def normalize_header(text: str, fallback: str) -> str:
    value = text.replace("%", " percent ")
    value = re.sub(r"(?<!\w)\+(?!\w)", " plus ", value)
    value = re.sub(r"(?<!\w)-(?!\w)", " minus ", value)
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "_", value.casefold()).strip("_")
    return value or fallback


def dedupe_headers(headers: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for header in headers:
        count = seen.get(header, 0) + 1
        seen[header] = count
        result.append(header if count == 1 else f"{header}_{count}")
    return result


def build_headers(grid: list[list[Cell | None]], header_row_count: int) -> list[str]:
    width = len(grid[0]) if grid else 0
    headers = []
    for col_index in range(width):
        parts = []
        for row in grid[:header_row_count]:
            cell = row[col_index]
            if cell and cell.text and cell.text not in parts:
                parts.append(cell.text)
        fallback = f"column_{col_index + 1}"
        raw = " ".join(parts) if parts else fallback
        headers.append(normalize_header(raw, fallback))
    return dedupe_headers(headers)


def raw_row_signature(row: list[Cell | None]) -> tuple[str, ...]:
    return tuple(cell.text.casefold() if cell else "" for cell in row)


def repeated_header(row: list[Cell | None], signatures: set[tuple[str, ...]]) -> bool:
    return looks_like_header(row) and raw_row_signature(row) in signatures


def has_section_rows(grid: list[list[Cell | None]], header_row_count: int) -> bool:
    return any(section_label(row) is not None for row in grid[header_row_count:])


def output_headers(grid: list[list[Cell | None]], header_row_count: int) -> list[str]:
    headers = build_headers(grid, header_row_count)
    if has_section_rows(grid, header_row_count):
        return ["table_section", *headers]
    return headers


def records_from_grid(
    grid: list[list[Cell | None]],
    header_row_count: int,
    include_links: bool = False,
    include_attrs: bool = False,
) -> list[dict[str, str]]:
    base_headers = build_headers(grid, header_row_count)
    include_sections = has_section_rows(grid, header_row_count)
    header_signatures = {
        raw_row_signature(row) for row in grid[:header_row_count]
    }
    records = []
    current_section = ""

    for row in grid[header_row_count:]:
        label = section_label(row)
        if include_sections and label is not None:
            current_section = label
            continue
        if not meaningful_cells(row):
            continue
        if repeated_header(row, header_signatures):
            continue

        record: dict[str, str] = {}
        if include_sections:
            record["table_section"] = current_section
        for col_index, header in enumerate(base_headers):
            cell = row[col_index] if col_index < len(row) else None
            record[header] = cell.text if cell else ""
            if include_links and cell and cell.href:
                record[f"{header}_url"] = cell.href
            if include_attrs and cell:
                for name, value in cell.data_attrs.items():
                    suffix = normalize_header(name, "data")
                    record[f"{header}_{suffix}"] = value
        records.append(record)

    return records


def table_score(table: Tag) -> int:
    rows = direct_rows(table)
    width = max((len(row_cells(row)) for row in rows), default=0)
    header_bonus = sum(
        1 for row in rows for cell in row_cells(row) if cell.name == "th"
    )
    return len(rows) * width + header_bonus


def select_table(
    soup: BeautifulSoup,
    selector: str | None = None,
    table_index: int | None = None,
) -> Tag:
    if selector:
        table = soup.select_one(selector)
        if table is None or table.name != "table":
            raise TableExtractionError(f"selector did not match a table: {selector}")
        return table

    candidates = soup.find_all("table")
    if not candidates:
        raise TableExtractionError("no table found in the supplied HTML")

    if table_index is not None:
        try:
            return candidates[table_index]
        except IndexError as exc:
            raise TableExtractionError(
                f"table index {table_index} out of range; found {len(candidates)}"
            ) from exc

    return max(candidates, key=table_score)


def parse_html(html: bytes | str, parser: str, encoding: str | None = None) -> BeautifulSoup:
    options = {"from_encoding": encoding} if encoding else {}
    return BeautifulSoup(html, parser, **options)


def extract_table(
    html: bytes | str,
    base_url: str = "",
    table_selector: str | None = None,
    table_index: int | None = None,
    include_links: bool = False,
    include_attrs: bool = False,
    parser: str = "html.parser",
    encoding: str | None = None,
) -> ExtractionResult:
    soup = parse_html(html, parser, encoding)
    table = select_table(soup, table_selector, table_index)
    grid = expand_table(table, base_url)
    if not grid:
        raise TableExtractionError("the selected table contains no extractable rows")

    header_row_count = detect_header_rows(grid)
    headers = output_headers(grid, header_row_count)
    records = records_from_grid(grid, header_row_count, include_links, include_attrs)
    return ExtractionResult(
        headers=headers,
        records=records,
        header_row_count=header_row_count,
        width=len(headers),
    )


def validate_records(
    records: list[dict[str, str]],
    required_fields: list[str] | None = None,
    min_rows: int = 1,
) -> None:
    problems = []
    if len(records) < min_rows:
        problems.append(f"only {len(records)} rows extracted; expected at least {min_rows}")

    for row_index, record in enumerate(records, start=1):
        for field_name in required_fields or []:
            if not record.get(field_name, "").strip():
                problems.append(f"row {row_index}: empty required field {field_name}")

    if problems:
        raise TableValidationError("; ".join(problems))


def looks_like_next_link(anchor: Tag) -> bool:
    text = " ".join(anchor.stripped_strings).casefold()
    label = " ".join(
        part
        for part in [text, anchor.get("aria-label", ""), anchor.get("title", "")]
        if part
    ).casefold()
    rel = anchor.get("rel", [])
    rel_text = " ".join(rel).casefold() if isinstance(rel, list) else str(rel).casefold()
    return (
        "next" in rel_text
        or text in {"next", ">", "›", "»"}
        or label.startswith("next")
        or "next page" in label
    )


def find_next_url(soup: BeautifulSoup, current_url: str) -> str | None:
    for anchor in soup.find_all("a", href=True):
        if looks_like_next_link(anchor):
            return urljoin(current_url, anchor["href"])
    return None


def declared_charset(content_type: str) -> str | None:
    match = re.search(r"charset=[\"']?([^;\"'\s]+)", content_type, re.IGNORECASE)
    return match.group(1) if match else None


def templated_page_urls(template: str, max_pages: int) -> list[str]:
    if "{page}" not in template:
        raise TableExtractionError("page template must contain the {page} placeholder")
    return [template.replace("{page}", str(page)) for page in range(1, max_pages + 1)]


def crawl_tables(
    start_url: str,
    table_selector: str | None = None,
    table_index: int | None = None,
    max_pages: int = 1,
    delay: float = 1.0,
    timeout: float = 20.0,
    parser: str = "html.parser",
    include_links: bool = False,
    include_attrs: bool = False,
    include_source: bool = False,
    input_charset: str | None = None,
    page_template: str | None = None,
    user_agent: str = "table-scraper/1.0 (+https://stackpractices.com)",
) -> tuple[list[dict[str, str]], list[tuple[str, int, int]]]:
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})

    records: list[dict[str, str]] = []
    page_summaries: list[tuple[str, int, int]] = []
    seen_urls = set()
    url = start_url
    last_request = 0.0
    template_urls = templated_page_urls(page_template, max_pages) if page_template else []

    for page_number in range(max_pages):
        if template_urls:
            url = template_urls[page_number]
        if url in seen_urls:
            break
        seen_urls.add(url)

        elapsed = time.monotonic() - last_request
        if elapsed < delay:
            time.sleep(delay - elapsed)

        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        last_request = time.monotonic()

        charset = input_charset or declared_charset(response.headers.get("content-type", ""))
        result = extract_table(
            response.content,
            base_url=response.url,
            table_selector=table_selector,
            table_index=table_index,
            include_links=include_links,
            include_attrs=include_attrs,
            parser=parser,
            encoding=charset,
        )
        page_records = result.records
        if include_source:
            page_records = [
                {**record, "_source_url": response.url} for record in page_records
            ]
        records.extend(page_records)
        page_summaries.append((response.url, len(page_records), result.width))

        if template_urls:
            continue

        soup = parse_html(response.content, parser, charset)
        next_url = find_next_url(soup, response.url)
        if not next_url:
            break
        url = next_url

    return records, page_summaries


def write_csv(
    records: list[dict[str, str]],
    output: Path,
    encoding: str = "utf-8-sig",
) -> None:
    fieldnames: list[str] = []
    for record in records:
        for key in record:
            if key not in fieldnames:
                fieldnames.append(key)

    with output.open("w", newline="", encoding=encoding) as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract paginated HTML tables into stable CSV rows."
    )
    parser.add_argument("url", help="first page to scrape")
    parser.add_argument("-o", "--output", type=Path, default=Path("table.csv"))
    parser.add_argument("--table-selector", help="CSS selector for the target table")
    parser.add_argument(
        "--table-index",
        type=int,
        help="zero-based table index in document order when no selector is given",
    )
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument(
        "--parser",
        default="html.parser",
        choices=["html.parser", "lxml", "html5lib"],
        help="BeautifulSoup parser backend",
    )
    parser.add_argument("--include-links", action="store_true")
    parser.add_argument("--include-attrs", action="store_true")
    parser.add_argument("--include-source", action="store_true")
    parser.add_argument(
        "--input-charset",
        help="override the charset declared by the server or HTML",
    )
    parser.add_argument(
        "--page-template",
        help='pagination URL template containing "{page}", starting at page 1',
    )
    parser.add_argument(
        "--required",
        action="append",
        default=[],
        help="normalized field that must be non-empty; repeatable",
    )
    parser.add_argument("--min-rows", type=int, default=1)
    parser.add_argument(
        "--encoding",
        default="utf-8-sig",
        choices=["utf-8", "utf-8-sig"],
        help="CSV encoding; utf-8-sig opens cleanly in Excel",
    )
    parser.add_argument(
        "--user-agent",
        default="table-scraper/1.0 (+https://stackpractices.com)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        records, page_summaries = crawl_tables(
            args.url,
            table_selector=args.table_selector,
            table_index=args.table_index,
            max_pages=args.max_pages,
            delay=args.delay,
            timeout=args.timeout,
            parser=args.parser,
            include_links=args.include_links,
            include_attrs=args.include_attrs,
            include_source=args.include_source,
            input_charset=args.input_charset,
            page_template=args.page_template,
            user_agent=args.user_agent,
        )
        validate_records(records, args.required, args.min_rows)
        write_csv(records, args.output, args.encoding)
    except (requests.RequestException, TableExtractionError, TableValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for page_url, row_count, width in page_summaries:
        print(f"page: {row_count} rows x {width} columns — {page_url}")
    print(f"wrote {len(records)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
