from __future__ import annotations

import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

import weread_annual as annual
import weread_export_fixed_v13 as app


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_daily_reading.csv"


def day(iso, *books):
    return {
        "date": iso,
        "year": int(iso[:4]),
        "totalSeconds": sum(seconds for _, _, seconds in books),
        "books": [{"bookId": key, "title": title, "seconds": seconds} for key, title, seconds in books],
    }


def test_streak_crosses_leap_day_and_month_but_not_year():
    a = ("1", "甲", 20)
    rows = [day(d, a) for d in ("2023-12-31", "2024-01-01", "2024-02-28", "2024-02-29", "2024-03-01")]
    rows.extend([day("2024-03-02", ("9", "乙", 0)), day("2024-03-03", a)])
    result = annual.summarize(rows[::-1], 2024)
    assert result.total == 100
    assert result.streak == 3
    assert result.streak_end == date(2024, 3, 1)
    assert len(result.daily) == 5
    assert len(result.books) == 1
    assert result.books[("1",)].days == 5
    assert annual.calendar_grid(result).count("<i ") == 366
    assert result.months[2][("1",)] == 40


def test_same_title_separate_ids_and_multiple_sessions_in_a_day():
    rows = [
        day("2026-01-01", ("a", "同名", 30), ("a", "同名", 1), ("b", "同名", 28)),
        day("2026-01-02", ("b", "同名", 2)),
    ]
    data = annual.summarize(rows, 2026)
    assert data.books[("a",)].days == 1
    assert data.books[("b",)].days == 2
    assert data.months[1].most_common(1) == [(("a",), 31)]
    assert len(annual.featured(data)) == 2
    with pytest.raises(ValueError, match="重复"):
        annual.summarize(rows * 2, 2026)
    with pytest.raises(ValueError, match="没有有效"):
        annual.summarize(rows, 2027)


def test_heatmap_bucket_boundaries_and_missing_days():
    rows = [day(f"2026-01-{i:02}", ("a", "甲", s)) for i, s in enumerate((0, 1, 1799, 1800, 3599, 3600, 7199, 7200), 1)]
    grid = annual.calendar_grid(annual.summarize(rows, 2026))
    for index, count in enumerate((1, 2, 2, 2, 1)):
        assert grid.count(f'class="c{index}"') == count
    assert grid.count('class="pending"') == 357


def test_text_cover_is_escaped_and_no_private_url_or_id_leaks():
    row = day("2026-03-27", ("private-id", "<script>secret</script>", 120))
    row["books"][0].update(coverData="javascript:alert(1)", cover="https://example.org/book")
    html = "".join(doc for _, doc in annual.documents(annual.summarize([row], 2026)))
    assert "&lt;script&gt;secret&lt;/script&gt;" in html
    for value in ("private-id", "example.org", "javascript:", "<script>"):
        assert value not in html


def test_progress_and_legend_use_elapsed_days_and_short_labels():
    data = annual.summarize(app.normalize_report_rows(app.read_daily_csv(FIXTURE)), 2026)
    assert data.total == 4500
    assert data.streak == 2
    posters = dict(annual.documents(data, "apple"))
    assert "66.7%" in posters["01_overview"]
    assert posters["01_overview"].count('<path d="M320 82') == 3
    for label in ("每日阅读时长", "&lt;30", "30–59", "60–119", "≥120"):
        assert label in posters["03_days"]
    assert "不足 30" not in posters["03_days"]
    assert "合成示例甲" in posters["02_months"]


def test_annual_cli_and_zip_offline(tmp_path, monkeypatch):
    sizes = []

    def capture(html, output, months, mode, width, height, scale, browser):
        assert html.is_file() and mode == "annual"
        sizes.append((width * scale, height * scale))
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"synthetic screenshot")

    monkeypatch.setattr(app, "screenshot_report_url", capture)
    args = app.build_parser().parse_args(
        [
            "--from-csv",
            str(FIXTURE),
            "--out-dir",
            str(tmp_path),
            "--annual",
            "2026",
            "--annual-format",
            "both",
            "--no-report",
            "--zip-png",
        ]
    )
    app.run(args)
    assert sizes == [(1179, 2556), (1440, 1920)] * 3
    assert not (tmp_path / "reading_report.html").exists()
    with zipfile.ZipFile(tmp_path / args.zip_name) as archive:
        assert len(set(archive.namelist())) == 6
    manifest = json.loads((tmp_path / args.manifest).read_text(encoding="utf-8"))
    assert manifest["status"] == "complete"
    assert len(manifest["outputs"]) == 7
    assert all((tmp_path / item["path"]).exists() for item in manifest["outputs"])
    assert "合成示例" not in json.dumps(manifest, ensure_ascii=False)
