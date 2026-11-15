---
name: scaffold-py-cli
description: Create a new Python command-line tool project (uv + Typer) from a YAML spec with pycli-scaffold. Use when the user wants to scaffold, start or generate a new Python CLI.
---

# Scaffold a Python CLI with pycli-scaffold

Use this skill to create a new Python command-line project from a YAML spec.
The spec rules are not in this file. They come from the scaffolder's README,
which the installed scaffolder prints.

## Workflow

1. Check the scaffolder. Run `pycli-scaffold --readme`. If the command is not
   found, tell the user to install it with
   `uv tool install git+https://github.com/praneeth019-sketch/pycli-scaffold`, and stop. Do not
   install it yourself. If `--readme` exits 5, the installed README is missing:
   report a scaffolder bug, and stop.
2. Read the rules only from that output, which is the scaffolder's README for
   the installed version. Never use memory for spec rules.
3. Agree the CLI with the user: tool name, commands, arguments, types,
   required flags and defaults. Write `spec.yaml` following the rules in step 2.
   Before writing, check whether `spec.yaml` already exists; if it does, ask the
   user before overwriting it.
4. Confirm the directory with the user, then run `pycli-scaffold spec.yaml`
   in that directory. Before running, check whether the project folder already
   exists there.
5. Act on the exit code:
   - `0`: the project was created. Give the user the next steps: `cd <folder>`,
     `uv sync`, `uv run pytest`, and `uv run <script> --help`. The folder and script
     names are the tool name with underscores replaced by dashes.
   - `1`: read every error line, fix `spec.yaml` as the README describes, and run again.
   - `2`: fix the invocation, then run again.
   - `3`: the output path already exists (a folder, file or symlink). Stop and ask the user whether to choose another tool name or directory. Never delete, move, rename or write into the existing path.
   - `4`: report the operating system error to the user. Do not retry blindly.
     If the error names a leftover `.pycli-scaffold-*` folder, tell the user and do
     not delete it without asking.
   - `5`: report it as a scaffolder bug, and include the traceback.
   - `130`, `143` and `129`: the run was interrupted by SIGINT, SIGTERM or
     SIGHUP. Ask the user before running again.
6. Implement handler bodies in `handlers.py` only when the user asks.

## Don'ts

- Don't delete or overwrite an existing folder.
- Don't write the project by hand, or with `uv init`, instead of running the scaffolder.
- Don't run the scaffolder again to update a project. It is one-shot.
- Don't use any spec feature the README does not document.
- Don't copy spec rules into this skill or into other files.
