import click
from rich.console import Console
from rich.markup import escape

from .. import db


console = Console()
err_console = Console(stderr=True)


@click.command("delete")
@click.argument("entry_id", required=False)
@click.option("--url", "-u", "url", metavar="URL", help="Delete by URL instead of ID")
@click.option("--all", "wipe_all", is_flag=True, help="Wipe entire database")
@click.option("--dry-run", "-n", is_flag=True, help="Preview what would be deleted")
@click.option("--force", "-f", is_flag=True, help="Skip confirmation prompts")
@click.option("--quiet", "-q", is_flag=True, help="Suppress output")
def delete_command(entry_id, url, wipe_all, dry_run, force, quiet):
    """Delete entries from the database.

    \b
    Examples:
      httphive delete 550e8400-e29b-41d4-a716-446655440000
      httphive delete --url https://api.example.com
      httphive delete --url https://api.example.com --force
      httphive delete --all
      httphive delete --all --dry-run
    """
    db.init_db()

    if entry_id:
        entry = db.get_entry(entry_id)
        entries_to_delete = [entry] if entry else []
    elif url:
        entries_to_delete = db.get_entries_by_url(url)
    elif wipe_all:
        entries_to_delete = db.list_entries()
    else:
        err_console.print("[red]Error: Provide entry_id, --url, or --all[/red]")
        raise click.Abort()

    if not entries_to_delete:
        err_console.print("[yellow]No entries found to delete[/yellow]")
        return

    count = len(entries_to_delete)

    if not quiet:
        if dry_run:
            console.print(f"[yellow]DRY RUN: Would delete {count} entry(s):[/yellow]")
            for e in entries_to_delete:
                console.print(f"  [cyan]{escape(e.id)}[/cyan]  {escape(e.url)}")
            return

        if count == 1:
            console.print(f"[bold]Delete entry?[/bold]")
            console.print(f"  [cyan]{escape(entries_to_delete[0].url)}[/cyan]")
        else:
            console.print(f"[bold]Delete {count} entries?[/bold]")
            for e in entries_to_delete[:5]:
                console.print(f"  [cyan]{escape(e.id[:8])}...[/cyan]  {escape(e.url)}")
            if count > 5:
                console.print(f"  [dim]... and {count - 5} more[/dim]")

        if not force:
            if not click.confirm("Delete?"):
                console.print("[yellow]Cancelled[/yellow]")
                return

    if wipe_all:
        db.wipe_database()
    else:
        for e in entries_to_delete:
            db.delete_entry(e.id)

    if not quiet:
        console.print(f"[green]Deleted {count} entry(ies)[/green]")
