import click
from .commands.add import add_command
from .commands.delete import delete_command
from .commands.list_urls import list_urls

@click.group()
def app():
    """Collaborative HTTP/URL information sharing tool."""
    pass

@app.command()
def version():
    """Show the current version."""
    click.echo("httphive v0.1.0")

app.add_command(add_command)
app.add_command(delete_command)
app.add_command(list_urls, "list")

if __name__ == "__main__":
    app()
