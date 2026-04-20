from datetime import datetime, timezone

import click
from rich.console import Console

from .. import api, db


console = Console()
err_console = Console(stderr=True)


@click.command("sync")
@click.option("--push", "-p", is_flag=True, help="Push local entries to server")
@click.option("--pull", is_flag=True, help="Pull entries from server to local")
@click.option("--full", "-f", is_flag=True, help="Sync all entries, ignoring last sync timestamp")
@click.option("--dry-run", "-n", is_flag=True, help="Preview what would be synced")
@click.option("--quiet", "-q", is_flag=True, help="Suppress output")
def sync_command(push, pull, full, dry_run, quiet):
    """Sync entries between local database and remote server.

    \b
    Bidirectional sync uses last-write-wins conflict resolution.
    Only entries modified since last sync are processed.

    \b
    Examples:
      httphive sync              # Bidirectional sync
      httphive sync --push       # Push local to server
      httphive sync --pull       # Pull from server
      httphive sync --pull --full # Pull all entries from server
      httphive sync --dry-run    # Preview changes
    """
    db.init_db()

    from ..config import config
    if not config.api_key:
        err_console.print("[red]Error: API key not configured[/red]")
        raise click.Abort()

    if not config.server_url:
        err_console.print("[red]Error: Server URL not configured[/red]")
        raise click.Abort()

    last_sync = db.get_last_sync()
    now = datetime.now(timezone.utc)

    if push:
        local_entries = db.list_entries_since(last_sync) if last_sync else db.list_entries()
        if not local_entries:
            if not quiet:
                console.print("[dim]No local entries to push[/dim]")
            return

        if dry_run:
            if not quiet:
                console.print(f"[yellow]DRY RUN: Would push {len(local_entries)} entry(s):[/yellow]")
                for e in local_entries:
                    console.print(f"  {e.url}")
            return

        if not quiet:
            console.print(f"[dim]Pushing {len(local_entries)} entry(s) to server...[/dim]")

        try:
            result = api.api_client.push_entries(local_entries)
            added = result.get("added", 0)
            updated = result.get("updated", 0)
            if not quiet:
                console.print(f"[green]Pushed {added} new, {updated} updated[/green]")
        except Exception as e:
            err_console.print(f"[red]Push failed: {e}[/red]")
            raise click.Abort()

    elif pull:
        if not quiet:
            fetch_since = None if full else last_sync
            if fetch_since:
                console.print("[dim]Fetching entries modified since last sync...[/dim]")
            else:
                console.print("[dim]Fetching all entries from server...[/dim]")

        try:
            remote_entries = api.api_client.get_entries(since=None if full else last_sync)
        except Exception as e:
            err_console.print(f"[red]Pull failed: {e}[/red]")
            raise click.Abort()

        if not remote_entries:
            if not quiet:
                console.print("[dim]No remote entries to pull[/dim]")
            return

        if dry_run:
            if not quiet:
                console.print(f"[yellow]DRY RUN: Would pull {len(remote_entries)} entry(s):[/yellow]")
                for e in remote_entries[:10]:
                    console.print(f"  {e.get('url', 'unknown')}")
            return

        added = 0
        updated = 0
        for re in remote_entries:
            existing = db.get_entry_by_url(re["url"])
            if existing:
                if not full and last_sync and existing.updated_at.replace(tzinfo=None) > last_sync.replace(tzinfo=None):
                    continue
                existing.method = re.get("method", "GET")
                existing.headers = re.get("headers")
                existing.query_params = re.get("query_params")
                existing.tags = re.get("tags")
                existing.notes = re.get("notes") or ""
                existing.request_body = re.get("request_body")
                existing.response_status = re.get("response_status")
                existing.response_headers = re.get("response_headers")
                existing.response_body = re.get("response_body")
                existing.response_time_ms = re.get("response_time_ms")
                existing.updated_at = now
                existing.synced_at = now
                db.get_session().commit()
                updated += 1
            else:
                db.add_entry(
                    url=re["url"],
                    method=re.get("method", "GET"),
                    headers=re.get("headers"),
                    query_params=re.get("query_params"),
                    tags=re.get("tags"),
                    notes=re.get("notes"),
                    request_body=re.get("request_body"),
                    response_status=re.get("response_status"),
                    response_headers=re.get("response_headers"),
                    response_body=re.get("response_body"),
                    response_time_ms=re.get("response_time_ms"),
                )
                added += 1

        if not quiet:
            console.print(f"[green]Pulled {added} new, {updated} updated[/green]")

    else:
        local_entries = db.list_entries_since(last_sync) if last_sync else db.list_entries()

        if dry_run:
            if not quiet:
                console.print(f"[yellow]DRY RUN: Would sync {len(local_entries)} entry(s):[/yellow]")
                for e in local_entries:
                    console.print(f"  {e.url}")
            return

        if not quiet:
            console.print(f"[dim]Syncing {len(local_entries)} entry(s) with server...[/dim]")

        try:
            remote_data = api.api_client.sync_entries(
                entries=local_entries,
                last_sync=last_sync,
            )
            added = remote_data.get("added", 0)
            updated = remote_data.get("updated", 0)
            conflicts = remote_data.get("conflicts", 0)

            for re in remote_data.get("entries", []):
                existing = db.get_entry_by_url(re["url"])
                if not existing:
                    db.add_entry(
                        url=re["url"],
                        method=re.get("method", "GET"),
                        headers=re.get("headers"),
                        query_params=re.get("query_params"),
                        tags=re.get("tags"),
                        notes=re.get("notes"),
                        request_body=re.get("request_body"),
                        response_status=re.get("response_status"),
                        response_headers=re.get("response_headers"),
                        response_body=re.get("response_body"),
                        response_time_ms=re.get("response_time_ms"),
                    )

            if not quiet:
                console.print(f"[green]Synced: {added} added, {updated} updated, {conflicts} conflicts[/green]")
        except Exception as e:
            err_console.print(f"[red]Sync failed: {e}[/red]")
            raise click.Abort()

    db.set_last_sync(now)
    api.api_client.close()