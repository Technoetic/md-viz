# files-to-prompt

[![PyPI](https://img.shields.io/pypi/v/files-to-prompt.svg)](https://pypi.org/project/files-to-prompt/)
[![Changelog](https://img.shields.io/github/v/release/simonw/files-to-prompt?include_prereleases&label=changelog)](https://github.com/simonw/files-to-prompt/releases)
[![Tests](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml/badge.svg)](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/simonw/files-to-prompt/blob/master/LICENSE)

Concatenate a directory full of files into a single prompt for use with LLMs. Each file comes out with its path above it:

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="files-to-prompt my_directory joins the files of a folder into one text. Four files of my_directory come out one after the other, each as its path, a line with ---, and its contents. The hidden file .hidden_file.txt is left out">
</picture>
<!-- md-viz:end:idea -->

## Installation

1. Install the tool with `pip`:

   ```bash
   pip install files-to-prompt
   ```

2. Run it on a directory and write the prompt to a file:

   ```bash
   files-to-prompt my_directory -o output.txt
   ```

3. Paste `output.txt` into your LLM. Without `-o`, the prompt is printed to the console.

## Usage

Give the tool one or more files or directories:

```bash
files-to-prompt path/to/file_or_directory [path/to/another/file_or_directory ...]
```

In a directory, three kinds of files are left out: hidden ones, those that a `.gitignore` file excludes, and those that are not text (with a warning).

### Options

| You want | You use |
|---|---|
| [Only files with this extension](#example) | `-e`, `--extension <extension>` |
| [No files or directories that match a pattern](#ignore-patterns) | `--ignore <pattern>` |
| [Apply `--ignore` to files, not to directories](#ignore-patterns) | `--ignore-files-only` |
| [Hidden files and directories too](#example) | `--include-hidden` |
| [Files that `.gitignore` excludes too](#ignore-patterns) | `--ignore-gitignore` |
| [XML for Claude](#claude-xml-output) | `-c`, `--cxml` |
| [Markdown code blocks](#--markdown-fenced-code-block-output) | `-m`, `--markdown` |
| [Line numbers](#line-numbers) | `-n`, `--line-numbers` |
| [A file instead of console output](#installation) | `-o`, `--output <file>` |
| [Paths from another command](#reading-from-stdin) | a pipe; `-0`, `--null` for names with spaces |

`-e` and `--ignore` can be used multiple times.

### Example

These options choose the files. A colored square means that the file is in the output of `files-to-prompt my_directory` with that option:

<!-- md-viz:start:options -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/options-dark.svg">
  <img src="docs/options.svg" width="640" alt="Which files of my_directory each option lets through. Without an option all files except the hidden one. With --include-hidden all five. With --ignore *.log not temp.log. With --ignore sub* not subdirectory/file3.txt. With -e txt only file1.txt, file2.txt and subdirectory/file3.txt">
</picture>
<!-- md-viz:end:options -->

```bash
files-to-prompt my_directory --include-hidden
files-to-prompt my_directory --ignore "*.log" --ignore "temp*"
files-to-prompt my_directory -e txt -e md
```

<details>
<summary>The complete output of <code>files-to-prompt my_directory</code></summary>

```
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

`--ignore` patterns match file names and directory names. An ignored directory is left out with everything in it. To apply the patterns to file names only, add `--ignore-files-only`:

```bash
files-to-prompt path/to/directory --ignore-files-only --ignore "*dir*"
```

Pattern syntax uses [fnmatch](https://docs.python.org/3/library/fnmatch.html), which supports `*`, `?`, `[anychar]`, `[!notchars]` and `[?]` for special character literals.

To ignore the `.gitignore` files and include what they exclude:

```bash
files-to-prompt path/to/directory --ignore-gitignore
```

### Reading from stdin

The tool also reads paths from standard input, so you can pipe in the output of another command and add paths as arguments:

```bash
# Files modified in the last day
find . -type f -mtime -1 | files-to-prompt

# The same, and also README.md
find . -type f -mtime -1 | files-to-prompt README.md

# File names that contain spaces: separate the paths with NUL
find . -name "*.txt" -print0 | files-to-prompt --null
```

Keep `-type f`: without it `find` also prints directories, the tool reads all files in them, and files come out more than once.

### Line numbers

```bash
files-to-prompt path/to/directory -n
```

```
files_to_prompt/cli.py
---
  1  import os
  2  import sys
  3  from fnmatch import fnmatch
  4
  5  import click
...
```

### Claude XML Output

Anthropic has provided [specific guidelines](https://docs.anthropic.com/claude/docs/long-context-window-tips) for optimally structuring prompts to take advantage of Claude's extended context window. `--cxml` structures the output in this way:

```bash
files-to-prompt my_directory/file1.txt my_directory/file2.txt --cxml
```

```xml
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

```bash
files-to-prompt path/to/directory --markdown
```

- The language tag is guessed based on the filename.
- If the code itself contains triple backticks, the wrapper around it uses one additional backtick.

<details>
<summary>Example output with Python, JavaScript and a file that has its own code block</summary>

`````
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

</details>

## Background

[Building files-to-prompt entirely using Claude 3 Opus](https://simonwillison.net/2024/Apr/8/files-to-prompt/) tells how this project was made.

## Development

To contribute to this tool, first checkout the code. Then create a virtual environment, install the dependencies and run the tests:

```bash
cd files-to-prompt
python -m venv venv
source venv/bin/activate
pip install -e '.[test]'
pytest
```
