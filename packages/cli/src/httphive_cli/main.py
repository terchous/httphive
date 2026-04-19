import click
from .commands.add import add_command
from .commands.delete import delete_command
from .commands.list_urls import list_urls
from .commands.server import server_group
from .commands.sync import sync_command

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
app.add_command(server_group, name="server")
app.add_command(sync_command)

if __name__ == "__main__":
    app()
