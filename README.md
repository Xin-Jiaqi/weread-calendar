# weread-calendar（微信读书阅读月历生成器）
<img width="1448" height="1086" alt="ChatGPT Image 2026年5月23日 10_39_21" src="https://github.com/user-attachments/assets/52aee400-c649-45d4-ab58-3e2c39693ee1" />

一个在本地导出个人阅读记录并生成阅读日历可视化的 Alpha 工具。当前版本已经建立可安装入口、安全回归测试和 Python 3.11–3.14 CI；在线接口仍可能随平台变化。

它可以把你的微信读书阅读数据整理成：

- 每日阅读 CSV
- 交互式 HTML 阅读报告
- 每月阅读日历 PNG
- 年度阅读盘点 PNG，支持 iPhone 15 全屏和 3:4 竖版
- PNG 打包 ZIP

适合用来做个人阅读复盘、年度总结、Obsidian 记录、GitHub 项目展示或社交平台分享。

## 效果

本工具会根据你的微信读书阅读记录，生成类似“阅读月历”的视图：

- 每天读了哪些书
- 每天读了多久
- 每月阅读分布
- 多本书在同一天的阅读情况

## 使用方法

安装（Python 3.11 或更高版本）：

```bash
python -m pip install -e '.[image]'
```

运行脚本：

```bash
weread-calendar
```

首次运行时，程序会打开浏览器，请扫码登录微信读书。

Cookie 不再接受命令行参数，因为命令行历史和进程列表可能泄露凭证。无法扫码时使用 `--manual-cookie` 交互粘贴；选择保存时文件权限会限制为当前用户可读写，`--save-raw` 也不会保存 Cookie 值。

默认输出目录为：

```text
weread_export/
```

主要输出文件包括：

```text
weread_daily_reading.csv       每日阅读数据
reading_report.html            交互式阅读报告
weread_run_manifest.json       版本化运行完成度与失败项
monthly_png/                   每月阅读日历 PNG
weread_monthly_views.zip        PNG 打包文件
```

`weread_run_manifest.json` 使用 schema `1.0`，状态为 `complete`、`partial` 或 `failure`。它只记录输入文件名/哈希、汇总计数、失败 item ID、错误类别和相对输出路径，不写入 Cookie、书名、作者、原始接口响应或本地绝对路径。可用 `--manifest` 修改文件名或路径。

## 年度阅读盘点

用已有的每日 CSV 生成三张分享图，无需重新登录。单独指定输出目录可以保留原来的运行清单。

```bash
weread-calendar --from-csv weread_export/weread_daily_reading.csv \
  --annual 2026 --reader-name "小读者" --no-report --out-dir weread_export/recap
```

默认使用浅色书封主题，图片保存在 `annual_2026/iphone15_light/`。省略 `--reader-name` 时不署名。导出 PNG 需要本机有 Chrome、Edge、Chromium 或 Brave。生成时会尝试从受信任的图书 CDN 读取封面，取不到时用书名排版。请在分享前检查署名、书名和个人导入的文献。

- 第一张用阅读时间靠前的书封拼图，汇总阅读时长、书与文献种数、阅读天数和最长连续阅读天数。可用 `--annual-covers covers.json` 调整浅色书封主题的拼图。例如 `{"甲书": "乙书", "乙书": "丙书"}` 将原来甲、乙两处的封面分别换成乙、丙。请使用当年记录中的完整书名，替换只影响拼图。圆环主题用圆弧表示从元旦到最后一个阅读日的阅读天数占比。外圈从正上方顺时针逐日排列，线越长表示读得越久。
- 第二张按月展示阅读时间最长的书或文献。浅色主题在每个封面下分两行标出书名和月份、当月阅读时长。标题过长时，可传入 `--annual-titles titles.json`。文件内容如 `{"示例书名：一段很长的副标题": "示例书名"}`，仅改变第二页封面下方的文字，保留原始数据和封面。
- 第三张按日展示阅读时长与最长连续阅读的起止日期。空框表示当天在微信读书中没有阅读记录，最后一个阅读日之后留白。颜色按秒划分，分界为 30、60 和 120 分钟。

浅色第三页展示累计时长最长、阅读天数最多、日均阅读最久的书。同一本书只展示一次。日均时长按这本书的总时长除以实际阅读天数计算。同一天多次阅读计一天，只有全部阅读日期相连时，才把日均时长对应的天数写成“连续读了”。

年度统计只使用所选自然年中有日期且时长为正的记录。书目优先按书籍 ID 去重，缺失时按书名和作者区分。书目数包含读过的论文和未读完的书。跨年连续阅读只统计当年部分。重复日期会提示核对 CSV。

直接扫码更新，同时生成两种尺寸的年图和指定月份的月历。

```bash
weread-calendar --annual 2026 --annual-format both --png-months 2026-11 2026-12
```

`--annual-style` 可选 `light`（默认，浅色书封）、`light-ring`（浅色圆环）、`apple`（深色圆环）或 `paper`（纸张插画）。`--annual-format` 可选 `iphone15`（默认，1179 × 2556）、`portrait`（1440 × 1920）或 `both`。只指定年份时跳过月历 PNG，仍可使用 `--png-months` 或 `--export-png` 选择月历。使用 `--zip-png` 会打包本次生成的所有 PNG。

## 常用参数

指定输出目录：

```bash
python weread_export_fixed_v13.py --out-dir weread_export
```

只生成 HTML，不导出 PNG：

```bash
python weread_export_fixed_v13.py --export-png none
```

从已有 CSV 重新生成报告：

```bash
python weread_export_fixed_v13.py --from-csv weread_export/weread_daily_reading.csv
```

导出指定月份 PNG：

```bash
python weread_export_fixed_v13.py --png-months 2025-04 2025-05
```

自动打包 PNG：

```bash
python weread_export_fixed_v13.py --zip-png
```

部分书单来源或书籍请求失败时，程序保留已完成的输出，记录 `partial` 并默认返回非零退出码。使用 `--allow-partial` 可以接受这类结果。所有书籍请求都失败时，状态为 `failure`，始终返回非零退出码。

仓库的离线端到端测试使用 `tests/fixtures/synthetic_daily_reading.csv`，其中书名、作者和 ID 均为虚构内容，不包含真实用户数据。

<img width="1448" height="1086" alt="ChatGPT Image 2026年5月23日 10_44_19" src="https://github.com/user-attachments/assets/6092df82-e416-42b8-866b-e566ce81d956" />


## 关于微信读书的声明

本项目不是微信读书官方项目，也未与微信读书或腾讯公司建立任何形式的合作、授权或关联。

本工具仅用于个人学习、数据备份和阅读记录可视化。它不会破解、绕过或修改微信读书的服务，只是在用户本人登录后，读取用户自己账号下可访问的阅读相关数据。

使用本项目时，请遵守微信读书的用户协议、相关法律法规以及平台规则。请勿将本工具用于批量抓取、商业用途、侵犯他人权益或任何违反平台规则的行为。

如果微信读书接口、登录方式或页面结构发生变化，本工具可能会失效。

## 隐私声明

本工具在本地运行，默认不会上传你的 Cookie、阅读记录、书单、阅读时长或生成文件到任何第三方服务器。

你的数据默认只保存在本地输出目录中，例如：

```text
weread_export/
```

可能包含的本地文件包括：

- 阅读记录 CSV
- HTML 阅读报告
- PNG 图片
- 可选保存的 Cookie 文件
- 可选保存的原始 JSON 调试文件

请妥善保管这些文件，尤其是 Cookie 文件。Cookie 具有登录凭证性质，不要上传到 GitHub，不要分享给他人。

仓库已经提供 `.gitignore`，默认排除：

```gitignore
weread_export/
weread_cookie.txt
weread_cookies_raw.json
raw_json/
```

## 适合谁用

这个工具适合：

- 想整理自己微信读书阅读记录的人
- 想做年度阅读报告的人
- 想把阅读数据导入 Excel、Obsidian 或其他工具的人
- 想生成阅读月历图片进行分享的人

## 作者

辛嘉琪

## License

本项目源码仅供个人学习、研究和非商业使用。未经作者许可，不得用于商业服务、批量数据抓取、账号代管、第三方数据分析服务或任何违反微信读书平台规则的用途。

当前仓库尚未添加标准开源许可证，因此不应视为已经授权的开源软件；发布标准许可证前需要由作者确认最终公开范围。
