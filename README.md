# pycli-scaffold

Write a short YAML spec and `pycli-scaffold` generates a Python command-line
project: a Typer app with one function per command, a stub handler for each
command you fill in, a skipped test per command, and uv set up to run it.

This README is the reference for the spec format, the scaffolder's CLI, and
the agent skill. The generated project has its own README.

## Requirements

- macOS or Linux (Windows is not supported).
- Python 3.10 or newer.
- [uv](https://docs.astral.sh/uv/) on your `PATH`.

## Installation

### Install the scaffolder

The scaffolder is in a private GitHub repository, so you need access to
`praneeth019-sketch/pycli-scaffold`.

```bash
uv tool install git+https://github.com/praneeth019-sketch/pycli-scaffold
```

Pin a release tag:

```bash
uv tool install git+https://github.com/praneeth019-sketch/pycli-scaffold@<tag>
```

Run it once without installing it:

```bash
uvx --from git+https://github.com/praneeth019-sketch/pycli-scaffold pycli-scaffold spec.yaml
```

Install from a local checkout:

```bash
uv tool install ./pycli-scaffold
```

For a private repository over HTTPS, let git use your GitHub credentials with
`gh auth setup-git`. Over SSH, use `git+ssh://git@github.com/praneeth019-sketch/pycli-scaffold`.

### Install the agent skill

The agent skill guides a coding agent through the scaffolder. It contains no
spec rules; the agent reads them from `pycli-scaffold --readme`, so they
always match the installed version.

```bash
mkdir -p ~/.claude/skills
ln -s <checkout>/skills/scaffold-py-cli ~/.claude/skills/scaffold-py-cli
```

Replace `<checkout>` with the path to your clone of this repository.

## Worked example: filetool

This walks through one complete project, from spec to running command.

### 1. Write the spec

Save this as `spec.yaml`:

<!-- spec-example: valid -->
```yaml
tool:
  name: filetool
  description: A small file utility used by the golden CLI tests.
commands:
  - name: copy
    description: Copy a file from one location to another.
    arguments:
      - name: src
        type: str
        description: Path of the file to copy from.
        required: true
      - name: dst
        type: str
        description: Path of the file to copy to.
        required: true
      - name: retries
        type: int
        description: Number of times to retry the copy on failure.
        required: false
        default: 3
      - name: overwrite
        type: bool
        description: Whether to overwrite the destination when it exists.
  - name: list
    description: List the entries of a directory.
    arguments:
      - name: directory
        type: str
        description: Directory whose entries should be listed.
        required: true
```

### 2. Generate the project

Run the scaffolder in the directory where the project should be created:

```bash
pycli-scaffold spec.yaml
```

```text
Created ./filetool
Next steps:
  cd filetool
  uv sync
  uv run filetool --help
```

Running it again stops, because the folder now exists:

```text
output path './filetool' already exists; nothing written.
```

The exit code is 3. Nothing is changed.

### 3. Look at the generated files

```text
filetool/
├── pyproject.toml        # script entry: filetool = "filetool.cli:app"
├── README.md             # the project's own README
├── src/filetool/
│   ├── __init__.py       # empty
│   ├── __main__.py       # python -m filetool
│   ├── cli.py            # Typer app: one function per command
│   ├── models.py         # one frozen dataclass per command
│   └── handlers.py       # one stub per command: your logic goes here
└── tests/
    └── test_cli.py       # one skipped test per command
```

### 4. Install and run the tests

```bash
cd filetool
uv sync
uv run pytest
```

```text
2 skipped
```

The tests are skipped because the handlers are not written yet. The exit code
is 0.

### 5. Read the help

```bash
uv run filetool --help
```

```text
Usage: filetool [OPTIONS] COMMAND [ARGS]...

  A small file utility used by the golden CLI tests.

Options:
  --help  Show this message and exit.

Commands:
  copy  Copy a file from one location to another.
  list  List the entries of a directory.
```

```bash
uv run filetool copy --help
```

```text
Usage: filetool copy [OPTIONS]

  Copy a file from one location to another.

Options:
  --src <str>      Path of the file to copy from.  [required]
  --dst <str>      Path of the file to copy to.  [required]
  --retries <int>  Number of times to retry the copy on failure.  [default: 3]
  --overwrite      Whether to overwrite the destination when it exists.
  --help           Show this message and exit.
```

Options can be given in any order. A missing required option, a wrong type, or
a bare word where an option belongs makes the tool exit with code 2.

### 6. Run a command before writing its handler

```bash
uv run filetool copy --src a.txt --dst b.txt --retries 5 --overwrite
```

The stub raises `NotImplementedError`, so the tool exits with code 1 and the
traceback ends with:

```text
NotImplementedError
```

### 7. Write the handler

Open `src/filetool/handlers.py`. Each command has one function that receives
one input object with the command's arguments:

```python
def copy(args: CopyInput) -> None:
    raise NotImplementedError
```

`CopyInput` is defined in `src/filetool/models.py`, with one field per argument.
Read each value as an attribute: `args.src`, `args.dst`, `args.retries` and
`args.overwrite`. Options that you did not give use their defaults, and an
optional option with no default is `None`.

Replace the body with your logic, then remove the `@pytest.mark.skip` lines in
`tests/test_cli.py` and add tests for your behavior. The generated tests only
check that `--help` exits 0.

## Spec reference

### Structure

A spec has two top-level keys, `tool` and `commands`. `commands` must contain at
least one command. Each command may have `arguments`; an omitted or empty
`arguments` list means the command takes no options.

Block style and flow style are both accepted. The file is UTF-8; a byte order
mark is allowed.

### Fields

Every field is required unless the table says otherwise. Unknown fields are
errors at every level.

**Tool**

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `name` | string | yes | See [Names](#names) and [Tool-name shadowing](#tool-name-shadowing). |
| `description` | string | yes | May be `""` (an empty string). A key with no value is an error. |

**Command** (one entry of `commands`)

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `name` | string | yes | See [Names](#names). Unique by name and by class name. |
| `description` | string | yes | May be `""` (an empty string). A key with no value is an error. |
| `arguments` | list | no | Omitted means no arguments. A key with no value (null) is an error; use `arguments: []` for none. |

**Argument** (one entry of `arguments`)

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `name` | string | yes | See [Names](#names). Unique within its command. |
| `type` | string | yes | One of `str`, `int`, `float`, `bool`. |
| `description` | string | yes | May be `""` (an empty string). A key with no value is an error. |
| `required` | YAML bool | yes for `str`, `int` and `float`; not allowed for `bool` | `true` or `false`. |
| `default` | scalar | no | Allowed only when `required` is `false`; not allowed for `bool`. |

### Types

<!-- begin:types -->
- `str`: text.
- `int`: a whole number. Write it in decimal, or with a `0o` or `0x` prefix. A leading zero does not make it octal: `017` is 17. At most 4300 decimal digits.
- `float`: a finite number. An integer is accepted for a float argument.
- `bool`: a flag, given on the command line by its name alone.
<!-- end:types -->

### Booleans

A `bool` argument is a flag. It must not have `required` or `default`. It is
always optional, and it is `false` unless the flag is given. The generated CLI
has `--name` only; there is no `--no-name` form.

### Defaults and type matching

A `default` must match its argument's `type`:

- `str` needs a string. Control characters other than tab and newline are not
  allowed.
- `int` needs an integer. A boolean is never accepted.
- `float` needs a number. An integer is converted exactly when its absolute
  value is at most 2^53. `.inf`, `-.inf`, `.nan`, and literals that overflow to
  infinity (such as `1e999`) are errors. Finite values such as `1e300` are
  accepted.

### YAML scalars

Scalars follow the YAML 1.2 core schema, not YAML 1.1:

- `true`, `True`, `TRUE`, `false`, `False`, `FALSE` are booleans.
- `yes`, `no`, `on`, `off` are strings.
- `017` is the integer 17, and `1_000` is a string.
- Quoted scalars are always strings.
- `null`, `Null`, `NULL`, `~`, and a key with no value are null. A null is never a
  valid name, description, type, or default. To give an empty description, write `""`.

### Names

Tool, command and argument names must match:

`^[a-z][a-z0-9]*(_[a-z0-9]+)*$`

Use lowercase letters and digits, with single underscores between parts.

The scaffolder maps each name as follows:

| Spec name | Used for | Generated name |
| --- | --- | --- |
| `my_tool` (tool) | folder and script | `my-tool` |
| `my_tool` (tool) | Python package | `my_tool` |
| `list_files` (command) | CLI command | `list-files` |
| `list_files` (command) | handler function | `list_files` |
| `list_files` (command) | input class | `ListFilesInput` |
| `dry_run` (argument) | option | `--dry-run` |
| `dry_run` (argument) | parameter and field | `dry_run` |

Command names `a_1` and `a1` both map to the class `A1Input`, so one spec
cannot contain both.

### Reserved words

Command, argument and tool names cannot be Python keywords or the identifiers
the generated code uses. Command and argument names also cannot be the type
names. The full list:

<!-- begin:reserved -->
Python keywords (command, argument and tool names): `False`, `None`, `True`, `and`, `as`, `assert`, `async`, `await`, `break`, `class`, `continue`, `def`, `del`, `elif`, `else`, `except`, `finally`, `for`, `from`, `global`, `if`, `import`, `in`, `is`, `lambda`, `nonlocal`, `not`, `or`, `pass`, `raise`, `return`, `try`, `while`, `with`, `yield`.

Identifiers used by the generated code (command, argument and tool names): `app`, `args`, `cli`, `dataclass`, `handlers`, `help`, `main`, `models`, `os`, `self`, `typer`.

Type names (command and argument names only; allowed as tool names): `bool`, `float`, `int`, `str`.
<!-- end:reserved -->

The soft keywords `match`, `case` and `type` are allowed.

### Tool-name shadowing

The tool name becomes the package name, so a tool name that matches a module
the generated project depends on would shadow it. Such names are rejected.

<!-- begin:shadow -->
A tool name is rejected when it equals a Python standard-library module name,
or the name of a module imported by the generated project's dependencies.
Examples: `json` (standard library) and `rich` (dependency) are rejected.
`test` is accepted. The complete lists are not printed here. To check a
name, run the scaffolder on a spec with that name: it reports the conflict and
the module it would shadow.

Command and argument names are not checked against these lists. For example,
`sys` and `pytest` are valid command and argument names.
<!-- end:shadow -->

### Duplicates and collisions

- Two commands with the same name are an error at the later command.
- Two commands whose class names collide (for example `a_1` and `a1`) are an
  error at the later command.
- Two arguments with the same name in one command are an error at the later
  argument.
- A key repeated in one mapping is an error.

### Strict YAML

These are errors. The scaffolder reports each one with a location:

- unknown fields;
- duplicate keys;
- more than one YAML document in a file;
- an empty file (a file with only comments counts as empty);
- anchors and aliases;
- explicit tags such as `!!str` or `!!python/object`;
- invalid UTF-8 and invalid YAML syntax.

If a file has an anchor or an alias, the scaffolder reports only the YAML errors
and does not check the rest of the schema. A tag is reported as a YAML error, and
the schema is still checked.

### Unsupported features

This release does not support: short option flags, choices, path types,
repeatable options, global options, environment-variable fallbacks,
subcommands, positional arguments, types other than `str`, `int`, `float` and
`bool`, regenerating or updating a project, more than one handler file, extra
generated files, a runtime library, Windows, or publishing to PyPI.

## Scaffolder CLI

```bash
pycli-scaffold SPEC_PATH
pycli-scaffold --readme
pycli-scaffold --help
```

- `SPEC_PATH` is the YAML spec to read. The project is created in the current
  directory as `./<tool-name>`.
- `--readme` prints the README of the installed version to standard output and
  exits 0. The agent skill uses it.
- Give exactly one of `SPEC_PATH` and `--readme`. Otherwise the command exits 2.

Errors go to standard error, one per line, as
`<spec path>: <location>: <message>`, followed by a count. For example:

```text
bad.yaml: commands[0].arguments[0].type: must be one of str, int, float, bool (got 'list')
1 error(s); nothing written.
```

If the error applies to the whole file, the location is omitted.

Exit codes:

<!-- begin:exit-codes -->
| Code | Meaning |
| --- | --- |
| 0 | Success. |
| 1 | Spec or spec-file error. Nothing is written. |
| 2 | Usage error, such as no arguments or both `SPEC_PATH` and `--readme`. |
| 3 | The output folder already exists. Nothing is written. |
| 4 | A write failed. Nothing is written, except possibly a leftover `.pycli-scaffold-*` folder, which the error message names. |
| 5 | Internal error, or the README is missing for `--readme`. |
| 129 | Interrupted by SIGHUP. Nothing is written. |
| 130 | Interrupted by SIGINT. Nothing is written. |
| 143 | Interrupted by SIGTERM. Nothing is written. |
<!-- end:exit-codes -->

After the project has been created, an interrupt does not change the exit code.

## The generated project

The scaffolder creates eight files. The walkthrough above shows them as a tree.

- `pyproject.toml` declares the package, the `requires-python` floor
  (3.10), the script entry, and the runtime dependency on Typer. pytest is a
  development dependency.
- `src/<package>/cli.py` is the Typer application. Its functions take the
  command's options and pass them to the handler.
- `src/<package>/models.py` holds one frozen dataclass per command. Your
  handler receives one of these.
- `src/<package>/handlers.py` holds one stub per command. This is where your
  logic goes.
- `tests/test_cli.py` holds one skipped test per command.

The generated project does not import the scaffolder.

## Agent skill

The skill in `skills/scaffold-py-cli/` guides a coding agent through the
scaffolder. It checks that the scaffolder is installed, reads the rules with
`pycli-scaffold --readme`, writes the spec with you, runs the scaffolder, and
handles each exit code. It stops and asks you before it touches an existing
folder. Install it as shown in [Install the agent skill](#install-the-agent-skill).

## Appendix: spec error examples

Each invalid example shows the error the scaffolder reports for that mistake.

A minimal spec with one command and no options:

<!-- spec-example: valid -->
```yaml
tool:
  name: hello
  description: Says hello.
commands:
  - name: say
    description: Print a greeting.
```

An unknown argument type. The error is at the `type` field:

<!-- spec-example: invalid commands[0].arguments[0].type -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: copy
    description: Copy.
    arguments:
      - name: src
        type: list
        description: Source.
        required: true
```

A `required` value that is not a YAML boolean:

<!-- spec-example: invalid commands[0].arguments[0].required -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: copy
    description: Copy.
    arguments:
      - name: src
        type: str
        description: Source.
        required: yes
```

A command name with a hyphen:

<!-- spec-example: invalid commands[0].name -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: dry-run
    description: Dry run.
```

A tool name that shadows a standard-library module:

<!-- spec-example: invalid tool.name -->
```yaml
tool:
  name: json
  description: A tool.
commands:
  - name: run
    description: Run.
```

A duplicate key in one mapping:

<!-- spec-example: invalid tool.name -->
```yaml
tool:
  name: filetool
  name: other
  description: A tool.
commands:
  - name: run
    description: Run.
```

An anchor, reported with its line number:

<!-- spec-example: invalid line:1 -->
```yaml
tool: &info
  name: filetool
  description: A tool.
commands:
  - name: run
    description: Run.
```

A default on a required argument:

<!-- spec-example: invalid commands[0].arguments[0].default -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: copy
    description: Copy.
    arguments:
      - name: src
        type: str
        description: Source.
        required: true
        default: a
```

A float default that overflows to infinity:

<!-- spec-example: invalid commands[0].arguments[0].default -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: run
    description: Run.
    arguments:
      - name: scale
        type: float
        description: Scale.
        required: false
        default: 1e999
```

Two arguments with the same name in one command:

<!-- spec-example: invalid commands[0].arguments[1] -->
```yaml
tool:
  name: filetool
  description: A tool.
commands:
  - name: run
    description: Run.
    arguments:
      - name: src
        type: str
        description: Source.
        required: true
      - name: src
        type: str
        description: Source again.
        required: true
```

A spec with no commands:

<!-- spec-example: invalid commands -->
```yaml
tool:
  name: filetool
  description: A tool.
commands: []
```
