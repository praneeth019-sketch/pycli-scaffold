# filetool

A small file utility used by the golden CLI tests\.

## Setup

```bash
uv sync
```

## Usage

Show the help for all commands:

```bash
uv run filetool --help
```

### copy

Copy a file from one location to another\.

```text
filetool copy --src <str> --dst <str> [--retries <int>] [--overwrite]
```

| Option | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| \-\-src | str | yes |  | Path of the file to copy from\. |
| \-\-dst | str | yes |  | Path of the file to copy to\. |
| \-\-retries | int | no | 3 | Number of times to retry the copy on failure\. |
| \-\-overwrite | flag | no | false | Whether to overwrite the destination when it exists\. |

### list

List the entries of a directory\.

```text
filetool list --directory <str>
```

| Option | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| \-\-directory | str | yes |  | Directory whose entries should be listed\. |

## Development

Implement each command in `src/filetool/handlers.py`, then run:

```bash
uv run pytest
```
