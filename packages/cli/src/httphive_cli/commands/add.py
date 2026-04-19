import sys
from urllib.parse import urlparse, parse_qs

import click
import httpx
from rich.console import Console
from rich.panel import Panel

from .. import db


console = Console()


def validate_url(url: str) -> str:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise click.BadParameter("URL must start with http:// or https://")
        if not parsed.netloc and not parsed.path:
            raise click.BadParameter("URL must include a host")
        return url
    except click.BadParameter:
        raise
    except Exception as e:
        raise click.BadParameter(str(e))


def parse_header(ctx, param, value):
    if value is None:
        return None
    headers = {}
    for h in value:
        if ":" not in h:
            raise click.BadParameter(f"Header '{h}' must be in 'Key: Value' format")
        key, _, val = h.partition(":")
        headers[key.strip()] = val.strip()
    return headers


def read_urls_from_stdin() -> list[str]:
    urls = []
    for line in sys.stdin:
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


@click.command("add")
@click.argument("url", required=False)
@click.option(
    "--method", "-m",
    default="GET",
    type=click.Choice(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"], case_sensitive=False),
    show_default=True,
    help="HTTP method",
)
@click.option(
    "--header", "-H",
    multiple=True,
    callback=parse_header,
    metavar="KEY: VALUE",
    help="Request header (repeatable)",
)
@click.option(
    "--tag", "-t",
    multiple=True,
    metavar="TAG",
    help="Tag for categorisation (repeatable)",
)
@click.option(
    "--note", "-n",
    default="",
    metavar="TEXT",
    help="Free-text note about this entry",
)
@click.option(
    "--probe", "-p",
    is_flag=True,
    default=False,
    help="Send a live request and show the response status",
)
def add_command(url, method, header, tag, note, probe):
    urls_to_add = []

    if url:
        urls_to_add = [validate_url(url)]
    elif not sys.stdin.isatty():
        stdin_urls = read_urls_from_stdin()
        if not stdin_urls:
            console.print("[red]Error: No URLs provided in stdin[/red]", err=True)
            raise click.Abort()
        urls_to_add = [validate_url(u) for u in stdin_urls]
    else:
        console.print("[yellow]Error: URL required. Provide as argument or pipe URLs via stdin.[/yellow]", err=True)
        console.print("\n[dim]Examples:[/dim]")
        console.print("  httphive add https://api.example.com")
        console.print("  cat urls.txt | httphive add")
        raise click.Abort()

    db.init_db()

    tags_list = list(tag) if tag else None

    for url in urls_to_add:
        response_data = None
        if probe:
            response_data = probe_url(url, method, header)

        parsed = urlparse(url)
        params = parse_qs(parsed.query) if parsed.query else None

        entry = db.add_entry(
            url=url,
            method=method,
            headers=header,
            query_params=params,
            tags=tags_list,
            notes=note,
            response_status=response_data["status"] if response_data else None,
            response_headers=response_data["headers"] if response_data else None,
            response_body=response_data["body"] if response_data else None,
            response_time_ms=response_data["time_ms"] if response_data else None,
        )

        console.print()
        console.print(Panel.fit(
            f"[bold cyan]{method}[/bold cyan]  [white]{url}[/white]",
            title="[bold green]+ Added Entry[/bold green]",
            border_style="green",
        ))

        if tags_list:
            tag_str = "  ".join(f"[bold white on blue] {t} [/bold white on blue]" for t in tags_list)
            console.print(f"\n[dim]Tags:[/dim]  {tag_str}")

        if note:
            console.print(f"\n[dim]Note:[/dim]  [italic]{note}[/italic]")

        if response_data:
            status = response_data["status"]
            if status < 300:
                colour = "green"
            elif status < 400:
                colour = "yellow"
            else:
                colour = "red"

            console.print(
                f"\n[dim]Probe:[/dim]  "
                f"[bold {colour}]HTTP {status}[/bold {colour}]  "
                f"[dim]{response_data['time_ms']/1000:.2f}s[/dim]"
            )

        console.print(f"\n[dim]ID:[/dim]  [white]{entry.id}[/white]")
        console.print("[dim green]✓ Entry saved to local database[/dim green]\n")

    if len(urls_to_add) > 1:
        console.print(f"[dim]Added {len(urls_to_add)} entries[/dim]")


def probe_url(url: str, method: str, headers: dict | None) -> dict | None:
    try:
        with httpx.Client(timeout=8, follow_redirects=True) as client:
            resp = client.request(method, url, headers=headers)

        return {
            "status": resp.status_code,
            "headers": dict(resp.headers),
            "body": resp.text[:1000] if resp.text else None,
            "time_ms": resp.elapsed.total_seconds() * 1000,
        }
    except httpx.RequestError as e:
        console.print(f"[dim]Probe:[/dim]  [bold red]Failed[/bold red] — {e}")
        return None