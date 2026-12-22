# Reflex

Reflex is a small tool to watch a directory and rerun a command when certain
files change. It's great for automatically running compile/lint/test tasks and
for reloading your application when the code changes. It is only tested on Linux
and macOS.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="Two .c files are saved together: make runs once, gcc -c {} runs once for each file, and with -s the running command is restarted. Three reflex commands on one time line, all with the pattern \.c$. Saving notes.txt starts nothing, because it does not match">
</picture>
<!-- md-viz:end:idea -->

[Installation](#installation) · [Usage](#usage) · [Configuration file](#configuration-file) · [Notes and Tips](#notes-and-tips) · [The competition](#the-competition)

## A simple example

1. Install reflex: download a binary from the
   [Releases page](https://github.com/cespare/reflex/releases), or
   [use Go](#installation).
2. Go to the directory that you want to watch.
3. Rerun `make` whenever a `.c` file changes:

   ```sh
   reflex -r '\.c$' make
   ```

4. Save a `.c` file. The output of `make` appears with `[00]` in front of each
   line. <kbd>Ctrl</kbd>+<kbd>C</kbd> stops reflex.

| You want to | You use |
|---|---|
| [choose the files](#patterns) by regular expression or shell glob | `-r '\.c$'` or `-g '*.c'` |
| [leave files out](#patterns) | `-R '^dir/'` or `-G '*.o'` |
| [restart a server](#--start-service) when the code changes | `-s` |
| [pass the name of the changed file](#substitution) to the command | `{}` |
| [use pipes, `&&` or several commands](#notes-and-tips) | `-- sh -c '...'` |
| [run many watches at once](#configuration-file) | `-c reflex.conf` |
| [never run two commands at the same time](#--sequential) | `-e` with `-c` |
| [change or remove the `[00]`](#decoration) | `-d fancy` or `-d none` |
| [see what reflex is doing](#argument-list-splitting) | `-v` |

## Installation

| You have | Do this |
|---|---|
| Linux or macOS, amd64 or arm64 | Download a binary from the [Releases page](https://github.com/cespare/reflex/releases) |
| Go 1.24 or later | `go install github.com/cespare/reflex@latest` |

## Usage

```
reflex [OPTIONS] [COMMAND]
```

<details>
<summary>All 14 options, as printed by <code>reflex -h</code></summary>

```
Usage: reflex [OPTIONS] [COMMAND]

COMMAND is any command you'd like to run. Any instance of {} will be replaced
with the filename of the changed file. (The symbol may be changed with the
--substitute flag.)

OPTIONS are given below:
      --all=false:
            Include normally ignored files (VCS and editor special files).
  -c, --config="":
            A configuration file that describes how to run reflex
            (or '-' to read the configuration from stdin).
  -d, --decoration="plain":
            How to decorate command output. Choices: none, plain, fancy.
  -g, --glob=[]:
            A shell glob expression to match filenames. (May be repeated.)
  -G, --inverse-glob=[]:
            A shell glob expression to exclude matching filenames.
            (May be repeated.)
  -R, --inverse-regex=[]:
            A regular expression to exclude matching filenames.
            (May be repeated.)
      --only-dirs=false:
            Only match directories (not files).
      --only-files=false:
            Only match files (not directories).
  -r, --regex=[]:
            A regular expression to match filenames. (May be repeated.)
  -e, --sequential=false:
            Don't run multiple commands at the same time.
  -t, --shutdown-timeout=500ms:
            Allow services this long to shut down.
  -s, --start-service=false:
            Indicates that the command is a long-running process to be
            restarted on matching changes.
      --substitute="{}":
            The substitution symbol that is replaced with the filename
            in a command.
  -v, --verbose=false:
            Verbose mode: print out more information about what reflex is doing.

Examples:

    # Print each .txt file if it changes
    $ reflex -r '\.txt$' echo {}

    # Run 'make' if any of the .c files in this directory change:
    $ reflex -g '*.c' make

    # Build and run a server; rebuild and restart when .java files change:
    $ reflex -r '\.java$' -s -- sh -c 'make && java bin/Server'
```

</details>

### Overview

Reflex watches file changes in the current working directory and re-runs the
command that you specify. The flags change what changes cause the command to be
rerun and other behavior.

Reflex only considers file creation and modification changes. It does not report
attribute changes nor deletions.

### Patterns

| Flag | Selects |
|---|---|
| none | every file, except the [ignored files](#ignored-files) |
| `-r`, `--regex` | paths that match a [regular expression](https://code.google.com/p/re2/wiki/Syntax) |
| `-g`, `--glob` | paths that match a [shell glob](http://golang.org/pkg/path/filepath/#Match) |
| `-R`, `--inverse-regex` | paths that do not match the regular expression |
| `-G`, `--inverse-glob` | paths that do not match the glob |

If you specify multiple globs/regexes, only files that match **all** patterns
and none of the inverse patterns are selected. For example, with
`-r '^src/' -r '\.c$' -R 'test'`:

| Changed file | Command runs? |
|---|---|
| `src/main.c` | yes |
| `src/notes.txt` | no, `\.c$` does not match |
| `main.c` | no, `^src/` does not match |
| `src/test_main.c` | no, `-R 'test'` excludes it |

The path that is matched is relative to the current directory:

- It has no leading `./`. A change of `./foobar.txt` is matched by `^foobar`.
- A directory has a trailing `/`. For ignoring directories, it's easiest to use
  a regular expression: `-R '^dir/'`.
- In a glob, `*` does not match `/`. So `-g '*.c'` selects `main.c` but not
  `src/main.c`; `-r '\.c$'` selects both.

### --start-service

The `--start-service` flag (short version: `-s`) is for a command that keeps
running, such as a server. Reflex runs the command when it starts and
kills/restarts it each time files change:

```sh
# Build and run a server; rebuild and restart when .java files change
reflex -r '\.java$' -s -- sh -c 'make && java bin/Server'
```

The new process won't be started up until the old process is dead. To stop it,
reflex takes up to three steps:

1. It sends <kbd>Ctrl</kbd>+<kbd>C</kbd> to the terminal of the process.
2. If the process is still alive after 500 ms, it gets SIGINT.
3. After another 500 ms (1 second in all), it gets SIGKILL.

`--shutdown-timeout` (`-t`) changes the 500 ms.

`-s` does not work with a command that contains `{}`.

### Substitution

Every instance of the substitution symbol `{}` inside your command is replaced
by the name of the file that changed. This compiles each Coffeescript file to
Javascript when it changes:

```sh
reflex -r '\.coffee$' -- coffee -c {}
```

In case you need to use `{}` for something else in your command, you can change
the substitution symbol with the `--substitute` flag.

> [!WARNING]
> Don't let the command write files that match its own pattern.
> `reflex -r '\.txt' cp {} {}.bak` turns `foo.txt` into `foo.txt.bak`,
> `foo.txt.bak.bak`, and so forth, because `\.txt` matches each of them. Reflex
> doesn't have any kind of infinite loop detection.

### Configuration file

What if you want to run many watches at once? For example, when writing web
applications I often want to rebuild/rerun the server when my code changes, but
also build SCSS and Coffeescript when those change as well. Instead of running
multiple reflex instances, which is cumbersome (and inefficient), you can give
reflex a configuration file. Write this into `reflex.conf`:

```sh
# Rebuild SCSS when it changes
-r '\.scss$' -- \
   sh -c 'sass {} `basename {} .scss`.css'

# Restart server when ruby code changes
-sr '\.rb$' -- \
    ./bin/run_server.sh
```

and start it with `reflex -c reflex.conf`.

- Each line is a command: flags and arguments, just like calling reflex but
  without the initial `reflex`.
- Lines that start with `#` are ignored.
- Commands can span multiple lines if they're `\`-continued, or include
  multi-line strings.
- Next to `-c`, only `--sequential`, `--verbose` and `--decoration` are allowed.
  All other flags belong into the file.

If you want to change the configuration file and have reflex reload it on the
fly, you can run reflex inside reflex. The outer one restarts the inner one
whenever `reflex.conf` changes:

```sh
reflex -s -g reflex.conf -- reflex -c reflex.conf
```

### --sequential

With a config file, two different commands may run at the same time. This is
usually what you want (for speed). A particular command only runs again once its
previous run has finished. If you need to ensure that your commands don't run at
the same time, use the `--sequential` (`-e`) flag.

<details>
<summary>Example: the output of two commands is mixed without <code>-e</code> and in blocks with it</summary>

The config file:

```sh
-- sh -c 'for i in `seq 1 5`; do sleep 0.1; echo first; done'
-- sh -c 'for i in `seq 1 5`; do sleep 0.1; echo second; done'
```

Without `--sequential`, you'll see something like this. Reflex does ensure that
each line of output is not interleaved with a different line.

```
[01] second
[00] first
[01] second
[00] first
[00] first
[01] second
[01] second
[00] first
[01] second
[00] first
```

With `--sequential`, for example:

```
[01] second
[01] second
[01] second
[01] second
[01] second
[00] first
[00] first
[00] first
[00] first
[00] first
```

</details>

### Decoration

The `[00]` in front of each line of output is an id that reflex assigns to each
command. `--decoration` (`-d`) changes it:

| Value | Output |
|---|---|
| `plain` | with the id (default) |
| `fancy` | with the id, and each command in its own color |
| `none` | as the command printed it |

### Ignored files

By default, reflex ignores the files of Git, Mercurial and Jujutsu, temporary
files of Vim and Emacs, and `.DS_Store`
([all patterns](https://github.com/cespare/reflex/blob/master/defaultexclude.go#L5)).
The `--all` flag includes them.

## Notes and Tips

| Your command | What to do |
|---|---|
| has a pattern with characters like `*`, `$` or `\` | Put the pattern in single quotes, so that the shell leaves it alone |
| has options of its own | Put `--` before it: `reflex -r '.*\.txt' -- ls -l` |
| needs shell things such as `&&` | Invoke a shell: `reflex -- sh -c 'sleep 1 && echo {}'` |
| runs with sudo | Set up a passwordless sudo, because you cannot enter your password through reflex |

### Batching

Changes on disk frequently come in large bursts. For instance, when you save a
file in your editor, it probably makes a tempfile and then copies it over the
target. Reflex hides this from you by batching some changes together: it waits
until no matching file has changed for 300 ms.

- Without `{}` in your command, changes of different files in one batch cause
  your command to be run once.
- With `{}`, it runs once for each file in the batch.

### Argument list splitting

A command from the command line is split into pieces by your shell. A command
from a config file is split by reflex itself, with
[this library](https://github.com/kballard/go-shellquote), which attempts to
match `sh`'s argument splitting rules. This can lead to slightly different
behavior. If you're confused, `--verbose` (`-v`) prints out each command as
interpreted by reflex.

### Open file limits

Reflex currently must hold an open file descriptor for every directory it's
watching, recursively. At the top of a big directory tree you might see an error
like this:

    open some/path: too many open files

1. Run reflex in the most specific directory possible. Don't run
   `reflex -g path/to/project/*.c ...` from `$HOME`; instead run reflex in
   `path/to/project`.
2. Ignore large subdirectories. Reflex already ignores, for instance, `.git/`.
   `reflex -R '^third_party/' ...` ignores everything under `third_party/` in
   your project directory.
3. Raise the fd limit using `ulimit` or some other tool. On some systems, this
   might default to a restrictively small value like 256.

See [issue #6](https://github.com/cespare/reflex/issues/6) for some more
background on this issue.

## The competition

* https://github.com/guard/guard
* https://github.com/alexch/rerun
* https://github.com/mynyml/watchr
* https://github.com/eaburns/Watch
* https://github.com/alloy/kicker
* https://github.com/eradman/entr

### Why you should use reflex instead

* Reflex has no dependencies. No need to install Ruby or anything like that.
* Reflex uses an appropriate file watching mechanism to watch for changes
  efficiently on your platform.
* Reflex gives your command the name of the file that changed.
* No DSL to learn -- just give it a shell command.
* No plugins.
* Not tied to any language, framework, workflow, or editor.

## Authors

* Benedikt Böhm ([hollow](https://github.com/hollow))
* Caleb Spare ([cespare](https://github.com/cespare))
* Jim Kalafut ([kalafut](https://github.com/kalafut))
* PJ Eby ([pjeby](https://github.com/pjeby))
* Rich Liebling ([rliebling](https://github.com/rliebling))
* Seth W. Klein ([sethwklein](https://github.com/sethwklein))
* Vincent Vanackere ([vanackere](https://github.com/vanackere))
