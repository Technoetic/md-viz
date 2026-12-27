# Gallery

The picture types of md-viz. Each picture is drawn from the example below it by [`examples/gallery.py`](../examples/gallery.py), and the tests draw them again. All keys: [pictures.md](../plugins/md-viz/skills/md-viz/references/pictures.md). [Back to the README](../README.md) ([English](../README.en.md))

## Your own drawing

The main picture of a README shows the project at work on one small real example. Draw it as an SVG in the colors of the light theme. The file is its own source:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/your-own-drawing-dark.svg">
  <img src="art/gallery/your-own-drawing.svg" width="640" alt="slowlog keeps the requests over one second and groups them by address. Four of six log lines take longer than one second. They become two groups: /search with a median of 1.8 seconds and /export with 4.3 seconds">
</picture>

<details><summary>SVG of this picture</summary>

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 278" font-size="18" font-family="-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'Malgun Gothic', sans-serif">
  <title>slowlog keeps the requests over one second and groups them by address</title>
  <desc>Four of six log lines take longer than one second. They become two groups: /search with a median of 1.8 seconds and /export with 4.3 seconds.</desc>
  <rect width="640" height="278" rx="12" fill="#ffffff"/>
  <g fill="#59636e"><text x="20" y="28">access.log</text><text x="424" y="28">slowlog</text><text x="150" y="28" text-anchor="middle">1 s</text></g>
  <g fill="#0969da"><rect x="106" y="52" width="84" height="16" rx="3"/><rect x="106" y="126" width="75" height="16" rx="3"/></g>
  <g fill="#f47230"><rect x="106" y="163" width="185" height="16" rx="3"/><rect x="106" y="237" width="194" height="16" rx="3"/></g>
  <g fill="#8c959f"><rect x="106" y="89" width="4" height="16"/><rect x="106" y="200" width="9" height="16"/></g>
  <path d="M150 38V262" stroke="#8c959f" stroke-width="1.5" stroke-dasharray="5 4"/>
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" fill="#1f2328">
    <text x="20" y="66">/search</text><text x="20" y="140">/search</text><text x="20" y="177">/export</text><text x="20" y="251">/export</text>
    <g fill="#59636e"><text x="20" y="103">/login</text><text x="20" y="214">/home</text></g>
  </g>
  <g fill="#1f2328"><text x="198" y="66">1.9 s</text><text x="189" y="140">1.7 s</text><text x="299" y="177">4.2 s</text><text x="308" y="251">4.4 s</text></g>
  <g fill="#59636e"><text x="162" y="103">0.1 s, left out</text><text x="162" y="214">0.2 s, left out</text></g>
  <g fill="none" stroke-width="2.5"><path d="M252 60C340 60 340 88 416 88M243 134C340 134 340 104 416 104" stroke="#0969da"/><path d="M356 171C390 171 385 199 416 199M362 245C390 245 385 215 416 215" stroke="#f47230"/></g>
  <g fill="#f6f8fa" stroke="#d1d9e0"><rect x="424" y="46" width="196" height="100" rx="8"/><rect x="424" y="157" width="196" height="100" rx="8"/></g>
  <rect x="424" y="46" width="6" height="100" fill="#0969da"/><rect x="424" y="157" width="6" height="100" fill="#f47230"/>
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="20" font-weight="600" fill="#1f2328"><text x="444" y="76">/search</text><text x="444" y="187">/export</text></g>
  <g fill="#59636e"><text x="444" y="102">2 slow requests</text><text x="444" y="128">median 1.8 s</text><text x="444" y="213">2 slow requests</text><text x="444" y="239">median 4.3 s</text></g>
</svg>
```

</details>

## flow

What goes in, what happens to it, what comes out. 2 to 9 steps.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/flow-dark.svg">
  <img src="art/gallery/flow.svg" width="640" alt="40,212 log lines in, 3 slow addresses out. access.log: one day of requests, 40,212 lines, 38 MB; slowlog filter: keeps requests over one second, 618 lines, 0.6 MB; slowlog group: counts them for each address, 27 addresses; slowlog top 3: prints the worst ones">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "40,212 log lines in, 3 slow addresses out",
  "steps": [
    {"label": "access.log", "note": "one day of requests", "value": "40,212 lines", "detail": "38 MB", "code": true},
    {"label": "slowlog filter", "note": "keeps requests over one second", "value": "618 lines", "detail": "0.6 MB", "code": true},
    {"label": "slowlog group", "note": "counts them for each address", "value": "27 addresses", "code": true},
    {"label": "slowlog top 3", "note": "prints the worst ones", "code": true,
     "table": [["Address", "Requests", "Median"], ["/search", "402", "1.8 s"], ["/export", "131", "4.2 s"], ["/login", "22", "1.1 s"]]}
  ]
}
```

</details>

## layers

Which parts there are and what they use. Each layer uses the one below it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/layers-dark.svg">
  <img src="art/gallery/layers.svg" width="640" alt="The shop and the app use the same three services. Web shop, Phone app → API server: orders, stock, search → PostgreSQL, Search index">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "The shop and the app use the same three services",
  "layers": [
    {"boxes": [{"label": "Web shop", "note": "browser"}, {"label": "Phone app", "note": "iOS and Android"}]},
    {"title": "API server", "highlight": true, "boxes": [
      {"label": "orders", "note": "writes", "to": ["PostgreSQL"]},
      {"label": "stock", "note": "reads and writes", "to": ["PostgreSQL"]},
      {"label": "search", "note": "only reads", "to": ["Search index"]}]},
    {"boxes": [
      {"label": "PostgreSQL", "note": ["one database", "version 15 or later"], "span": 2, "outside": true},
      {"label": "Search index", "note": "rebuilt every night"}]}
  ]
}
```

</details>

## bar

Compare amounts. The bars start at zero.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/bar-dark.svg">
  <img src="art/gallery/bar.svg" width="640" alt="The new parser is four times faster and needs more memory. Time to read 1 GB: shorter is better. Files read without an error: longer is better. Memory while reading: shorter is better. Time to read 1 GB, old: 12.4 s; Time to read 1 GB, new: 3.1 s; Files read without an error, old: 480 of 500; Files read without an error, new: 496 of 500; Memory while reading, old: 48 MB; Memory while reading, new: 61 MB">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "The new parser is four times faster and needs more memory",
  "panels": [
    {"title": "Time to read 1 GB", "subtitle": "shorter is better", "unit": "s", "highlight": "new",
     "items": [{"label": "old", "value": 12.4}, {"label": "new", "value": 3.1}]},
    {"title": "Files read without an error", "subtitle": "longer is better", "unit": "%", "max": 100, "highlight": "new",
     "items": [{"label": "old", "value": 96.0, "text": "480 of 500"}, {"label": "new", "value": 99.2, "text": "496 of 500"}]},
    {"title": "Memory while reading", "subtitle": "shorter is better", "unit": "MB", "highlight": "old",
     "items": [{"label": "old", "value": 48}, {"label": "new", "value": 61}]}
  ]
}
```

</details>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/bar-series-dark.svg">
  <img src="art/gallery/bar-series.svg" width="640" alt="With a cache the second run takes a fifth of the time. Seconds, shorter is better. build: first run 41 s, second run 7.9 s; test --all: first run 63.5 s, second run 12.8 s; deploy: first run 18.4 s, second run –">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "With a cache the second run takes a fifth of the time",
  "subtitle": "Seconds, shorter is better",
  "unit": "s",
  "series": ["first run", "second run"],
  "items": [
    {"label": "build", "values": [41.0, 7.9]},
    {"label": "test --all", "values": [63.5, 12.8]},
    {"label": "deploy", "values": [18.4, null]}
  ]
}
```

</details>

## line

A development over time.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/line-dark.svg">
  <img src="art/gallery/line.svg" width="640" alt="Uptime passed 99 % in July. The axis starts at 95 %. Jan: API 96%, Web 95.5%; Feb: API 97.1%, Web 96%; Mar: API 98.8%, Web 96.4%; Apr: API 98.2%, Web 97.2%; May: API 97.5%, Web 97%; Jun: API 98.9%, Web 97.3%; Jul: API 99.1%, Web 97.9%">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "Uptime passed 99 % in July",
  "subtitle": "The axis starts at 95 %",
  "unit": "%",
  "min": 95,
  "max": 100,
  "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"],
  "series": [
    {"label": "API", "values": [96, 97.1, 98.8, 98.2, 97.5, 98.9, 99.1]},
    {"label": "Web", "values": [95.5, 96, 96.4, 97.2, 97, 97.3, 97.9]}
  ]
}
```

</details>

## kpi

Two to six numbers that belong together. A sentence is often better.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/kpi-dark.svg">
  <img src="art/gallery/kpi.svg" width="640" alt="What one check costs. Time: 0.4 s, for 1,200 files; Memory: 31 MB; Findings: 12, 3 fewer, than version 2.1">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "What one check costs",
  "items": [
    {"label": "Time", "value": "0.4 s", "note": "for 1,200 files"},
    {"label": "Memory", "value": "31 MB"},
    {"label": "Findings", "value": 12, "delta": "3 fewer", "note": "than version 2.1"}
  ]
}
```

</details>

## timeline

Which track is active in which step.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/timeline-dark.svg">
  <img src="art/gallery/timeline.svg" width="640" alt="The release needs one week. Build: Mon, Tue; Review: Tue, Wed, Thu; Publish: Fri">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "The release needs one week",
  "labels": ["Mon", "Tue", "Wed", "Thu", "Fri"],
  "tracks": [
    {"label": "Build", "active": [0, 1]},
    {"label": "Review", "active": [1, 2, 3]},
    {"label": "Publish", "active": [4], "color": "teal"}
  ]
}
```

</details>

## heatmap

Where the high values are in a table of numbers.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/heatmap-dark.svg">
  <img src="art/gallery/heatmap.svg" width="640" alt="Most issues arrive on weekday afternoons. Morning: Mon 12, Tue 9, Wed 14, Thu 11, Fri 8, Sat 2, Sun 1; Afternoon: Mon 22, Tue 25, Wed 19, Thu 30, Fri 17, Sat 4, Sun 3; Night: Mon 5, Tue 6, Wed 4, Thu 7, Fri 9, Sat 8, Sun 6">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "Most issues arrive on weekday afternoons",
  "rows": ["Morning", "Afternoon", "Night"],
  "columns": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  "matrix": [[12, 9, 14, 11, 8, 2, 1], [22, 25, 19, 30, 17, 4, 3], [5, 6, 4, 7, 9, 8, 6]]
}
```

</details>

## waterfall

How a start value becomes an end value.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/waterfall-dark.svg">
  <img src="art/gallery/waterfall.svg" width="640" alt="The build is 325 seconds shorter. Before: 540 s; Cache: −210 s; Parallel tests: −140 s; New lint step: +25 s; After: 215 s">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "The build is 325 seconds shorter",
  "unit": "s",
  "items": [
    {"label": "Before", "value": 540},
    {"label": "Cache", "value": -210},
    {"label": "Parallel tests", "value": -140},
    {"label": "New lint step", "value": 25},
    {"label": "After", "value": 215, "type": "total"}
  ]
}
```

</details>

## sankey

How amounts split from a left to a right side.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/sankey-dark.svg">
  <img src="art/gallery/sankey.svg" width="640" alt="Five of six web requests never reach the database. Web: → Cache, 100; Web: → Database, 20; Mobile: → Database, 15">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "Five of six web requests never reach the database",
  "links": [
    {"source": "Web", "target": "Cache", "value": 100},
    {"source": "Web", "target": "Database", "value": 20},
    {"source": "Mobile", "target": "Database", "value": 15}
  ]
}
```

</details>

## donut

Parts of a whole, at most 8. For close values use `bar`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/donut-dark.svg">
  <img src="art/gallery/donut.svg" width="640" alt="Two thirds of the code is Python. Python: 62 · 66.0%; TypeScript: 24 · 25.5%; Shell: 8 · 8.5%">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "Two thirds of the code is Python",
  "center_label": "files",
  "items": [{"label": "Python", "value": 62}, {"label": "TypeScript", "value": 24}, {"label": "Shell", "value": 8}]
}
```

</details>

## radar

The profile of one or two things on 3 to 12 scales with the same maximum. For exact comparison use `bar`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/radar-dark.svg">
  <img src="art/gallery/radar.svg" width="640" alt="Version 2 is stronger in tests, weaker in docs. Tests: Version 1 2, Version 2 5; Docs: Version 1 4, Version 2 3; Speed: Version 1 3, Version 2 4; Security: Version 1 3, Version 2 4; Setup: Version 1 4, Version 2 4">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "Version 2 is stronger in tests, weaker in docs",
  "max": 5,
  "axes": ["Tests", "Docs", "Speed", "Security", "Setup"],
  "series": [{"label": "Version 1", "values": [2, 4, 3, 3, 4]}, {"label": "Version 2", "values": [5, 3, 4, 4, 4]}]
}
```

</details>

## hero

A title card, for example for a social preview. On the page itself the heading and one sentence do the same.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/hero-dark.svg">
  <img src="art/gallery/hero.svg" width="640" alt="slowlog. Finds the slow requests in a web server log from the command line; Python; No server; MIT license">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "slowlog",
  "tagline": "Finds the slow requests in a web server log from the command line",
  "pills": ["Python", "No server", "MIT license"]
}
```

</details>

## Animation

`gif_anim.py` shows steps one after the other and writes a still picture for readers who turned motion off.

<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="art/gallery/steps-dark.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="art/gallery/steps.png">
  <source media="(prefers-color-scheme: dark)" srcset="art/gallery/steps-dark.gif">
  <img src="art/gallery/steps.gif" width="640" alt="A cache miss costs two more steps">
</picture>

<details><summary>JSON of this picture</summary>

```json
{
  "title": "A cache miss costs two more steps",
  "labels": ["1", "2", "3", "4", "5", "6"],
  "duration_ms": 500,
  "tracks": [
    {"label": "Request", "active": [0, 4]},
    {"label": "Cache", "active": [1, 5], "color": "orange"},
    {"label": "Database", "active": [2, 3], "color": "teal"}
  ]
}
```

</details>

## From earlier versions

25 drawings that external tools made for earlier versions of this page, in Korean: [structure](structure.md), [data](data.md), [code and formulas](notation.md).
