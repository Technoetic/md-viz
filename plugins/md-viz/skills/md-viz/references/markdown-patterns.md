# What GitHub draws itself

These parts need no image file. They follow the theme of the reader, stay searchable and are easy to edit. Use them when they fit, and an md-viz picture when they do not.

## Diagrams

Name the language of the code block `mermaid`. Leave out `style`, `classDef` and theme settings: GitHub then chooses colors that fit the light and the dark theme.

````markdown
```mermaid
sequenceDiagram
    participant U as User
    participant S as Server
    participant D as Database
    U->>S: GET /orders/7
    S->>D: read order 7
    D-->>S: row
    S-->>U: 200 with JSON
```
````

| Need | First line of the block |
|---|---|
| Parts with crossing lines or many levels | `flowchart LR` (left to right) or `flowchart TD` (down) |
| Messages in their order | `sequenceDiagram` |
| States and what changes them | `stateDiagram-v2` |
| Tables and their relations | `erDiagram` |
| Classes | `classDiagram` |
| Dates and durations | `gantt` or `timeline` |
| Amounts over several stages | `sankey-beta` |

- Mermaid shrinks a wide diagram until it fits. More than about five boxes in one row cannot be read on a phone: use `TD` or fewer boxes.
- Put texts with brackets, colons or quotes in double quotes: `A["load (cached)"]`. Break a line with `<br>`.
- For bars and lines `svg_chart.py` shows the values as text and keeps its size. Mermaid's `xychart-beta` and `pie` do not show all values.

## Formulas

Inline `$O(n \log n)$`, or a block. Explain every symbol in a sentence below it.

````markdown
```math
\text{speedup} = \frac{t_\text{before}}{t_\text{after}} = \frac{1.09\,\text{s}}{0.15\,\text{s}} \approx 7
```
````

## Maps

GeoJSON has the longitude first: `[126.9754, 37.5741]`.

````markdown
```geojson
{"type": "FeatureCollection", "features": [
  {"type": "Feature", "properties": {"title": "Station A"}, "geometry": {"type": "Point", "coordinates": [126.9754, 37.5741]}},
  {"type": "Feature", "properties": {"title": "Station B"}, "geometry": {"type": "Point", "coordinates": [126.9836, 37.5708]}}
]}
```
````

## Folded sections

The empty lines around the content are required.

````markdown
<details>
<summary>All 9 measurements (median 1.09 s)</summary>

| Run | Seconds |
|--:|--:|
| 1 | 1.11 |

</details>
````

## Alerts

`NOTE`, `TIP`, `IMPORTANT`, `WARNING` and `CAUTION`. One or two on a page. More of them hide each other.

```markdown
> [!WARNING]
> `--force` deletes the output folder without asking.
```

## Pictures for both themes

`svg_chart.py` prints this block. It also works for your own screenshots.

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/flow-dark.svg">
  <img src="docs/flow.svg" width="640" alt="3 million rows go in, 10 readable rows come out">
</picture>
```

Alt text says what the picture shows, with the important numbers. An empty `alt=""` is right only for decoration.

## Tables

For exact values that people look up. Put the unit in the header, align numbers to the right with `--:`, and keep it to two or three columns, because a phone shows no more without scrolling.

## Commands

- A command that readers copy stands alone in a block with the language `sh`, without the `$`. The copy button then copies something that runs.
- An example that shows what comes out is one block with the language `console`: the command after a `$`, then its output.
- `<kbd>Ctrl</kbd>+<kbd>C</kbd>` shows keys.

GitHub documents all of this under [Writing on GitHub](https://docs.github.com/en/get-started/writing-on-github).
