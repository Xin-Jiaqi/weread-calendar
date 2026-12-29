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
    titles = tmp_path / "titles.json"
    titles.write_text('{"合成示例甲":"甲<短题>"}', encoding="utf-8")

    def capture(html, output, months, mode, width, height, scale, browser):
        assert html.is_file() and mode == "annual"
        doc = html.read_text(encoding="utf-8")
        assert "读者&amp;朋友的 2026" in doc
        assert output.parent.name.endswith("_light")
        if html.stem == "02_months":
            assert "合成示例甲" in doc
            assert "<b>甲&lt;短题&gt;</b><span>1月 · 45分钟</span>" in doc
        else:
            assert "短题" not in doc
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
            "--reader-name",
            "读者&朋友",
            "--annual-titles",
            str(titles),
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
    for private_text in ("合成示例", "读者", "短题"):
        assert private_text not in json.dumps(manifest, ensure_ascii=False)


def test_light_mosaic_and_ring_share_the_same_month_and_day_layouts():
    books = [(str(i), f"书目{i:02}", 1800 + i) for i in range(20)]
    data = annual.summarize([day("2026-01-01", *books)], 2026)
    light = dict(annual.documents(data, "light"))
    ring = dict(annual.documents(data, "light-ring"))
    assert light["01_overview"].count('class="cover type"') == 17
    assert "书目19" in light["01_overview"] and "书目00" not in light["01_overview"]
    assert "100.0%" in ring["01_overview"]
    assert len(annual.featured(data, "light")) == 17
    for page in ("02_months", "03_days"):
        assert light[page].split("<body")[1] == ring[page].split("<body")[1]
    assert "<header><span>2026</span></header>" in light["02_months"]


def test_light_without_titles_uses_reading_ring():
    data = annual.summarize([day("2026-01-01", ("a", "", 30))], 2026)
    doc = dict(annual.documents(data, "light"))["01_overview"]
    assert 'class="ring"' in doc
    assert 'class="art"' not in doc


def test_invalid_title_map_is_rejected_before_export(tmp_path):
    titles = tmp_path / "titles.json"
    titles.write_text('{"书目":123}', encoding="utf-8")
    args = app.build_parser().parse_args(["--annual", "2026", "--annual-titles", str(titles)])
    with pytest.raises(ValueError, match="annual-titles"):
        app.export_annual_pngs([day("2026-01-01", ("1", "书目", 30))], args)


def test_daily_average_uses_positive_reading_days_and_checks_continuity():
    a, b = ("a", "甲", 3600), ("b", "乙", 600)
    c = ("c", "丙", 2700)
    rows = [
        day("2026-01-29", b),
        day("2026-01-30", a, b, ("c", "丙", 0)),
        day("2026-01-31", a, b, c, c),
        day("2026-02-01", a, b, c, c),
        day("2026-02-03", a, b),
    ]
    data = annual.summarize(rows[::-1], 2026)
    winners = annual.highlights(data, True)
    assert [(item.book.title, item.amount, item.detail) for item in winners] == [
        ("甲", "4小时", "共读了 4 天"),
        ("乙", "5 天", "最长连读 4 天"),
        ("丙", "1小时30分钟", "连续读了 2 天"),
    ]
    pages = dict(annual.documents(data, "light"))
    assert "每月读得最久的一本书</p>" in pages["02_months"]
    assert "没读书" in pages["03_days"]
    assert "日均 1小时30分钟" in pages["03_days"]
    assert "丙" not in pages["02_months"]
    assert any(book.title == "丙" for book in annual.featured(data, "light-ring"))
    rows[3] = day("2026-02-02", a, b, c, c)
    changed = annual.summarize(rows, 2026)
    assert annual.highlights(changed, True)[-1].detail == "共读了 2 天"


def test_same_winner_does_not_award_highest_average_to_a_runner_up():
    data = annual.summarize([day("2026-02-14", ("a", "甲", 91), ("b", "乙", 90))], 2026)
    assert len(annual.highlights(data, True)) == 1
    assert "日均阅读最久" not in annual.reading_days(data, True)


def test_cover_replacements_are_simultaneous_and_only_change_the_collage():
    books = [(str(i), f"样书{i}", 60 - i) for i in range(18)]
    data = annual.summarize([day("2026-02-15", *books)], 2026)
    original = dict(annual.documents(data, "light"))
    data.cover_replacements = {"样书0": "样书1", "样书1": "样书17"}
    assert [b.title for b in annual.most_read(data)[:3]] == ["样书1", "样书17", "样书2"]
    changed = dict(annual.documents(data, "light"))
    assert "样书17" in changed["01_overview"] and "样书0" not in changed["01_overview"]
    for key in ("02_months", "03_days"):
        assert changed[key] == original[key]
    for invalid in ({"样书0": "样书1"}, {"样书17": "样书0"}, {"样书0": "不存在"}):
        data.cover_replacements = invalid
        with pytest.raises(ValueError):
            annual.most_read(data)
