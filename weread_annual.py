"""Year-in-reading posters from normalized daily rows. No login or remote assets here."""

from __future__ import annotations

import calendar
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from html import escape


@dataclass
class Reading:
    title: str
    cover: str = ""
    url: str = ""
    seconds: int = 0
    days: int = 0


@dataclass
class Year:
    year: int
    daily: dict[date, int] = field(default_factory=dict)
    books: dict[tuple, Reading] = field(default_factory=dict)
    months: dict[int, Counter] = field(default_factory=dict)
    streak: int = 0
    streak_end: date | None = None

    @property
    def last(self) -> date:
        return max(self.daily)

    @property
    def total(self) -> int:
        return sum(self.daily.values())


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
        seen = set()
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
            book.days += int(key not in seen)
            book.seconds += seconds
            result.months.setdefault(day.month, Counter())[key] += seconds
            seen.add(key)

    if not result.daily:
        raise ValueError(f"{year} 年没有有效的阅读时长。")
    previous, streak = None, 0
    for day in sorted(result.daily):
        streak = streak + 1 if previous and (day - previous).days == 1 else 1
        if streak > result.streak:
            result.streak, result.streak_end = streak, day
        previous = day
    return result


def featured(data: Year) -> list[Reading]:
    """Only these covers are needed, even for exports containing years of history."""
    if not data.books:
        return []
    keys = {totals.most_common(1)[0][0] for totals in data.months.values()}
    keys.add(max(data.books, key=lambda key: data.books[key].seconds))
    keys.add(max(data.books, key=lambda key: (data.books[key].days, data.books[key].seconds)))
    return [data.books[key] for key in sorted(keys)]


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


def by_month(data: Year) -> str:
    grid = []
    for month in range(1, 13):
        totals = data.months.get(month)
        if totals:
            key, seconds = totals.most_common(1)[0]
            cover = book_cover(data.books[key])
            label = duration(seconds)
        else:
            cover = '<div class="cover blank">✦</div>'
            label = "—"
        grid.append(f'<div class="pick">{cover}<p><b>{month:02}月</b> {label}</p></div>')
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


def reading_days(data: Year) -> str:
    end = data.streak_end
    start = end - timedelta(days=data.streak - 1)
    dates = f"{start.month} 月 {start.day} 日"
    if end != start:
        dates += f"至 {end.month} 月 {end.day} 日"
    records = []
    if data.books:
        longest = max(data.books.values(), key=lambda book: book.seconds)
        frequent = max(data.books.values(), key=lambda book: (book.days, book.seconds))
        for book, label, amount in [
            (longest, "阅读时间最长", duration(longest.seconds)),
            (frequent, "阅读天数最多", f"{frequent.days} 天"),
        ]:
            if records and frequent is longest:
                break
            records.append(f"""<article>{book_cover(book)}<div>
                <small>{label}</small><strong>{escape(book.title)}</strong><p>{amount}</p>
                </div></article>""")
    return f"""<h1>读书的 <em>{len(data.daily)}</em> 天</h1>
        <p class="subtitle">{dates}，连续读了 {data.streak} 天</p>
        <div class="chart-title">每日阅读时长<span>（分钟）</span></div>
        <section class="calendar">{calendar_grid(data)}</section>
        <div class="legend">
          <span><i class="c0"></i>无记录</span>
          <span><i class="c1"></i>&lt;30</span>
          <span><i class="c2"></i>30–59</span>
          <span><i class="c3"></i>60–119</span>
          <span><i class="c4"></i>≥120</span>
        </div>
        <section class="records">{''.join(records)}</section>"""


def activity(data: Year) -> str:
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
    return f"""<h1>{data.year} 阅读回顾</h1>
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


def documents(data: Year, style: str = "paper"):
    """One static page per PNG, safe to render without network or JavaScript."""
    dark = style == "apple"
    for number, (name, render) in enumerate(
        [
            ("overview", activity if dark else overview),
            ("months", by_month),
            ("days", reading_days),
        ],
        start=1,
    ):
        heading = "A YEAR IN BOOKS" if number == 1 else f"{data.year}　/　阅读年记"
        if dark:
            heading = "年度阅读" if number == 1 else f"{data.year} 阅读回顾"
        yield (
            f"{number:02}_{name}",
            f"""<!doctype html><html lang="zh-CN"><head>
        <meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
        <style>{STYLE}{DARK if dark else ""}</style></head><body class="{name}">
        <header><span>微信读书</span><b>✦</b><span>{heading}</span></header>
        {render(data)}
        <footer><span>记录至 {data.last:%Y.%m.%d}</span><b>✦</b><span>{number:02} &nbsp; / &nbsp; 03</span></footer>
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
