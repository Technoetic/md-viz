# files-to-prompt

[![PyPI](https://img.shields.io/pypi/v/files-to-prompt.svg)](https://pypi.org/project/files-to-prompt/)
[![Changelog](https://img.shields.io/github/v/release/simonw/files-to-prompt?include_prereleases&label=changelog)](https://github.com/simonw/files-to-prompt/releases)
[![Tests](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml/badge.svg)](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/simonw/files-to-prompt/blob/master/LICENSE)

Concatenate a directory full of files into a single prompt for use with LLMs. This command does what the picture shows:

```bash
files-to-prompt app
```

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="files-to-prompt turns the folder app into one text. main.py, todo.md and lib/util.py follow each other in the output, each with its path above it and --- as separator. The hidden file .gitignore and run.log, which .gitignore lists, are left out">
</picture>
<!-- md-viz:end:idea -->

[Installation](#installation) · [Usage](#usage) · [Options](#options) · [Choosing files](#choosing-files) · [Output formats](#output-formats) · [Reading from stdin](#reading-from-stdin) · [Development](#development)

## Installation

Install this tool using `pip`:

```bash
pip install files-to-prompt
```

## Usage

1. Provide the path to one or more files or directories. The prompt appears in the terminal:

   ```bash
   files-to-prompt path/to/file_or_directory [path/to/another/file_or_directory ...]
   ```

2. Or write it to a file, ready to paste or attach:

   ```bash
   files-to-prompt path/to/directory -o output.txt
   ```

Files that cannot be read as text, such as images, are skipped with a warning.

### Options

| You want | You use |
|---|---|
| [Only some file types](#choosing-files) | `-e py -e md` (`--extension`) |
| [Leave out files or folders](#choosing-files) | `--ignore "*.log" --ignore "temp*"` |
| [Leave out files, but no folders](#choosing-files) | `--ignore-files-only` with `--ignore` |
| [Files and folders starting with `.`](#choosing-files) | `--include-hidden` |
| [Files that `.gitignore` excludes](#choosing-files) | `--ignore-gitignore` |
| [Markdown code blocks](#--markdown-fenced-code-block-output) | `-m`, `--markdown` |
| [XML for Claude](#claude-xml-output) | `-c`, `--cxml` |
| [Line numbers](#line-numbers) | `-n`, `--line-numbers` |
| [The output in a file](#usage) | `-o output.txt` (`--output`) |
| [Paths from another command](#reading-from-stdin) | a pipe, with `-0` (`--null`) for names with spaces |

## Choosing files

What each option lets into the prompt, for the same folder `app` as above:

<!-- md-viz:start:choose -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/choose-dark.svg">
  <img src="docs/choose.svg" width="640" alt="Which files of the folder app each option puts into the prompt. No option: main.py, todo.md, lib/util.py. --include-hidden adds .gitignore. --ignore-gitignore adds run.log. -e py keeps main.py and lib/util.py. --ignore &quot;lib*&quot; keeps main.py and todo.md">
</picture>
<!-- md-viz:end:choose -->

- `-e` and `--ignore` can be used multiple times.
- `--ignore` patterns match file names and directory names. With `--ignore-files-only` they match only file names, so `--ignore "lib*" --ignore-files-only` keeps `lib/util.py`.
- Put patterns in quotes. The syntax is [fnmatch](https://docs.python.org/3/library/fnmatch.html): `*`, `?`, `[anychar]`, `[!notchars]`, and `[?]` for special character literals.

## Output formats

Without an option, each file is preceded by its relative path and separated by `---`, as in the first picture.

### --markdown fenced code block output

Useful for pasting into Markdown documents. `files-to-prompt app/lib --markdown` prints:

````
app/lib/util.py
```python
LIMIT = 100
```
````

The language tag is guessed based on the filename. If the code itself contains triple backticks, the wrapper around it uses one additional backtick.

<details>
<summary>Example of a file that contains triple backticks</summary>

`````
file_with_triple_backticks.md
````
This file has its own
```
fenced code blocks
```
Inside it.
````
`````

</details>

### Claude XML Output

Anthropic has provided [specific guidelines](https://docs.anthropic.com/claude/docs/long-context-window-tips) for optimally structuring prompts to take advantage of Claude's extended context window. `files-to-prompt app/lib --cxml` structures the output in this way:

```xml
<documents>
<document index="1">
<source>app/lib/util.py</source>
<document_content>
LIMIT = 100
</document_content>
</document>
</documents>
```

More files follow as `<document index="2">` and so on.

### Line numbers

`-n` works with all formats. `files-to-prompt files_to_prompt/cli.py -n` starts like this:

```
files_to_prompt/cli.py
---
  1  import os
  2  import sys
  3  from fnmatch import fnmatch
```

## Reading from stdin

The tool can also read paths from standard input, for example from `find`:

```bash
# Files modified in the last day
find . -type f -mtime -1 | files-to-prompt

# The same, and also README.md
find . -type f -mtime -1 | files-to-prompt README.md

# File names that contain spaces: separate the paths with NUL
find . -name "*.txt" -print0 | files-to-prompt --null
```

Keep `-type f`: when `find` also lists a directory, every file in it is added.

## Development

To contribute to this tool, first checkout the code. Then create a new virtual environment, install the dependencies and test dependencies, and run the tests:

```bash
cd files-to-prompt
python -m venv venv
source venv/bin/activate
pip install -e '.[test]'
pytest
```

For background on this project see [Building files-to-prompt entirely using Claude 3 Opus](https://simonwillison.net/2024/Apr/8/files-to-prompt/).
