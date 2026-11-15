# oneshot

A one\-command tool used to test specs without arguments\.

## Setup

```bash
uv sync
```

## Usage

Show the help for all commands:

```bash
uv run oneshot --help
```

### run-once

Run the single operation and exit\.

```text
oneshot run-once
```

This command has no options.

## Development

Implement each command in `src/oneshot/handlers.py`, then run:

```bash
uv run pytest
```
