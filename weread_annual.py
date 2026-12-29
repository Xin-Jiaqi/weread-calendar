"""Year-in-reading posters from normalized daily rows. No login or remote assets here."""

from __future__ import annotations

import calendar
import math
import random
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from html import escape


@dataclass
class Reading:
    title: str
    cover: str = ""
    url: str = ""
    seconds: int = 0
    dates: set[date] = field(default_factory=set)
    caption: str = ""

    @property
    def days(self) -> int:
        return len(self.dates)


@dataclass
class Year:
    year: int
    daily: dict[date, int] = field(default_factory=dict)
    books: dict[tuple, Reading] = field(default_factory=dict)
    months: dict[int, Counter] = field(default_factory=dict)
    streak: int = 0
    streak_end: date | None = None
    cover_replacements: dict[str, str] = field(default_factory=dict)

    @property
    def last(self) -> date:
        return max(self.daily)

    @property
    def total(self) -> int:
        return sum(self.daily.values())


def longest_streak(dates: Iterable[date]) -> tuple[int, date | None]:
    """Given distinct reading dates, keep the earliest run when lengths tie."""
    previous, end = None, None
    streak = longest = 0
    for day in sorted(dates):
        streak = streak + 1 if previous and (day - previous).days == 1 else 1
        if streak > longest:
            longest, end = streak, day
        previous = day
    return longest, end


def summarize(rows: list[dict], year: int) -> Year:
    """Use dated seconds, retaining unknown titles in the daily total only."""
    result = Year(year)
    for row in rows:
        if row["year"] != year or row["totalSeconds"] <= 0:
            continue
        day = date.fromisoformat(row["date"])
        if day in result.daily:
            raise ValueError(f"{day} 有重复的每日汇总，请先核对 CSV。")
        result.daily[day] = row["totalSeconds"]
        for entry in row["books"]:
            title = entry["title"].strip()
            raw = entry.get("seconds")
            seconds = round(float(raw if raw not in (None, "") else float(entry.get("minutes") or 0) * 60))
            if not title or seconds <= 0:
                continue
            book_id = str(entry.get("bookId") or "").strip()
            key = (book_id,) if book_id else (title, str(entry.get("author") or "").strip())
            book = result.books.setdefault(key, Reading(title))
            book.cover = book.cover or str(entry.get("coverData") or "")
            book.url = book.url or str(entry.get("cover") or "")
            book.dates.add(day)
            book.seconds += seconds
            result.months.setdefault(day.month, Counter())[key] += seconds

    if not result.daily:
        raise ValueError(f"{year} 年没有有效的阅读时长。")
    result.streak, result.streak_end = longest_streak(result.daily)
    return result


def most_read(data: Year) -> list[Reading]:
    """Use a full cover mosaic for large libraries and a single row otherwise."""
    count = 17 if len(data.books) >= 15 else 3
    books = sorted(data.books.values(), key=lambda book: -book.seconds)[:count]
    if not data.cover_replacements:
        return books
    # Resolve all substitutions against the original layout so a jacket can move to another slot.
    by_title = {book.title: book for book in data.books.values()}
    if data.cover_replacements.keys() - {book.title for book in books}:
        raise ValueError("要替换的书不在原始封面拼图中。")
    if set(data.cover_replacements.values()) - by_title.keys():
        raise ValueError("新的封面书目不在当年的阅读记录中。")
    result = [by_title[data.cover_replacements[b.title]] if b.title in data.cover_replacements else b for b in books]
    if len({id(book) for book in result}) != len(result):
        raise ValueError("替换后有重复的封面，请同时指定原位置要换成的书。")
    return result


@dataclass(frozen=True)
class Highlight:
    book: Reading
    label: str
    amount: str
    detail: str = ""


def highlights(data: Year, light: bool) -> list[Highlight]:
    """Rank each metric over the whole year. Only days spent on this title count towards its mean."""
    books = data.books.values()
    if not books:
        return []
    longest = max(books, key=lambda book: book.seconds)
    frequent = max(books, key=lambda book: (book.days, book.seconds))
    records = [Highlight(longest, "阅读时间最长", duration(longest.seconds), f"共读了 {longest.days} 天")]
    if frequent is not longest:
        run, _ = longest_streak(frequent.dates)
        records.append(Highlight(frequent, "阅读天数最多", f"{frequent.days} 天", f"最长连读 {run} 天"))
    if light:
        best = max(books, key=lambda book: (book.seconds / book.days, book.days))
        if best is not longest and best is not frequent:
            consecutive = best.days > 1 and (max(best.dates) - min(best.dates)).days + 1 == best.days
            detail = f"连续读了 {best.days} 天" if consecutive else f"共读了 {best.days} 天"
            records.append(Highlight(best, "日均阅读最久", duration(best.seconds // best.days), detail))
    return records


def featured(data: Year, style: str = "paper") -> list[Reading]:
    """Only these covers are needed, even for exports containing years of history."""
    if not data.books:
        return []
    keys = {totals.most_common(1)[0][0] for totals in data.months.values()}
    selected = [data.books[key] for key in sorted(keys)]
    selected.extend(
        item.book for item in highlights(data, style in ("light", "light-ring")) if item.book not in selected
    )
    if style == "light":
        selected.extend(book for book in most_read(data) if book not in selected)
    return selected


def duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}秒"
    hours, minutes = divmod((seconds + 30) // 60, 60)
    return (f"{hours}小时" if hours else "") + (f"{minutes}分钟" if minutes else "")


def book_cover(book: Reading) -> str:
    # Imported documents often lack a public cover. Never put a remote URL in a poster.
    title = escape(book.title)
    if re.fullmatch(r"data:image/(?:png|jpeg|webp|gif);base64,[a-zA-Z0-9+/]+=*", book.cover):
        return f'<div class="cover"><img alt="{title}" src="{book.cover}"></div>'
    return f'<div class="cover type"><b>✦</b><span>{title}</span></div>'


def frontispiece() -> str:
    """Original bookplate. The night sky is deterministic across exports."""
    rng = random.Random(17)
    dots = "".join(
        f'<circle cx="{rng.randrange(18, 702)}" cy="{rng.randrange(14, 270)}" r="{rng.uniform(.4, 1.3):.1f}"/>'
        for _ in range(138)
    )
    stars = "".join(
        f'<use href="#spark" transform="translate({x} {y}) scale({s})"/>'
        for x, y, s in [
            (70, 157, 0.55),
            (129, 76, 1),
            (232, 116, 0.45),
            (476, 52, 0.7),
            (555, 172, 0.55),
            (640, 102, 1.2),
            (205, 34, 0.42),
            (311, 31, 0.38),
        ]
    )
    pages = "".join(f'<path d="M360 {315+i} Q{284-i*4} {189+i*8} {119-i*7.5} {191+i*9.7}"/>' for i in range(1, 9))
    waves = "".join(
        f'<path d="M0 {229+i*6} Q105 {195+i*6} 222 {249+i*6} T492 {250+i*5} T770 {213+i*5}"/>' for i in range(18)
    )
    return f"""<svg class="plate" viewBox="0 0 720 370" fill="none" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <path id="spark" d="M0-13Q1-1 10 0Q1 1 0 13Q-1 1-10 0Q-1-1 0-13Z"/>
      <pattern id="lines" width="5" height="5" patternUnits="userSpaceOnUse">
      <path d="M0 1H5" stroke="#122940" stroke-width="1.2"/></pattern>
      <g id="leaf" fill="#fff1d0">
        <path d="M360 322Q271 249 42 292L57 300Q245 266 360 340Z" fill="#ff784d"/>
        <path d="M360 328Q245 266 50 278L119 191Q299 187 360 315Z"/>
        <g stroke="#132d46" stroke-width="1.65">{pages}</g>
        <path d="M360 318Q279 167 127 172Q284 158 360 304Z"/>
        <path d="M360 312Q310 170 210 139Q311 150 360 298Z"/>
      </g>
    </defs>
    <g fill="#ffe9b7">{dots}{stars}</g>
    <circle cx="360" cy="184" r="108" fill="#ff774d"/>
    <path d="M252 184a108 108 0 0 0 216 0Z" fill="url(#lines)"/>
    <g transform="rotate(-19 360 178)">
      <ellipse cx="360" cy="178" rx="300" ry="58" stroke="#fcd6a0" stroke-width="1.2"/>
      <circle cx="601" cy="143" r="9" fill="#ffe6ad"/>
      <circle cx="146" cy="219" r="5" fill="#fff1d0"/>
    </g>
    <path fill="#122940" d="M0 230L82 200L125 216L182 190L242 209L290 166L350 217L413 180L449 204L522 166L633 226L720 201V370H0Z"/>
    <g stroke="#749db0" stroke-width="1" opacity=".76">{waves}</g>
    <path fill="#122940" d="M0 306Q190 262 360 332Q552 261 720 303V370H0Z"/>
    <use href="#leaf"/><use href="#leaf" transform="translate(720 0) scale(-1 1)"/>
    <path fill="#ff774d" d="M349 335Q360 326 371 335L378 365L361 355L346 364Z"/>
    </svg>"""


def overview(data: Year) -> str:
    hours, minutes = divmod((data.total + 30) // 60, 60)
    clock = (f"<em>{hours}</em> 小时 " if hours else "") + (f"<em>{minutes}</em> 分钟" if minutes else "")
    if data.total < 60:
        clock = f"<em>{data.total}</em> 秒"
    fields = [
        (len(data.daily), "天", "阅读天数"),
        (len(data.books) or "—", "种", "读过的书与文献"),
        (data.streak, "天", "最长连续阅读"),
    ]
    stats = "".join(f"<div><em>{value}</em> {unit}<small>{label}</small></div>" for value, unit, label in fields)
    return f"""
    <div class="year">{data.year}</div>
    <h1>我的阅读年记</h1>
    {frontispiece()}
    <div class="total-label">累计阅读</div>
    <section class="clock">{clock}</section>
    <section class="stats">{stats}</section>"""


def by_month(data: Year, light: bool = False) -> str:
    grid = []
    for month in range(1, 13):
        totals = data.months.get(month)
        title = "—"
        if totals:
            key, seconds = totals.most_common(1)[0]
            book = data.books[key]
            title = escape(book.caption or book.title)
            cover = book_cover(book)
            label = duration(seconds)
        else:
            cover = '<div class="cover blank">✦</div>'
            label = "—"
        if light:
            grid.append(f'<div class="pick">{cover}<b>{title}</b><span>{month}月 · {label}</span></div>')
        else:
            grid.append(f'<div class="pick">{cover}<p><b>{month:02}月</b> {label}</p></div>')
    if light:
        return f"""<h1>十二个月的书架</h1><p class="subtitle">每月读得最久的一本书</p>
            <section class="picks">{''.join(grid)}</section>"""
    return f"""<h1>十二个月的书架</h1><p class="subtitle">每月读得最久的书或文献 · 单月阅读时长</p>
        <section class="picks">{''.join(grid)}</section>"""


def calendar_grid(data: Year) -> str:
    last = data.last
    ticks = "".join(f"<span>{d if d in (1, 5, 10, 15, 20, 25, 31) else ''}</span>" for d in range(1, 32))
    rows = [f'<div class="ticks"><span>月/日</span>{ticks}</div>']
    for month in range(1, 13):
        cells = []
        for number in range(1, calendar.monthrange(data.year, month)[1] + 1):
            day = date(data.year, month, number)
            seconds = data.daily.get(day, 0)
            level = sum(seconds >= boundary for boundary in (1, 1800, 3600, 7200))
            shade = "pending" if day > last else f"c{level}"
            cells.append(f'<i class="{shade}"></i>')
        rows.append(f'<div><b>{month}月</b>{"".join(cells)}</div>')
    return "".join(rows)


def reading_days(data: Year, light: bool = False) -> str:
    end = data.streak_end
    start = end - timedelta(days=data.streak - 1)
    dates = f"{start.month} 月 {start.day} 日"
    if end != start:
        dates += f"至 {end.month} 月 {end.day} 日"
    records = []
    winners = highlights(data, light)
    trio = len(winners) == 3
    for item in winners:
        detail = f'<div class="detail">{item.detail}</div>' if trio else ""
        amount = item.amount
        if trio:
            amount = ("日均 " if item is winners[-1] else "累计 ") + amount
        records.append(f"""<article>{book_cover(item.book)}<div>
            <small>{item.label}</small><strong>{escape(item.book.title)}</strong>{detail}<p>{amount}</p>
            </div></article>""")
    return f"""<h1>读书的 <em>{len(data.daily)}</em> 天</h1>
        <p class="subtitle">{dates}，连续读了 {data.streak} 天</p>
        <section class="heatmap"><div class="chart-title">每日阅读时长<span>（分钟）</span></div>
        <section class="calendar">{calendar_grid(data)}</section>
        <div class="legend">
          <span><i class="c0"></i>{"没读书" if light else "无记录"}</span>
          <span><i class="c1"></i>&lt;30</span>
          <span><i class="c2"></i>30–59</span>
          <span><i class="c3"></i>60–119</span>
          <span><i class="c4"></i>≥120</span>
        </div></section>
        <section class="records{' trio' if trio else ''}">{''.join(records)}</section>"""


def activity(data: Year, light: bool = False) -> str:
    """An outer tick per elapsed day and an inner arc for the share of reading days."""
    start = date(data.year, 1, 1)
    elapsed = (data.last - start).days + 1
    ratio = len(data.daily) / elapsed
    # The two semicircular caps together cover one stroke width on the arc.
    cap = math.asin(16.5 / 207) / math.pi if ratio < 1 else 0
    rounded = ratio > cap
    arc = 100 * (ratio - cap if rounded else ratio)
    angle = -90 + (180 * cap if rounded else 0)
    ticks = []
    maximum = max(data.daily.values())
    for i in range(elapsed):
        seconds = data.daily.get(start + timedelta(days=i), 0)
        height = 7 + 61 * (seconds / maximum) ** 0.5
        ticks.append(
            f'<path d="M320 82v-{height:.2f}" transform="rotate({360*i/elapsed:.3f} 320 320)" '
            f'stroke="{"#71e5ff" if seconds else "#334051"}"/>'
        )
    total = duration(data.total)
    clock = re.sub(r"(\d+)", r"<em>\1</em>", total)
    heading = "阅读年记" if light else f"{data.year} 阅读回顾"
    return f"""<h1>{heading}</h1>
    <div class="ring">
      <svg viewBox="0 0 640 640" fill="none">
        <defs><linearGradient id="ice" x1="0" y1="1" x2="1" y2="0">
        <stop stop-color="#3267ff"/><stop offset=".52" stop-color="#14bdff"/>
        <stop offset="1" stop-color="#78ffe1"/></linearGradient></defs>
        <g stroke-width="2.1" stroke-linecap="round">{''.join(ticks)}</g>
        <circle cx="320" cy="320" r="207" stroke="#19314a" stroke-width="33"/>
        <circle cx="320" cy="320" r="207" stroke="url(#ice)" pathLength="100"
          stroke-dasharray="{arc:.5f} 100" stroke-linecap="{'round' if rounded else 'butt'}"
          stroke-width="33" transform="rotate({angle} 320 320)"/>
      </svg>
      <div class="ring-label">阅读天数<strong>{len(data.daily)}</strong>占比 {ratio:.1%}</div>
    </div>
    <section class="clock"><small>累计阅读</small>{clock}</section>
    <section class="stats">
      <div><small>读过的书与文献</small><em>{len(data.books) or "—"}</em> 种</div>
      <div><small>最长连续阅读</small><em>{data.streak}</em> 天</div>
    </section>"""


def bookshelf(data: Year) -> str:
    """Use the book jackets as a full-bleed illustration, with the longest reads near the centre."""
    books = most_read(data)
    if len(books) >= 15:
        # The columns are bottom-aligned so that cropped edges do not hide the main titles.
        layout = ((13, 6, 10), (15, 9, 2, 11), (14, 0, 3), (16, 8, 1, 12), (5, 7, 4))
        columns = "".join(
            "<div>" + "".join(book_cover(books[i]) for i in group if i < len(books)) + "</div>" for group in layout
        )
        artwork = f'<div class="mosaic">{columns}</div>'
    else:
        artwork = '<div class="few">' + "".join(book_cover(b) for b in books) + "</div>"
    clock = re.sub(r"(\d+)", r"<em>\1</em>", duration(data.total))
    return f"""<div class="art">{artwork}</div>
        <h1>阅读年记</h1>
        <section class="clock"><small>累计阅读</small>{clock}</section>
        <section class="stats">
          <div><em>{len(data.daily)}</em> 天<small>阅读天数</small></div>
          <div><em>{len(data.books) or "—"}</em> 种<small>书与文献</small></div>
          <div><em>{data.streak}</em> 天<small>最长连续阅读</small></div>
        </section>"""


def documents(data: Year, style: str = "paper", reader_name: str = ""):
    """One static page per PNG, safe to render without network or JavaScript."""
    dark = style == "apple"
    light = style in ("light", "light-ring")
    reader = escape(reader_name.strip())
    theme = LIGHT if light else DARK if dark else ""
    if style == "light" and not data.books:
        style = "light-ring"
    if style == "light-ring":
        theme += LIGHT_RING
    cover = {"light": bookshelf, "apple": activity, "light-ring": lambda year: activity(year, True), "paper": overview}[
        style
    ]
    for number, (name, render) in enumerate(
        [
            ("overview", cover),
            ("months", lambda year: by_month(year, light)),
            ("days", lambda year: reading_days(year, light)),
        ],
        start=1,
    ):
        heading = "A YEAR IN BOOKS" if number == 1 else f"{data.year}　/　阅读年记"
        if dark:
            heading = "年度阅读" if number == 1 else f"{data.year} 阅读回顾"
        label = "微信读书" if not reader else f"微信读书 · {reader}"
        if light:
            label = f"{reader}的 {data.year}" if reader else str(data.year)
            header = f"<header><span>{label}</span></header>"
            footer = f"<footer><span>微信读书</span><span>截至 {data.last:%Y.%m.%d}</span></footer>"
        else:
            header = f"<header><span>{label}</span><b>✦</b><span>{heading}</span></header>"
            footer = f"<footer><span>记录至 {data.last:%Y.%m.%d}</span><b>✦</b><span>{number:02} &nbsp; / &nbsp; 03</span></footer>"
        yield (
            f"{number:02}_{name}",
            f"""<!doctype html><html lang="zh-CN"><head>
        <meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
        <style>{STYLE}{theme}</style></head><body class="{name}">
        {header}{render(data)}{footer}
        </body></html>""",
        )


STYLE = """
* {box-sizing:border-box; margin:0}
body {
  --ink:#122940; --paper:#fcf4df; --red:#ba4226; --rule:#b6ae96;
  --serif:"Songti SC","STSong","Noto Serif CJK SC","SimSun",serif;
  --num:"Baskerville","Times New Roman",serif;
  width:720px; height:960px; position:relative; overflow:hidden;
  color:var(--ink); background:var(--paper); text-align:center;
  font-family:"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;
}
header,footer {
  position:absolute; left:44px; right:44px; display:flex; justify-content:space-between;
  align-items:center; font-size:17px; font-weight:500; letter-spacing:.8px;
}
header {top:28px; padding-bottom:14px; border-bottom:1px solid var(--rule)}
footer {bottom:25px; padding-top:14px; border-top:1px solid var(--rule); font-size:16px}
header b,footer b {position:absolute; left:50%; transform:translateX(-50%); font:24px serif; color:var(--red)}
h1 {font:700 54px/1.2 var(--serif); letter-spacing:5px; padding-top:89px}
em {font:400 1.14em/1 var(--num); color:var(--red); letter-spacing:-.025em}
.subtitle {font-size:20px; letter-spacing:1px; margin-top:10px}
.overview {--red:#ff845d; --rule:#71818b; background:var(--ink); color:var(--paper)}
.year {font:normal 134px/1 var(--num); letter-spacing:-6px; padding-top:74px}
.overview h1 {font-size:38px; padding:3px 0 0 10px; letter-spacing:11px}
.plate {width:100%; display:block}
.total-label {display:none}
.clock {font:600 28px/1 var(--serif); margin-top:2px}
.clock em {font-size:96px; color:var(--paper)}
.stats {display:flex; width:640px; margin:26px auto 0; justify-content:center; font-size:21px}
.stats div {width:33.33%; line-height:1}
.stats em {font-size:60px}
.stats small {display:block; font-size:19px; margin-top:8px; letter-spacing:1px}
.stats div+div {border-left:1px solid var(--rule)}
.picks {margin:32px 36px 0; display:grid; grid-template-columns:repeat(4,1fr); row-gap:28px}
.cover {
  position:relative; margin:auto; width:116px; height:166px;
  box-shadow:0 6px 10px -4px #33210d52,1px 1px 3px #33210d26;
  background:#eee5cf; border-radius:2px 4px 4px 2px; overflow:hidden;
}
.cover:after {content:""; position:absolute; inset:0; box-shadow:inset 1px 0 0 #0002;
  background:linear-gradient(to right,#0001,transparent 2%,#0002 3%,#fff2 5%,transparent 8%)}
.cover img {width:100%; height:100%; object-fit:fill}
.type {background:#184859; color:var(--paper); text-align:left; padding:11px 8px 0 12px;
  display:flex; flex-direction:column; justify-content:flex-start; font:600 12.5px/1.06 var(--num)}
.type b {color:#f7b373; padding-bottom:5px; margin-bottom:7px; border-bottom:1px solid; font:17px/1 serif}
.type span {display:-webkit-box; -webkit-line-clamp:9; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere}
.blank {box-shadow:none; display:grid; place-items:center; color:#9f967e; font-size:28px}
.pick p {font-size:15px; margin-top:12px; white-space:nowrap; font-variant-numeric:tabular-nums}
.pick p b {color:var(--red); margin-right:4px; font-size:16px}
.days {background:#faf2df}
.days h1 {padding-top:94px; font-size:55px}
.days h1 em {font-size:78px; letter-spacing:-1px; vertical-align:-3px}
.chart-title {margin:18px 44px 0; text-align:left; font-size:18px; font-weight:600}
.chart-title span {font-weight:400}
.calendar {margin:4px 42px 0}
.calendar .ticks {font-size:15px; color:#455967; height:28px}
.calendar div {height:28px; display:grid; grid-template-columns:46px repeat(31,1fr); place-items:center}
.calendar b,.ticks span:first-child {justify-self:start; font-size:16px; font-weight:500}
.calendar .ticks span:first-child {font-size:0.88em}
i {display:block; width:15px; height:21px; border-radius:3px}
.c0 {border:1.5px solid #8997a2}
.c1 {background:#b5d1e2} .c2 {background:#76a3c3} .c3 {background:#36678e} .c4 {background:#102c48}
.legend {display:grid; grid-template-columns:repeat(5,1fr); gap:10px; font-size:18px; margin:19px 44px 0; white-space:nowrap}
.legend i {width:100%; height:12px; margin-bottom:8px}
.records {margin:30px 42px 0; padding-top:26px; border-top:1px solid var(--rule);
  display:flex; justify-content:space-around; gap:28px; text-align:left}
article {display:flex; align-items:center; gap:20px; width:calc(50% - 14px)}
article .cover {width:94px; height:135px; flex-shrink:0; margin:0}
article .type {padding:10px; font-size:11px}
article small {font-size:17px; color:#73503a}
article strong {display:-webkit-box; font:700 26px/1.22 var(--serif); margin:10px 0;
  -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere}
article p {font-size:20px; font-weight:600; color:var(--red)}
/* Full-screen portrait. Reserve space for the sensor housing and gesture area. */
@media (max-aspect-ratio:1/2) {
  body {width:786px; height:1704px}
  header,footer {left:52px; right:52px; font-size:24px}
  header {top:132px; padding-bottom:22px}
  footer {bottom:96px; padding-top:23px}
  header b,footer b {font-size:32px}
  h1 {padding-top:228px; font-size:68px; letter-spacing:6px}
  .subtitle {font-size:26px; letter-spacing:.8px; margin-top:18px}
  .year {padding-top:235px; font-size:205px; letter-spacing:-10px}
  .overview h1 {font-size:55px; letter-spacing:15px}
  .plate {margin-top:55px}
  .total-label {display:block; margin-top:58px; font-size:26px; letter-spacing:6px}
  .clock {font-size:37px; margin-top:15px}
  .clock em {font-size:127px}
  .stats {margin-top:75px; width:698px; font-size:26px}
  .stats small {font-size:24px; margin-top:16px; letter-spacing:.5px}
  .stats em {font-size:81px}
  .picks {margin:47px 39px 0; grid-template-columns:repeat(3,1fr); row-gap:32px}
  .cover {width:145px; height:208px}
  .type {font-size:15.5px; padding:15px 10px 0 15px}
  .type b {font-size:20px; margin-bottom:10px}
  .pick p {font-size:21px; margin-top:13px}
  .pick p b {font-size:22px}
  .days h1 {padding-top:236px; font-size:68px}
  .days h1 em {font-size:109px}
  .chart-title {margin:40px 50px 0; font-size:26px}
  .calendar {margin:6px 48px 0}
  .calendar div {height:38px; grid-template-columns:58px repeat(31,1fr)}
  .calendar b,.ticks span:first-child {font-size:22px}
  .calendar .ticks {font-size:21px; height:46px}
  i {width:16px; height:28px; border-radius:4px}
  .legend {font-size:25px; margin:29px 51px 0; gap:11px}
  .legend i {height:18px; margin-bottom:12px}
  .records {margin:44px 52px 0; padding-top:36px; flex-direction:column; gap:30px}
  article {gap:45px; width:100%; padding:0 36px}
  article .cover {width:118px; height:169px}
  article small {font-size:24px}
  article strong {font-size:36px; margin:8px 0}
  article p {font-size:28px}
}
"""

DARK = """
body,body.overview,body.days {
  --ink:#f5f5f7; --red:#55d9ff; --rule:#ffffff26; --secondary:#a5acba;
  --num:system-ui,-apple-system,"PingFang SC",sans-serif; --serif:var(--num);
  background:#08090c; color:var(--ink); font-family:var(--num); font-optical-sizing:auto;
  letter-spacing:-.02em; font-variant-numeric:tabular-nums;
}
body.overview {background:radial-gradient(ellipse 84% 54% at 50% 34%,#0e2439 0%,#070b12 59%,#050609 100%)}
body.months {background:radial-gradient(ellipse at 10% 0%,#1b2a43,transparent 52%),#08090c}
header,footer {border:0; letter-spacing:0; color:var(--secondary); font-weight:500}
header span:first-child {color:var(--ink); font-weight:650}
header b,footer b,.overview header span:last-child {display:none}
h1,.days h1,.overview h1 {font:700 54px/1.15 var(--num); padding:76px 0 0; letter-spacing:-.04em}
.subtitle {font-size:20px; letter-spacing:0; color:#c0c6d1; margin-top:12px}
.ring {width:450px; position:relative; margin:15px auto 0}
.ring svg {display:block; width:100%}
.ring-label {position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
  justify-content:center; font-size:21px; color:#c0c9da; font-weight:500}
.ring-label strong {font-size:98px; color:white; font-weight:700; line-height:1.12; letter-spacing:-.065em;
  padding-right:5px; padding-bottom:8px}
em,.clock em,.days h1 em,.stats em {font-style:normal; font-weight:650; letter-spacing:-.05em}
.clock {font-size:26px; margin-top:11px; font-weight:500}
.clock em {font-size:76px; margin:0 7px 0 12px; color:var(--red)}
.stats {margin-top:33px; font-weight:500}
.stats div {width:44%}
.stats em {font-size:54px; color:var(--ink)}
.stats small,.clock small {display:block; font-size:20px; font-weight:500; color:var(--secondary);
  margin:0 0 12px; letter-spacing:0}
.pick p {color:#c6cdd9; font-weight:500}
.pick p b {color:white; font-weight:650}
.cover {border-radius:3px 8px 8px 3px; box-shadow:0 9px 18px #0007}
.cover:after {box-shadow:inset 0 0 0 1px #fff2}
.type {background:linear-gradient(145deg,#326393,#122335); text-align:left; color:white;
  font-family:"Times New Roman",serif; letter-spacing:0}
.type b {color:#93d7ff}
.blank {background:#212532; color:#9099a5}
.days h1 em {font-size:1.08em; vertical-align:baseline}
.chart-title {margin-top:27px}
.chart-title span,.calendar .ticks,article small {color:var(--secondary)}
.calendar b {color:#dce4ef}
.c0 {border:1.5px solid #647084}
.c1 {background:#234b75} .c2 {background:#197bb5} .c3 {background:#32bbf2} .c4 {background:#a4eeff}
.legend {font-weight:550; color:#e5e9ef}
article strong {letter-spacing:-.02em}
article p {font-weight:600}
@media (max-aspect-ratio:1/2) {
  header {font-size:27px}
  footer {font-size:25px}
  h1,.days h1,.overview h1 {padding-top:216px; font-size:71px}
  .subtitle {font-size:27px; margin-top:18px}
  .ring {width:706px; margin-top:46px}
  .ring-label {font-size:32px}
  .ring-label strong {font-size:158px; padding-right:9px; padding-bottom:16px}
  .clock {font-size:39px; margin-top:58px}
  .clock em {font-size:111px; margin:0 11px 0 20px}
  .stats {margin-top:66px; width:725px; font-size:31px}
  .stats div {width:48%}
  .stats em {font-size:85px}
  .stats small,.clock small {font-size:29px; margin:0 0 20px}
  .picks {margin-top:53px; row-gap:36px}
  .pick p {font-size:22px}
  .pick p b {font-size:23px}
  .days h1 {padding-top:222px}
  .days h1 em {font-size:1.1em}
  .chart-title {margin-top:49px; font-size:28px}
  .calendar {margin-top:12px}
  .calendar .ticks {font-size:23px}
  .calendar div {height:38px}
  .legend {font-size:27px}
  .legend i {height:16px; border-radius:8px}
  .records {margin-top:45px; padding-top:40px}
  article {padding:0 10px; gap:37px}
  article small {font-size:25px}
  article strong {font-size:37px}
}
"""

LIGHT_RING = """
body.overview {background:linear-gradient(#fffbf6,#fff5ed 37%,#fff 69%)}
.overview h1 {padding:63px 0 0; font-size:49px}
.ring {width:461px; margin:14px auto 0; position:relative}
.ring svg {display:block; width:100%}
.ring #ice stop:nth-child(1) {stop-color:#ffbb28}
.ring #ice stop:nth-child(2) {stop-color:#ff6b00}
.ring #ice stop:nth-child(3) {stop-color:#ff3650}
.ring circle:first-of-type {stroke:#ffe3d0}
.ring path {stroke:#fb7414}
.ring path[stroke="#334051"] {stroke:#d8ceca}
.ring-label {position:absolute; inset:0; display:flex; flex-direction:column; justify-content:center;
  font-size:21px; color:var(--muted); font-weight:500}
.ring-label strong {font-size:100px; color:var(--ink); font-weight:720; line-height:1.15; letter-spacing:-.05em;
  padding-right:5px; padding-bottom:5px}
.clock {margin-top:11px}
.clock em {font-size:73px}
.stats {margin-top:36px}
.stats div {width:42%}
.stats small {margin:0 0 13px}
@media (max-aspect-ratio:1/2) {
  .overview h1 {padding-top:186px; font-size:76px}
  .ring {width:695px; margin-top:55px}
  .ring-label {font-size:32px}
  .ring-label strong {font-size:158px; padding-right:9px; padding-bottom:13px}
  .clock {margin-top:58px}
  .clock em {font-size:115px}
  .stats {margin-top:70px}
  .stats div {width:48%}
  .stats small {margin-bottom:21px}
  .stats em {font-size:76px}
}
"""

LIGHT = """
body,body.overview,body.days {
  --ink:#1c1b19; --muted:#6b6965; --accent:#ae5025; --rule:#dcdad6;
  --ui:-apple-system,BlinkMacSystemFont,system-ui,"PingFang SC","Microsoft YaHei",sans-serif;
  --num:var(--ui); --red:var(--accent);
  background:linear-gradient(162deg,#f8f6f2,#fffefa 47%,#fff); color:var(--ink);
  font:400 20px var(--ui); letter-spacing:-.015em; font-optical-sizing:auto;
}
header,footer {left:49px; right:49px; padding:0; border:0; letter-spacing:0}
header {top:33px; color:var(--accent); font-size:20px; font-weight:600}
header span {text-overflow:ellipsis; white-space:nowrap; overflow:hidden}
footer {bottom:26px; font-size:16px; font-weight:450; color:var(--muted)}
h1,.overview h1,.days h1 {text-align:left; margin-left:47px; font:700 49px/1.18 var(--serif);
  letter-spacing:-.015em; padding:66px 0 0}
.subtitle {text-align:left; margin:9px 0 0 49px; font-size:19px; color:var(--muted); letter-spacing:0}
.cover {border-radius:2px 5px 5px 2px; box-shadow:0 2px 2px #120f0a12,0 8px 12px -4px #20160a38}
.cover:after {box-shadow:inset 0 0 0 1px #0000000e;
  background:linear-gradient(90deg,#0001,#fff2 1%,#0002 3%,#fff2 4.8%,transparent 8%)}
.type {font-family:"Times New Roman",serif; color:white; background:linear-gradient(145deg,#56718b,#21384d)}
.type b {color:#c7d9eb}
.overview:has(.art) {background:linear-gradient(#f2efea,#fffefa 62%,white)}
.overview:has(.art) header {top:467px}
.art {height:443px; position:relative}
.mosaic {display:flex; gap:15px; justify-content:center; position:absolute; width:100%;
  left:-18px; bottom:57px; align-items:flex-end; transform:rotate(-9deg)}
.mosaic > div {flex-shrink:0}
.mosaic > div:nth-child(2n) {transform:translateY(-57px)}
.mosaic > div:nth-child(3) {transform:translateY(55px)}
.mosaic .cover {width:116px; height:166px; margin-top:13px;
  box-shadow:0 1px 3px #32271620,0 12px 19px -8px #2a200f65,0 4px 6px -2px #46321d28}
.mosaic .type {font-size:16px; padding:15px}
.few {display:flex; height:100%; align-items:center; justify-content:center; gap:26px}
.few .cover {width:25%; height:auto; aspect-ratio:250/360; margin:0}
.overview h1 {font-size:57px; padding-top:58px}
.clock {font:500 27px/1.1 var(--ui); text-align:left; margin:29px 0 0 47px}
.clock em,.stats em {font-weight:620; font-style:normal; color:var(--ink); letter-spacing:-.046em}
.clock em {font-size:86px; margin-right:9px}
.clock em+em {margin-left:18px}
.stats {margin:47px 49px 0; font-weight:500; width:auto; font-size:20px; text-align:left; justify-content:space-between}
.stats div {width:auto}
.stats div+div {border:none}
.stats em {font-size:49px}
.stats small,.clock small {display:block; color:var(--muted); font-size:19px; font-weight:450;
  letter-spacing:0; margin-top:11px}
.clock small {margin:0 0 9px; font-weight:500}
.picks {margin:32px 32px 0; row-gap:29px; grid-template-columns:repeat(4,minmax(0,1fr))}
.pick .cover {width:102px; height:146px}
.pick .type {font-size:11px; padding:9px 7px 0 10px}
.pick > b,.pick > span {display:block; font:600 17px/1.22 var(--ui); white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; margin:11px 3px 0}
.pick > span {font-weight:400; margin-top:5px; font-size:14.5px; color:var(--muted)}
.days h1 em {font:600 1.04em/1 var(--ui); letter-spacing:-.04em; vertical-align:baseline}
.heatmap {margin:32px 48px 0}
.chart-title,.calendar,.legend {margin:0}
.chart-title {font-weight:600; font-size:19px}
.chart-title span,.calendar .ticks,article small {color:var(--muted)}
.calendar {margin-top:8px}
.calendar div {height:26px; grid-template-columns:43px repeat(31,1fr)}
.calendar i {width:14px; height:19px; border-radius:3px}
.c0 {border:1px solid #c7beb2}
.c1 {background:#f7d9bc} .c2 {background:#efab74} .c3 {background:#dc7034} .c4 {background:#923715}
.legend {margin-top:18px; font-size:16px; font-weight:500; color:#504d48}
.legend i {border-radius:4px; height:10px}
.records {margin:30px 47px 0; padding-top:33px; border-color:var(--rule)}
article .cover {width:88px; height:127px}
article strong {font:600 25px/1.2 var(--ui); margin:7px 0}
article p {font-weight:550; color:var(--accent)}
.trio {gap:0; text-align:center; margin-top:20px; padding-top:18px}
.trio article {flex-direction:column; width:33.333%; gap:9px; padding:0}
.trio article .cover {width:77px; height:110px}
.trio article > div:last-child {max-width:100%}
.trio article strong {font-size:22px; margin:4px 0; -webkit-line-clamp:1}
.trio article p {font-size:17.5px; white-space:nowrap}
.detail {margin-block:5px; font-size:16px; color:var(--muted)}
@media (max-aspect-ratio:1/2) {
  header,footer {left:55px; right:55px}
  header {top:129px; font-size:29px}
  footer {bottom:94px; font-size:24px}
  h1,.days h1 {font-size:72px; margin-left:52px; padding-top:184px}
  .subtitle {margin:15px 0 0 55px; font-size:27px}
  .art {height:840px}
  .overview:has(.art) header {top:885px; font-size:34px}
  .overview h1 {margin-left:51px; font-size:96px; padding-top:107px}
  .mosaic {left:0; bottom:100px; gap:22px; transform:rotate(-11deg)}
  .mosaic .cover {width:186px; height:267px; margin-top:22px; border-radius:3px 8px 8px 3px}
  .mosaic > div:nth-child(2n) {transform:translateY(-106px)}
  .mosaic > div:nth-child(3) {transform:translateY(72px)}
  .mosaic .type {font-size:19px; padding:22px}
  .clock {margin:58px 0 0 52px; font-size:40px}
  .clock em {font-size:127px; margin-right:12px}
  .clock em+em {margin-left:25px}
  .stats {margin:86px 55px 0; font-size:27px}
  .stats em {font-size:67px}
  .stats small,.clock small {font-size:26px; margin-top:17px}
  .clock small {margin:0 0 12px}
  .picks {margin:46px 38px 0; row-gap:32px; grid-template-columns:repeat(3,minmax(0,1fr))}
  .pick .cover {width:130px; height:186px}
  .pick .type {font-size:14.5px; padding:12px 8px 0 14px}
  .pick > b {font-size:25px; margin-top:15px}
  .pick > span {font-size:21.5px; margin-top:6px}
  .heatmap {margin:65px 54px 0}
  .chart-title {font-size:29px}
  .calendar {margin-top:15px}
  .calendar div {height:37px; grid-template-columns:55px repeat(31,1fr)}
  .calendar .ticks {font-size:22px; height:43px}
  .calendar i {width:15.5px; height:27px; border-radius:4px}
  .legend {margin-top:25px; font-size:24px}
  .legend i {height:13px; margin-bottom:12px}
  .records {flex-direction:row; margin:62px 55px 0; padding-top:50px; gap:28px; text-align:center}
  article {width:calc(50% - 14px); flex-direction:column; padding:0; gap:25px}
  article .cover {width:142px; height:204px}
  article small {font-size:23px}
  article strong {font-size:32px; margin:10px 0}
  article p {font-size:26px}
  .trio {margin:53px 38px 0; padding-top:46px; gap:0}
  .trio article {gap:21px}
  .trio article .cover {width:142px; height:204px}
  .trio article strong {font-size:31px; margin:8px 0}
  .trio article p {font-size:24px}
  .detail {font-size:23px; margin-block:8px}
}
"""
