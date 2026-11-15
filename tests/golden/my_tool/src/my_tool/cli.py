import typer

from my_tool import handlers, models

app = typer.Typer(help="A tool that exercises every argument shape in one spec.", rich_markup_mode=None, add_completion=False)


@app.callback()
def main() -> None:
    pass


@app.command(name="list-files", help="List files under a directory subject to filters.")
def list_files(
    limit: int = typer.Option(10, "--limit", help="Maximum number of entries to return."),
    directory: str = typer.Option(..., "--directory", help="Directory to search for files."),
    threshold: float = typer.Option(0.5, "--threshold", help="Minimum score a file must reach to be listed."),
    scale: float = typer.Option(2.0, "--scale", help="Multiplier applied to each reported score."),
    recursive: bool = typer.Option(False, "--recursive", help="Whether to descend into subdirectories."),
    label: str | None = typer.Option(None, "--label", help="Optional label attached to each listed file."),
) -> None:
    handlers.list_files(models.ListFilesInput(limit=limit, directory=directory, threshold=threshold, scale=scale, recursive=recursive, label=label))


@app.command(name="copy-all", help="Copy every matched file into the destination directory.")
def copy_all() -> None:
    handlers.copy_all(models.CopyAllInput())
