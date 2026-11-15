import typer

from filetool import handlers, models

app = typer.Typer(help="A small file utility used by the golden CLI tests.", rich_markup_mode=None, add_completion=False)


@app.callback()
def main() -> None:
    pass


@app.command(name="copy", help="Copy a file from one location to another.")
def copy(
    src: str = typer.Option(..., "--src", help="Path of the file to copy from."),
    dst: str = typer.Option(..., "--dst", help="Path of the file to copy to."),
    retries: int = typer.Option(3, "--retries", help="Number of times to retry the copy on failure."),
    overwrite: bool = typer.Option(False, "--overwrite", help="Whether to overwrite the destination when it exists."),
) -> None:
    handlers.copy(models.CopyInput(src=src, dst=dst, retries=retries, overwrite=overwrite))


@app.command(name="list", help="List the entries of a directory.")
def list(
    directory: str = typer.Option(..., "--directory", help="Directory whose entries should be listed."),
) -> None:
    handlers.list(models.ListInput(directory=directory))
