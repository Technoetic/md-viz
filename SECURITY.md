# Security

## Report a problem

Use the button **Report a vulnerability** on the [Security page](https://github.com/Technoetic/md-viz/security) of this repository, or [open the form directly](https://github.com/Technoetic/md-viz/security/advisories/new). The report is private. Please do not open a public issue for it.

Helpful: the version, the smallest input or repository that shows the problem, and what an attacker gains.

There is no guaranteed time for an answer. When the problem is confirmed, the fix comes as a new version with a test, and the release notes mention you if you like.

## Supported versions

| Version | Security fixes |
|---|---|
| 0.7.x | yes |
| older | no, please update |

## What you install

- **Claude Code and Codex** install what is on the branch `main` of this repository. A commit gets there only after the tests on Linux and Windows have passed. The tests on macOS run as well, but they are not required, because GitHub sometimes has no computer for them. With `Technoetic/md-viz@v0.7.0` in the first command they take this release and keep it.
- **Antigravity** installs the version in the address.
- The files and the tag of a published release cannot be changed. GitHub calls that an immutable release.

### Check a release

The ZIP of a release has two signatures. With the command line tool of GitHub:

```sh
gh release verify-asset v0.7.0 md-viz-plugin-0.7.0.zip --repo Technoetic/md-viz    # this is the published file
gh attestation verify md-viz-plugin-0.7.0.zip --repo Technoetic/md-viz             # CI built it from this repository
```

## What the scripts can do

The plugin holds instructions for a coding agent and Python scripts in `plugins/md-viz/skills/md-viz/scripts/`. The scripts

- read the files that you name, and the files that the checked README links to in the same repository. `readme_check.py` also reads `pyproject.toml`, `setup.cfg` and `setup.py` next to the README, to find out whether PyPI shows it;
- list the names of files and folders in the repository. To find out whether a name has the right upper and lower case, they also look at the names in the folders above it. Nothing of that is printed or written. Without git, `readme_check.py` asks whether a file above the folder of the README exists when the README links to it. It does not read that file;
- write the output and the README that you name. `svg_chart.py` also writes `NAME-dark.svg`, and `gif_anim.py` also writes the still PNG and the dark versions next to it. In the README they change only the text between the md-viz markers, or add a section at the end;
- run one other program, `git`, with four commands that only read: `git ls-files`, `git check-ignore`, `git rev-parse` and, for `readme_check.py --since`, `git cat-file`;
- open no network connection, install nothing and need no password or key.

`check_env.py` looks for optional programs on the computer but does not start them.

What the agent does beyond the scripts depends on the agent and on the permissions that you give it. Look at the diff before you commit. A list of files can show names that you do not want to publish.

The folders `tools/`, `tests/` and `examples/` are for maintainers and are not part of the plugin. `tools/verify_hosts.py` starts the installed agent programs in temporary profiles.

CodeQL looks for security problems in every pull request, in the Python code and in the workflows.

## What counts as a vulnerability

- A script writes, replaces or deletes a file that you did not name, or text outside the markers.
- Content of a README, a JSON file, a drawing or a repository makes a script run a program or open a connection.
- An SVG passes the check of md-viz although it holds a script or loads something from elsewhere.
- The published ZIP holds something that is not in the tag.

A wrong or ugly picture, a missing warning or an error message is a normal [issue](https://github.com/Technoetic/md-viz/issues/new/choose).
