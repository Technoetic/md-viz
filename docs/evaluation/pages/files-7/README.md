# files-to-prompt

[![PyPI](https://img.shields.io/pypi/v/files-to-prompt.svg)](https://pypi.org/project/files-to-prompt/)
[![Changelog](https://img.shields.io/github/v/release/simonw/files-to-prompt?include_prereleases&label=changelog)](https://github.com/simonw/files-to-prompt/releases)
[![Tests](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml/badge.svg)](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/simonw/files-to-prompt/blob/master/LICENSE)

Concatenate a directory full of files into a single prompt for use with LLMs. Every file is preceded by its path.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="files-to-prompt turns the files of a directory into one text. files-to-prompt my_directory --ignore &quot;*.log&quot; puts file1.txt, file2.txt and subdirectory/file3.txt into one text, each below its path. The hidden file and temp.log are left out">
</picture>
<!-- md-viz:end:idea -->

[Installation](#installation) · [Usage](#usage) · [Options](#options) · [Which files are included](#example) · [stdin](#reading-from-stdin) · [Claude XML](#claude-xml-output) · [Markdown](#--markdown-fenced-code-block-output) · [Development](#development)

## Installation

Install this tool using `pip`:

```bash
pip install files-to-prompt
```

## Usage

1. Provide the path to one or more files or directories:

   ```bash
   files-to-prompt path/to/file_or_directory [path/to/another/file_or_directory ...]
   ```

2. Leave out what the model does not need, as in the picture:

   ```bash
   files-to-prompt my_directory --ignore "*.log"
   ```

3. Write the result to a file instead of the console, ready to paste or upload:

   ```bash
   files-to-prompt my_directory --ignore "*.log" -o output.txt
   ```

Hidden files and files matched by a `.gitignore` are left out unless you ask for them.

### Options

| You want | You use |
|---|---|
| [Only some file types](#example) | `-e txt -e md`<br>`--extension` |
| [Leave out names that match a pattern](#ignore-patterns) | `--ignore "*.log"` |
| [Apply the patterns to files, not directories](#ignore-patterns) | `--ignore-files-only` |
| [Hidden files and directories too](#example) | `--include-hidden` |
| [Files that `.gitignore` excludes too](#ignore-patterns) | `--ignore-gitignore` |
| [Claude XML format](#claude-xml-output) | `-c`, `--cxml` |
| [Markdown with fenced code blocks](#--markdown-fenced-code-block-output) | `-m`, `--markdown` |
| [Line numbers](#line-numbers) | `-n`, `--line-numbers` |
| [The result in a file](#usage) | `-o output.txt`<br>`--output` |
| [Paths from stdin that contain spaces](#reading-from-stdin) | `-0`, `--null` |

`-e` and `--ignore` can be used multiple times.

### Example

The same `my_directory` with one option at a time:

<!-- md-viz:start:options -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/options-dark.svg">
  <img src="docs/options.svg" width="640" alt="Which files of my_directory each option puts into the prompt. Without an option: file1.txt, file2.txt, temp.log and subdirectory/file3.txt. --include-hidden adds .hidden_file.txt. --ignore &quot;*.log&quot; and -e txt each leave out temp.log. --ignore &quot;sub*&quot; leaves out subdirectory/file3.txt">
</picture>
<!-- md-viz:end:options -->

<details>
<summary>Full output of <code>files-to-prompt my_directory</code> as text</summary>

```console
$ files-to-prompt my_directory
my_directory/file1.txt
---
Contents of file1.txt

---
my_directory/file2.txt
---
Contents of file2.txt

---
my_directory/temp.log
---
Contents of temp.log

---
my_directory/subdirectory/file3.txt
---
Contents of file3.txt

---
```

</details>

### Ignore patterns

- Patterns match file names and directory names. An ignored directory takes everything inside it along.
- For several patterns, repeat the option: `--ignore "*.log" --ignore "temp*"`
- With `--ignore-files-only`, directories are kept and only file names are matched:

  ```bash
  files-to-prompt path/to/directory --ignore-files-only --ignore "*dir*"
  ```

- The syntax is [fnmatch](https://docs.python.org/3/library/fnmatch.html): `*`, `?`, `[anychar]`, `[!notchars]`, and `[?]` for special character literals.
- `--ignore-gitignore` turns off the `.gitignore` rules. Hidden files still need `--include-hidden`.

### Line numbers

```console
$ files-to-prompt files_to_prompt/cli.py -n
files_to_prompt/cli.py
---
  1  import os
  2  import sys
  3  from fnmatch import fnmatch
  4
  5  import click
...
```

### Reading from stdin

The tool can also read paths from standard input, for example from another command:

```bash
# Find files modified in the last day
find . -type f -mtime -1 | files-to-prompt
```

`-type f` matters: a directory in the list brings in all of its files.

Filenames that contain spaces need NUL-separated paths and `--null` (or `-0`):

```bash
find . -name "*.txt" -print0 | files-to-prompt --null
```

You can mix paths from the command line and stdin:

```bash
# Include files modified in the last day, and also include README.md
find . -type f -mtime -1 | files-to-prompt README.md
```

### Claude XML Output

Anthropic has provided [specific guidelines](https://docs.anthropic.com/claude/docs/long-context-window-tips) for optimally structuring prompts to take advantage of Claude's extended context window. `--cxml` structures the output in this way:

```console
$ files-to-prompt my_directory/file1.txt my_directory/file2.txt --cxml
<documents>
<document index="1">
<source>my_directory/file1.txt</source>
<document_content>
Contents of file1.txt
</document_content>
</document>
<document index="2">
<source>my_directory/file2.txt</source>
<document_content>
Contents of file2.txt
</document_content>
</document>
</documents>
```

## --markdown fenced code block output

`--markdown` outputs the files as fenced code blocks, which can be useful for pasting into Markdown documents.

- The language tag is guessed from the filename.
- If the code itself contains triple backticks, the wrapper around it uses one additional backtick.

`````console
$ files-to-prompt myfile.py other.js file_with_triple_backticks.md --markdown
myfile.py
```python
def my_function():
    return "Hello, world!"
```
other.js
```javascript
function myFunction() {
    return "Hello, world!";
}
```
file_with_triple_backticks.md
````
This file has its own
```
fenced code blocks
```
Inside it.
````
`````

## Development

To contribute to this tool, first checkout the code. Then create a new virtual environment:

```bash
cd files-to-prompt
python -m venv venv
source venv/bin/activate
```

Now install the dependencies and test dependencies, and run the tests:

```bash
pip install -e '.[test]'
pytest
```

For background on this project see [Building files-to-prompt entirely using Claude 3 Opus](https://simonwillison.net/2024/Apr/8/files-to-prompt/).
