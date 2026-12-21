from pathlib import Path

import pytest
from bs4 import BeautifulSoup

import table_scraper
from table_scraper import (
    TableExtractionError,
    TableValidationError,
    crawl_tables,
    declared_charset,
    extract_table,
    find_next_url,
    templated_page_urls,
    validate_records,
    write_csv,
)

FIXTURES = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, url: str, html: bytes, charset: str = "utf-8"):
        self.url = url
        self.content = html
        self.headers = {"content-type": f"text/html; charset={charset}"}

    def raise_for_status(self) -> None:
        pass


def install_fake_session(monkeypatch: pytest.MonkeyPatch, responses: dict[str, FakeResponse]) -> list:
    created = []

    class FakeSession:
        def __init__(self):
            self.headers = {}
            self.urls = []
            created.append(self)

        def get(self, url: str, timeout: float) -> FakeResponse:
            self.urls.append(url)
            return responses[url]

    monkeypatch.setattr(table_scraper.requests, "Session", FakeSession)
    return created


def one_team_page(team: str, next_href: str | None = None) -> bytes:
    next_link = f'<a rel="next" href="{next_href}">Next</a>' if next_href else ""
    return (
        "<table><tr><th>Team</th></tr>"
        f"<tr><td>{team}</td></tr></table>{next_link}"
    ).encode()


def test_missing_trailing_cells_keep_rectangular_shape():
    result = extract_table((FIXTURES / "minimized-missing-cells.html").read_bytes())

    assert result.headers == ["team", "wins", "losses", "ot_losses"]
    assert result.row_count == 2
    assert result.records[0]["ot_losses"] == ""
    assert result.records[1]["ot_losses"] == "8"


def test_rowspan_values_are_repeated_in_the_flat_grid():
    result = extract_table(
        (FIXTURES / "w3c-irregular.html").read_bytes(),
        table_index=1,
    )

    assert result.row_count == 5
    assert result.records[0]["poster_name"] == "Zodiac"
    assert result.records[1]["poster_name"] == "Zodiac"
    assert result.records[1]["sizes_available"] == "A1"


def test_multi_level_section_rows_become_a_column():
    result = extract_table(
        (FIXTURES / "w3c-multi-level.html").read_bytes(),
        table_index=1,
    )

    assert result.headers == ["table_section", "column_1", "studio", "apt", "chalet", "villa"]
    assert result.row_count == 6
    assert result.records[0]["table_section"] == "Paris"
    assert result.records[3]["table_section"] == "Rome"


def test_duplicate_headers_do_not_overwrite_columns():
    result = extract_table((FIXTURES / "minimized-duplicate-headers.html").read_bytes())

    assert result.headers == ["date", "value", "value_2"]
    assert result.records[0] == {
        "date": "2026-01-01",
        "value": "10",
        "value_2": "20",
    }


def test_repeated_header_rows_are_removed_from_data():
    result = extract_table((FIXTURES / "minimized-repeated-header-rows.html").read_bytes())

    assert result.row_count == 4
    assert [record["team"] for record in result.records] == [
        "Boston",
        "Buffalo",
        "Edmonton",
        "Calgary",
    ]


def test_nested_data_table_wins_over_layout_table():
    result = extract_table((FIXTURES / "minimized-nested-layout.html").read_bytes())

    assert result.headers == ["team", "wins", "losses"]
    assert result.row_count == 2


def test_rowspan_zero_extends_within_a_single_row_group():
    result = extract_table((FIXTURES / "minimized-invalid-spans.html").read_bytes())

    assert result.records[1]["team"] == "Boston"
    assert result.records[1]["results"] == "L"


def test_lxml_repairs_unclosed_rows_that_confuse_html_parser():
    html = (FIXTURES / "minimized-unclosed-row.html").read_bytes()

    broken = extract_table(html, parser="html.parser")
    repaired = extract_table(html, parser="lxml")

    assert broken.records[0]["losses_boston_44_24_buffalo_31_30"] != "24"
    assert repaired.headers == ["team", "wins", "losses"]
    assert repaired.records[0]["losses"] == "24"


def test_links_and_data_attributes_are_optional_columns():
    html = b"""
    <table>
      <tr><th>Name</th></tr>
      <tr><td data-id="42"><a href="/teams/boston">Boston</a></td></tr>
    </table>
    """

    result = extract_table(
        html,
        base_url="https://example.test/index.html",
        include_links=True,
        include_attrs=True,
    )

    assert result.records[0]["name"] == "Boston"
    assert result.records[0]["name_url"] == "https://example.test/teams/boston"
    assert result.records[0]["name_data_id"] == "42"

    plain = extract_table(html, base_url="https://example.test/index.html")
    assert "name_url" not in plain.records[0]
    assert "name_data_id" not in plain.records[0]


def test_validation_reports_short_or_empty_output():
    with pytest.raises(TableValidationError, match="expected at least 2"):
        validate_records([{"team": ""}], required_fields=["team"], min_rows=2)


def test_declared_charset_can_be_used_as_a_bytes_hint():
    assert declared_charset('text/html; charset="utf-8"') == "utf-8"
    html = "<table><tr><th>Ciudad</th></tr><tr><td>Málaga</td></tr></table>".encode("latin-1")

    result = extract_table(html, encoding="latin-1")

    assert result.records[0]["ciudad"] == "Málaga"


def test_next_link_detection_accepts_pagination_arrow():
    soup = BeautifulSoup(
        '<div class="pagination"><a href="?page_num=1">1</a><a href="?page_num=2">»</a></div>',
        "html.parser",
    )

    assert find_next_url(soup, "https://example.test/forms") == "https://example.test/forms?page_num=2"


def test_page_template_generates_absolute_page_urls():
    assert templated_page_urls("https://example.test/items?page={page}", 3) == [
        "https://example.test/items?page=1",
        "https://example.test/items?page=2",
        "https://example.test/items?page=3",
    ]

    with pytest.raises(TableExtractionError, match="page template"):
        templated_page_urls("https://example.test/items?page=1", 3)


def test_table_selector_selects_the_requested_table():
    html = b"""
    <table class="layout"><tr><td>noise</td></tr></table>
    <table class="results"><tr><th>Team</th></tr><tr><td>Boston</td></tr></table>
    """

    result = extract_table(html, table_selector="table.results")

    assert result.headers == ["team"]
    assert result.records == [{"team": "Boston"}]
    with pytest.raises(TableExtractionError, match="selector did not match"):
        extract_table(html, table_selector="div.results")


@pytest.mark.parametrize("parser", ["html.parser", "lxml", "html5lib"])
def test_rowspan_zero_stops_at_the_row_group_boundary(parser):
    html = b"""
    <table>
      <tr><th>Team</th><th>Result</th></tr>
      <tbody>
        <tr><td rowspan="0">Boston</td><td>W</td></tr>
        <tr><td>L</td></tr>
      </tbody>
      <tbody><tr><td>Buffalo</td><td>W</td></tr></tbody>
    </table>
    """

    result = extract_table(html, parser=parser)

    assert result.width == 2
    assert result.records == [
        {"team": "Boston", "result": "W"},
        {"team": "Boston", "result": "L"},
        {"team": "Buffalo", "result": "W"},
    ]


def test_write_csv_defaults_to_utf8_sig(tmp_path):
    output = tmp_path / "table.csv"

    write_csv([{"ciudad": "Málaga"}], output)

    data = output.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert "Málaga" in data.decode("utf-8-sig")


def test_crawl_follows_next_links_adds_source_and_respects_max_pages(monkeypatch):
    first = "https://example.test/items?page=1"
    second = "https://example.test/items?page=2"
    third = "https://example.test/items?page=3"
    responses = {
        first: FakeResponse(first, one_team_page("Boston", "/items?page=2")),
        second: FakeResponse(second, one_team_page("Buffalo", "/items?page=3")),
        third: FakeResponse(third, one_team_page("Calgary")),
    }
    created = install_fake_session(monkeypatch, responses)

    records, summaries = crawl_tables(
        first,
        max_pages=2,
        delay=0,
        include_source=True,
    )

    assert [record["team"] for record in records] == ["Boston", "Buffalo"]
    assert [record["_source_url"] for record in records] == [first, second]
    assert [url for url, _rows, _width in summaries] == [first, second]
    assert created[0].urls == [first, second]


def test_crawl_stops_when_pagination_repeats_a_url(monkeypatch):
    first = "https://example.test/items?page=1"
    second = "https://example.test/items?page=2"
    responses = {
        first: FakeResponse(first, one_team_page("Boston", "/items?page=2")),
        second: FakeResponse(second, one_team_page("Buffalo", "/items?page=1")),
    }
    created = install_fake_session(monkeypatch, responses)

    records, summaries = crawl_tables(first, max_pages=5, delay=0)

    assert len(records) == 2
    assert len(summaries) == 2
    assert created[0].urls == [first, second]


def test_crawl_page_template_uses_numbered_urls(monkeypatch):
    first = "https://example.test/items?page=1"
    second = "https://example.test/items?page=2"
    responses = {
        first: FakeResponse(first, one_team_page("Boston", "/ignored")),
        second: FakeResponse(second, one_team_page("Buffalo", "/ignored")),
    }
    created = install_fake_session(monkeypatch, responses)

    records, _summaries = crawl_tables(
        first,
        max_pages=2,
        delay=0,
        page_template="https://example.test/items?page={page}",
    )

    assert [record["team"] for record in records] == ["Boston", "Buffalo"]
    assert created[0].urls == [first, second]


def test_main_returns_nonzero_before_writing_invalid_output(monkeypatch, tmp_path):
    monkeypatch.setattr(
        table_scraper,
        "crawl_tables",
        lambda *args, **kwargs: ([{"team": ""}], [("https://example.test", 1, 1)]),
    )
    output = tmp_path / "invalid.csv"

    status = table_scraper.main(
        [
            "https://example.test",
            "--required",
            "team",
            "--min-rows",
            "1",
            "-o",
            str(output),
        ]
    )

    assert status == 1
    assert not output.exists()


@pytest.mark.parametrize(
    "anchor",
    [
        '<a href="?page=2" rel="next">2</a>',
        '<a href="?page=2">next</a>',
        '<a href="?page=2">›</a>',
        '<a href="?page=2">»</a>',
        '<a href="?page=2" aria-label="next page">2</a>',
    ],
)
def test_next_link_detection_accepts_documented_variants(anchor):
    soup = BeautifulSoup(anchor, "html.parser")

    assert find_next_url(soup, "https://example.test/items") == (
        "https://example.test/items?page=2"
    )


def test_crawl_waits_between_requests_and_uses_the_declared_user_agent(monkeypatch):
    first = "https://example.test/items?page=1"
    second = "https://example.test/items?page=2"
    responses = {
        first: FakeResponse(first, one_team_page("Boston", "/items?page=2")),
        second: FakeResponse(second, one_team_page("Buffalo")),
    }
    created = install_fake_session(monkeypatch, responses)
    monotonic_values = iter([100.0, 100.2, 100.5, 101.2])
    sleeps = []
    monkeypatch.setattr(table_scraper.time, "monotonic", lambda: next(monotonic_values))
    monkeypatch.setattr(table_scraper.time, "sleep", sleeps.append)

    crawl_tables(first, max_pages=2, delay=1.0, user_agent="verification-agent/1.0")

    assert sleeps == pytest.approx([0.7])
    assert created[0].headers["User-Agent"] == "verification-agent/1.0"


def test_declared_charset_is_used_and_input_charset_wins(monkeypatch):
    html = (
        "<table><tr><th>City</th></tr><tr><td>Málaga</td></tr></table>"
    ).encode("latin-1")
    declared_url = "https://example.test/declared"
    override_url = "https://example.test/override"
    responses = {
        declared_url: FakeResponse(declared_url, html, charset="latin-1"),
        override_url: FakeResponse(override_url, html, charset="utf-8"),
    }
    install_fake_session(monkeypatch, responses)

    declared_rows, _ = crawl_tables(declared_url)
    override_rows, _ = crawl_tables(override_url, input_charset="latin-1")

    assert declared_rows[0]["city"] == "Málaga"
    assert override_rows[0]["city"] == "Málaga"
