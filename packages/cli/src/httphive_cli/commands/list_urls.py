import json

import click
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from .. import db


console = Console()


@click.command("list", help="List URLs in the database.")
@click.option(
    "--tag", "-t",
    metavar="TAG",
    help="Filter by tag",
)
@click.option(
    "--search", "-s",
    metavar="TEXT",
    help="Search in URL and notes",
)
@click.option(
    "--probe", "-p",
    metavar="RESULT",
    help="Filter by probe result (SUCCESS, ERROR)",
)
@click.option(
    "--status",
    metavar="CODE",
    type=int,
    help="Filter by HTTP status code",
)
@click.option(
    "--method", "-m",
    metavar="METHOD",
    help="Filter by working method (GET, POST, etc.)",
)
@click.option(
    "--format", "-f",
    type=click.Choice(["table", "url", "json", "plain"], case_sensitive=False),
    default="table",
    help="Output format",
)
@click.option(
    "--plain",
    is_flag=True,
    help="Output plain URLs only (for piping)",
)
@click.option(
    "--quiet", "-q",
    is_flag=True,
    default=False,
    help="Suppress summary output",
)
def list_urls(tag, search, probe, status, method, format, plain, quiet):
    """List URLs in the httphive collection.

    \b
    Examples:
      httphive list
      httphive list --tag api
      httphive list --probe SUCCESS
      httphive list --status 200
      httphive list --method GET
      httphive list --plain | httpx
    """
    db.init_db()

    entries = db.list_entries(tag=tag, search=search, probe=probe, status=status, method=method)

    output_format = "plain" if plain else format

    if output_format == "plain":
        for entry in entries:
            click.echo(entry.url)
        return

    if output_format == "json":
        output = json.dumps([e.to_dict() for e in entries], indent=2)
        console.print(output)
        return

    if output_format == "url":
        for entry in entries:
            click.echo(entry.url)
        if not quiet:
            console.print(f"\n[dim]Total: {len(entries)} entries[/dim]")
        return

    if not entries:
        console.print("[dim]No entries found[/dim]")
        return

    table = Table(show_header=True, header_style="bold")
    table.add_column("URL", style="cyan")
    table.add_column("Method", style="magenta")
    table.add_column("Status", justify="center")
    table.add_column("Probe", justify="center")
    table.add_column("Methods", style="dim")
    table.add_column("Severity", style="dim")
    table.add_column("Tags", style="dim")

    for entry in entries:
        status = str(entry.response_status) if entry.response_status else "-"
        probe = entry.probe_result if entry.probe_result else "-"
        methods = ", ".join(entry.working_methods) if entry.working_methods else "-"
        severity = entry.severity if entry.severity else "-"
        tags = ", ".join(entry.tags) if entry.tags else "-"

        probe_style = "green" if probe == "SUCCESS" else ("red" if probe == "ERROR" else "dim")
        severity_style = "red" if severity in ("CRITICAL", "HIGH") else ("yellow" if severity == "MEDIUM" else "dim")

        table.add_row(
            escape(entry.url),
            entry.method,
            status,
            f"[{probe_style}]{probe}[/{probe_style}]",
            methods,
            f"[{severity_style}]{severity}[/{severity_style}]",
            tags,
        )

    console.print(table)
    if not quiet:
        console.print(f"\n[dim]Total: {len(entries)} entries[/dim]")

        console.print("\n[dim]To pipe URLs to another tool:[/dim]")
        console.print("  httphive list --plain | httpx")