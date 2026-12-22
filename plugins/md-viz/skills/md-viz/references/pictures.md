# Pictures

Every picture is made by one command. It writes a light and a dark SVG and prints the Markdown, or puts it into the README. `SCRIPTS` is the folder `scripts/` of this skill. Run the commands from the repository of the README. Where there is no `python`, the command is `python3`.

```sh
python SCRIPTS/svg_chart.py --type TYPE --spec spec.json --out docs/name.svg --readme README.md --slot name
```

`python SCRIPTS/svg_chart.py --help` lists the other options. The numbers in the examples are made up. The tests of md-viz run every example.

[your own drawing](#your-own-drawing) · [flow](#flow) · [layers](#layers) · [bar](#bar) · [line](#line) · [kpi](#kpi) · [timeline](#timeline) · [heatmap](#heatmap) · [waterfall](#waterfall) · [sankey](#sankey) · [donut](#donut) · [radar](#radar) · [hero](#hero) · [animation](#animation)

## Your own drawing

The main picture of a README shows the project at work on one small real example. Draw it as an SVG in the colors of the light theme. The file is its own source:

```sh
python SCRIPTS/svg_chart.py --type svg --spec docs/idea.svg --out docs/idea.svg --readme README.md --slot idea
```

This writes `docs/idea-dark.svg` with the dark colors. It also names every text that is too small for a phone, leaves the picture or its box, or lies on other text, and texts that can hardly be read in the light or the dark picture (a contrast below 3:1). It says nothing about a text when it does not know the color of the text or what lies behind it, for example on a gradient. It cannot check the place of text that is turned, skewed, stretched, on a path or moved by CSS. One warning names such texts: look at the picture yourself. The place of text with `textLength` is not checked either. Run the command again after each change.

The example shows what an invented log tool does with six lines:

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

Why a reader understands it without a caption:

- It shows the input and the result themselves, not sentences about them.
- An address has one color on both sides. What is left out is gray, with the reason.
- A time is a length, and the limit of one second is a line across all bars.
- It has no title, because the sentence above the picture says it. `<title>` and `<desc>` become the alt text; one or two sentences are enough. Without both, the command stops and asks for a `<title>` or `--alt`.

When you draw:

- 640 wide, at most 450 high, text of 18 px or more. That is 10 px on a phone.
- A letter of 18 px is about 10 px wide, 11 px in a fixed-width font, 18 px in Korean, Chinese or Japanese. Leave 10 % room, because every computer has other fonts.
- Everything is inside the file: no scripts, no web fonts, no external images. The command refuses them because GitHub blocks them.
- Give every text and every shape a `fill`. Without one it is black in both pictures.
- Use only these colors. Each has a partner for the dark theme. Inside a `<mask>`, a color says how much shows and stays as it is, so write it there as an attribute and not in `<style>`:

| Use | Light | Becomes dark |
|---|---|---|
| Background | `#ffffff` | `#0d1117` |
| Box | `#f6f8fa` | `#151b23` |
| Border | `#d1d9e0` | `#3d444d` |
| Empty track, grid | `#e6eaef` | `#262c36` |
| Text | `#1f2328` | `#f0f6fc` |
| Small text, arrows | `#59636e` | `#9198a1` |
| Marks that are not the point | `#8c959f` | `#767e89` |
| The point, first series | `#0969da` | `#4493f8` |
| Highlighted box, box of the first series | `#ddf4ff` | `#172840` |
| Second to eighth series | `#f47230` `#00b894` `#f2a600` `#ee7fac` `#008a17` `#6a4ce2` `#ec4647` | the matching dark ones |
| Box of the second to eighth series, with the strong color as its border | `#fff1e5` `#d6f6ee` `#fff8c5` `#ffeff7` `#dafbe1` `#f1ebff` `#ffebe9` | the matching dark ones |
| Good, attention, bad | `#1a7f37` `#9a6700` `#cf222e` | `#3fb950` `#d29922` `#f85149` |

## Keys that every type of chart has

| Key | Meaning |
|---|---|
| `title` | The message of the picture as a short sentence. Up to 3 lines |
| `show_title` | `false` keeps the title only in the alt text, for a picture below a sentence that says the same. Not for `hero`, which always shows it |
| `subtitle` | How to read it: unit, direction ("shorter is better"), period. Up to 2 lines. Also part of the alt text |
| `note` | Source, date or condition, below the picture. Up to 3 lines |
| `accent` | Main color: a name (`blue`, `orange`, `teal`, `yellow`, `pink`, `green`, `purple`, `red`) or a hex color. `kpi` has no main color: there each card takes a `color` |
| `row_name` | Heading of the first column in the table of `--table`, for example `"Month"`. It changes only that table. Not for `hero`, which has no table |

- A key that does not exist stops the command, so a spelling mistake cannot disappear.
- A series of `line` and `radar` has its name in `label`, like the entries of the other types. The names along a `line` are `labels`, as in `timeline`. The older keys `name` and `x` still work there.
- Colors also accept `good`, `warn`, `bad`, `rest` (gray) and `accent`. Names fit both themes. A hex color is moved toward black or white until it stands out from the background. An entry without a color gets one by itself: the first series, part or source gets `accent`, unless you give a color that looks like it to another one, and each further one gets a color that looks different from `accent` and from the colors you give, as long as enough are left. Bars without `series`, the tracks of a `timeline` and the increases of a `waterfall` all get `accent`.
- Numbers are written without separators: `1234567.5`. The picture shows 1,234,567.5. A year in `note` or `detail` has to be a text: `"2026"`. When a number needs its own form, such as `"about 3 GB"`, `flow` and `kpi` take the text as `value`, and `bar` has the key `text` for it.
- The width is 640 because text of 18 px is then 10 px on a phone. Leave `width` and `height` out.

## flow

What goes in, what happens to it, what comes out. 2 to 9 steps.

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

`label` is required. `note` explains the step. `value` is the amount that is left after the step and stands large at the right edge, with `detail` below it. A command or an option belongs into `label`. `code` uses a fixed-width font. `table` shows a few lines of real output; its first row holds the column names. `highlight` marks one step.

## layers

Which parts there are and what they use. Each layer uses the one below it.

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

A layer has `boxes` and may have `title`, `highlight` and `outside`. Each of the three gives it a frame. A box has a `label` and may have `note` (a text or a list of lines), `span` (how many columns wide), `highlight`, `outside` (a dashed border: not part of this project), `code` and `id` when two boxes have the same label. Arrows go from each layer to the next one, straight down. `to` names the boxes of the next layer that a box points to; the other boxes of the same layer then get an arrow only if they also have a `to`. `"arrows": false` leaves all arrows out.

## bar

Compare amounts. The bars start at zero.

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

With `panels`, the keys `unit`, `max`, `highlight` and `series` belong into each panel. For one chart leave `panels` out and give them and `items` directly. `max` draws the full length behind the bar, useful for percentages. `text` replaces the number at the bar. `highlight` names one label or a list and turns the others gray. `"orientation": "vertical"` draws columns when all labels fit.

Several values for each label:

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

`null` is a value that was not measured. It is shown as "–", not as zero. A `text` for it, such as "timeout", stands in the place of the dash. With `series`, `text` is a list with one entry for each value and `null` where the number stays, for example `[null, "timeout"]`. An empty text counts as `null`. With `series`, `highlight` names one of the series, and the bars are always horizontal.

## line

A development over time.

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

The axis starts at zero unless you set `min`. When you do, say so in the subtitle. `"area": false` removes the light area below a single line. The `label` of a single line stands below the title; when there is a `subtitle`, it takes that place and the label is only in the alt text and the table.

`null` is a value that was not measured. It leaves a gap in the line. The number at the end of the line is the last measured value.

## kpi

Two to six numbers that belong together. A sentence is often better.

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

`columns` sets the most cards next to each other. `color` marks a card at its left edge.

## timeline

Which track is active in which step.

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

`active` counts from 0. Without `labels`, `steps` sets the number of steps. Long labels use two lines. When some still have no room, the command names them.

## heatmap

Where the high values are in a table of numbers.

```json
{
  "title": "Most issues arrive on weekday afternoons",
  "rows": ["Morning", "Afternoon", "Night"],
  "columns": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  "matrix": [[12, 9, 14, 11, 8, 2, 1], [22, 25, 19, 30, 17, 4, 3], [5, 6, 4, 7, 9, 8, 6]]
}
```

`vmin` and `vmax` fix the ends of the color scale. With values below and above zero the scale has two colors and gray at zero. `null` is a value that was not measured. Its cell is empty, with a "–" when there is room.

## waterfall

How a start value becomes an end value.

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

The first item is the start. `"type": "total"` marks a sum, and the command stops when the sum is wrong. When the last item is one more step, give it `"type": "change"`: without a type, a last item that is not the sum stops the command. `color` can mark a change as `good` or `bad`.

## sankey

How amounts split from a left to a right side.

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

For more than two stages use a Mermaid `sankey-beta` block.

## donut

Parts of a whole, at most 8. For close values use `bar`.

```json
{
  "title": "Two thirds of the code is Python",
  "center_label": "files",
  "items": [{"label": "Python", "value": 62}, {"label": "TypeScript", "value": 24}, {"label": "Shell", "value": 8}]
}
```

With `"unit": "%"` the command warns when the sum is not 100. Rounded values may miss it a little.

## radar

The profile of one or two things on 3 to 12 scales with the same maximum. For exact comparison use `bar`.

```json
{
  "title": "Version 2 is stronger in tests, weaker in docs",
  "max": 5,
  "axes": ["Tests", "Docs", "Speed", "Security", "Setup"],
  "series": [{"label": "Version 1", "values": [2, 4, 3, 3, 4]}, {"label": "Version 2", "values": [5, 3, 4, 4, 4]}]
}
```

## hero

A title card, for example for a social preview. On the page itself the heading and one sentence do the same.

```json
{
  "title": "slowlog",
  "tagline": "Finds the slow requests in a web server log from the command line",
  "pills": ["Python", "No server", "MIT license"]
}
```

`kicker` is a line above the title.

## Animation

`gif_anim.py` shows steps one after the other and writes a still picture for readers who turned motion off.

```sh
python SCRIPTS/gif_anim.py --spec steps.json --out docs/steps.gif --readme README.md --slot steps
```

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

It plays three times and stops. `loops` changes that; 0 means without end. The letters are drawn pixel by pixel and cover the characters of an English keyboard. For other scripts use the `timeline` picture.
