# files-to-prompt

[![PyPI](https://img.shields.io/pypi/v/files-to-prompt.svg)](https://pypi.org/project/files-to-prompt/)
[![Changelog](https://img.shields.io/github/v/release/simonw/files-to-prompt?include_prereleases&label=changelog)](https://github.com/simonw/files-to-prompt/releases)
[![Tests](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml/badge.svg)](https://github.com/simonw/files-to-prompt/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/simonw/files-to-prompt/blob/master/LICENSE)

Concatenate a directory full of files into a single prompt for use with LLMs

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="files-to-prompt my_directory prints every file of the folder one after the other, each below its path. file1.txt, file2.txt, temp.log and subdirectory/file3.txt become one text. The hidden file .hidden_file.txt is left out">
</picture>
<!-- md-viz:end:idea -->

[Installation](#installation) · [Usage](#usage) · [Options](#options) · [Example](#example) · [Reading from stdin](#reading-from-stdin) · [Claude XML Output](#claude-xml-output) · [Markdown output](#--markdown-fenced-code-block-output) · [Development](#development)

## Installation

Install this tool using `pip`:

```bash
pip install files-to-prompt
```

## Usage

To use `files-to-prompt`, provide the path to one or more files or directories you want to process:

```bash
files-to-prompt path/to/file_or_directory [path/to/another/file_or_directory ...]
```

This will output the contents of every file, with each file preceded by its relative path and separated by `---`. The picture above shows this command:

```bash
files-to-prompt my_directory
```

### Options

Four runs on the directory from the picture above. A filled bar means that the file is in the output, a dashed one that it is left out:

<!-- md-viz:start:options -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/options-dark.svg">
  <img src="docs/options.svg" width="640" alt="Options choose which files of my_directory go into the prompt. Without an option all files but .hidden_file.txt. With --include-hidden all five. With --ignore &quot;sub*&quot; the folder subdirectory/ is left out too. With -e txt temp.log is left out too">
</picture>
<!-- md-viz:end:options -->

| Option | What it does |
|---|---|
| `-e/--extension <extension>` | Only include files with the specified extension. Can be used multiple times. |
| `--include-hidden` | Include files and folders starting with `.` (hidden files and directories). |
| `--ignore <pattern>` | Specify one or more patterns to ignore. Can be used multiple times. Patterns may match file names and directory names, unless you also specify `--ignore-files-only`. Pattern syntax uses [fnmatch](https://docs.python.org/3/library/fnmatch.html), which supports `*`, `?`, `[anychar]`, `[!notchars]` and `[?]` for special character literals. |
| `--ignore-files-only` | Include directory paths which would otherwise be ignored by an `--ignore` pattern. |
| `--ignore-gitignore` | Ignore `.gitignore` files and include all files. |
| [`-c/--cxml`](#claude-xml-output) | Output in Claude XML format. |
| [`-m/--markdown`](#--markdown-fenced-code-block-output) | Output as Markdown with fenced code blocks. |
| `-o/--output <file>` | Write the output to a file instead of printing it to the console. |
| `-n/--line-numbers` | Include line numbers in the output. |
| [`-0/--null`](#reading-from-stdin) | Use NUL character as separator when reading paths from stdin. Useful when filenames may contain spaces. |

<details>
<summary>One example command for each of the 10 options</summary>

`-e/--extension <extension>`

```bash
files-to-prompt path/to/directory -e txt -e md
```

`--include-hidden`

```bash
files-to-prompt path/to/directory --include-hidden
```

`--ignore <pattern>`

```bash
files-to-prompt path/to/directory --ignore "*.log" --ignore "temp*"
```

`--ignore-files-only`

```bash
files-to-prompt path/to/directory --ignore-files-only --ignore "*dir*"
```

`--ignore-gitignore`

```bash
files-to-prompt path/to/directory --ignore-gitignore
```

`-c/--cxml`

```bash
files-to-prompt path/to/directory --cxml
```

`-m/--markdown`

```bash
files-to-prompt path/to/directory --markdown
```

`-o/--output <file>`

```bash
files-to-prompt path/to/directory -o output.txt
```

`-n/--line-numbers`

```bash
files-to-prompt path/to/directory -n
```

Example output:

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

`-0/--null`

```bash
find . -name "*.py" -print0 | files-to-prompt --null
```

</details>

### Example

Suppose you have a directory structure like this:

```
my_directory/
├── file1.txt
├── file2.txt
├── .hidden_file.txt
├── temp.log
└── subdirectory/
    └── file3.txt
```

Running `files-to-prompt my_directory` will output:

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

<details>
<summary><code>--include-hidden</code> adds <code>.hidden_file.txt</code></summary>

If you run `files-to-prompt my_directory --include-hidden`, the output will also include `.hidden_file.txt`:

```
my_directory/.hidden_file.txt
---
Contents of .hidden_file.txt

---
...
```

</details>

<details>
<summary><code>--ignore "*.log"</code> leaves out <code>temp.log</code></summary>

If you run `files-to-prompt my_directory --ignore "*.log"`, the output will exclude `temp.log`:

```
my_directory/file1.txt
---
Contents of file1.txt

---
my_directory/file2.txt
---
Contents of file2.txt

---
my_directory/subdirectory/file3.txt
---
Contents of file3.txt

---
```

</details>

<details>
<summary><code>--ignore "sub*"</code> leaves out <code>subdirectory/</code></summary>

If you run `files-to-prompt my_directory --ignore "sub*"`, the output will exclude all files in `subdirectory/` (unless you also specify `--ignore-files-only`):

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
```

</details>

### Reading from stdin

The tool can also read paths from standard input. This can be used to pipe in the output of another command:

```bash
# Find files modified in the last day
find . -mtime -1 | files-to-prompt
```

When using the `--null` (or `-0`) option, paths are expected to be NUL-separated (useful when dealing with filenames containing spaces):

```bash
find . -name "*.txt" -print0 | files-to-prompt --null
```

You can mix and match paths from command line arguments and stdin:

```bash
# Include files modified in the last day, and also include README.md
find . -mtime -1 | files-to-prompt README.md
```

### Claude XML Output

Anthropic has provided [specific guidelines](https://docs.anthropic.com/claude/docs/long-context-window-tips) for optimally structuring prompts to take advantage of Claude's extended context window.

To structure the output in this way, use the optional `--cxml` flag, which will produce output like this:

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

The `--markdown` option will output the files as fenced code blocks, which can be useful for pasting into Markdown documents.

```bash
files-to-prompt path/to/directory --markdown
```
The language tag will be guessed based on the filename.

If the code itself contains triple backticks the wrapper around it will use one additional backtick.

Example output:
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

## Development

For background on this project see [Building files-to-prompt entirely using Claude 3 Opus](https://simonwillison.net/2024/Apr/8/files-to-prompt/).

To contribute to this tool, first checkout the code. Then create a new virtual environment:

```bash
cd files-to-prompt
python -m venv venv
source venv/bin/activate
```

Now install the dependencies and test dependencies:

```bash
pip install -e '.[test]'
```

To run the tests:

```bash
pytest
```
