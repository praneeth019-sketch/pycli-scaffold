# my-tool

A tool that exercises every argument shape in one spec\.

## Setup

```bash
uv sync
```

## Usage

Show the help for all commands:

```bash
uv run my-tool --help
```

### list-files

List files under a directory subject to filters\.

```text
my-tool list-files [--limit <int>] --directory <str> [--threshold <float>] [--scale <float>] [--recursive] [--label <str>]
```

| Option | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| \-\-limit | int | no | 10 | Maximum number of entries to return\. |
| \-\-directory | str | yes |  | Directory to search for files\. |
| \-\-threshold | float | no | 0\.5 | Minimum score a file must reach to be listed\. |
| \-\-scale | float | no | 2\.0 | Multiplier applied to each reported score\. |
| \-\-recursive | flag | no | false | Whether to descend into subdirectories\. |
| \-\-label | str | no |  | Optional label attached to each listed file\. |

### copy-all

Copy every matched file into the destination directory\.

```text
my-tool copy-all
```

This command has no options.

## Development

Implement each command in `src/my_tool/handlers.py`, then run:

```bash
uv run pytest
```
