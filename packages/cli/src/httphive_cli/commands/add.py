import sys

import click
import httpx
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from .. import db
from ..parsers import ParserRegistry, ParsedResult


console = Console()
err_console = Console(stderr=True)


def validate_url(url: str) -> str | None:
    try:
        cleaned = url.rstrip("`\n\r\t ")
        if not cleaned:
            return None
        parsed = httpx.URL(cleaned)
        if parsed.scheme not in ("http", "https"):
            return None
        return str(parsed)
    except (httpx.InvalidURL, Exception):
        return None


def validate_url_strict(url: str) -> str:
    result = validate_url(url)
    if result is None:
        raise click.BadParameter(f"Invalid URL: {url}")
    return result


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


def read_urls_from_stdin() -> list[tuple[str, ParsedResult | None]]:
    results = []
    for line in sys.stdin:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parsed = ParserRegistry.parse(line)
        if parsed:
            results.append((parsed.url, parsed))
        else:
            validated = validate_url(line)
            if validated:
                results.append((validated, None))
    return results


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
@click.option(
    "--quiet", "-q",
    is_flag=True,
    default=False,
    help="Suppress per-entry output (useful for piping)",
)
@click.option(
    "--force", "-f",
    is_flag=True,
    default=False,
    help="Update existing entries with new probe data",
)
def add_command(url, method, header, tag, note, probe, quiet, force):
    urls_to_add = []

    if url:
        validated = validate_url_strict(url)
        if validated:
            urls_to_add = [(validated, None)]
    elif not sys.stdin.isatty():
        stdin_urls = read_urls_from_stdin()
        if not stdin_urls:
            err_console.print("[red]Error: No URLs provided in stdin[/red]")
            raise click.Abort()
        urls_to_add = stdin_urls
    else:
        err_console.print("[yellow]Error: URL required. Provide as argument or pipe URLs via stdin.[/yellow]")
        console.print("\n[dim]Examples:[/dim]")
        console.print("  httphive add https://api.example.com")
        console.print("  cat urls.txt | httphive add")
        console.print("  httpx -sc -probe -l urls.txt | httphive add")
        console.print("  httpx -sc -probe -l urls.txt | httphive add --force")
        raise click.Abort()

    if not urls_to_add:
        err_console.print("[yellow]No valid URLs to add[/yellow]")
        raise click.Abort()

    db.init_db()

    tags_list = list(tag) if tag else None
    skipped_count = 0

    for url, parsed in urls_to_add:
        response_data = None
        if probe:
            response_data = probe_url(url, method, header)

        parsed_url = httpx.URL(url)
        params = dict(parsed_url.params) if parsed_url.params else None

        response_status = parsed.status_code if parsed else None
        if response_data:
            response_status = response_data["status"]

        probe_result = parsed.probe_result if parsed else None
        working_methods = parsed.working_methods if parsed else None
        severity = parsed.severity if parsed else None

        entry = db.add_entry(
            url=url,
            method=method,
            headers=header,
            query_params=params,
            tags=tags_list,
            notes=note,
            response_status=response_status,
            response_headers=response_data["headers"] if response_data else None,
            response_body=response_data["body"] if response_data else None,
            response_time_ms=response_data["time_ms"] if response_data else None,
            probe_result=probe_result,
            working_methods=working_methods,
            severity=severity,
            force=force,
        )

        if entry is None:
            skipped_count += 1
            if not quiet:
                console.print(f"[dim]Skipped duplicate: {escape(url)}[/dim]")
            continue

        if not quiet:
            console.print()
            console.print(Panel.fit(
                f"[bold cyan]{method}[/bold cyan]  [white]{escape(url)}[/white]",
                title="[bold green]+ Added Entry[/bold green]",
                border_style="green",
            ))

            if tags_list:
                tag_str = "  ".join(f"[bold white on blue] {t} [/bold white on blue]" for t in tags_list)
                console.print(f"\n[dim]Tags:[/dim]  {tag_str}")

            if note:
                console.print(f"\n[dim]Note:[/dim]  [italic]{note}[/italic]")

            if parsed and parsed.source != "plain":
                source_info = f"[dim]Source:[/dim]  {parsed.source}"
                if parsed.probe_result:
                    colour = "green" if parsed.probe_result == "SUCCESS" else "red"
                    source_info += f"  [{colour}]{parsed.probe_result}[/{colour}]"
                if parsed.status_code:
                    source_info += f"  [bold white]{parsed.status_code}[/bold white]"
                if parsed.working_methods:
                    source_info += f"  [cyan]{', '.join(parsed.working_methods)}[/cyan]"
                if parsed.severity:
                    source_info += f"  [yellow]{parsed.severity}[/yellow]"
                console.print(source_info)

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

    added_count = len(urls_to_add) - skipped_count
    if len(urls_to_add) > 1 and not quiet:
        if skipped_count > 0:
            console.print(f"[dim]Added {added_count} entries ({skipped_count} skipped duplicates)[/dim]")
        else:
            console.print(f"[dim]Added {added_count} entries[/dim]")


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