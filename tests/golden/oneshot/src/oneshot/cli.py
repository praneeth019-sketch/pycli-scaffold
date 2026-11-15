import typer

from oneshot import handlers, models

app = typer.Typer(help="A one-command tool used to test specs without arguments.", rich_markup_mode=None, add_completion=False)


@app.callback()
def main() -> None:
    pass


@app.command(name="run-once", help="Run the single operation and exit.")
def run_once() -> None:
    handlers.run_once(models.RunOnceInput())
