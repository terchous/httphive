import os
import signal
import subprocess
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel

console = Console()
err_console = Console(stderr=True)

PID_FILE = Path.home() / ".config" / "httphive" / "server.pid"


def get_pid_file() -> Path:
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    return PID_FILE


def read_pid() -> int | None:
    pid_file = get_pid_file()
    if pid_file.exists():
        try:
            return int(pid_file.read_text().strip())
        except (ValueError, FileNotFoundError):
            return None
    return None


def write_pid(pid: int) -> None:
    get_pid_file().write_text(str(pid))


def clear_pid() -> None:
    pid_file = get_pid_file()
    if pid_file.exists():
        pid_file.unlink()


def is_process_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


@click.group("server")
def server_group():
    """Manage the httphive backend server."""
    pass


@server_group.command("start")
@click.option("--host", default="0.0.0.0", help="Server host")
@click.option("--port", default=8000, type=int, help="Server port")
@click.option("--reload", is_flag=True, help="Enable auto-reload")
def start(host, port, reload):
    """Start the httphive server (blocking)."""
    check = read_pid()
    if check and is_process_running(check):
        err_console.print(f"[red]Server already running (PID: {check})[/red]")
        raise click.Abort()

    console.print(Panel.fit(
        f"[bold]Starting httphive server[/bold]\n"
        f"Host: [cyan]{host}[/cyan]\n"
        f"Port: [cyan]{port}[/cyan]",
        title="[bold green]httphive-server[/bold green]",
        border_style="green",
    ))

    env = os.environ.copy()
    env["SERVER_HOST"] = host
    env["SERVER_PORT"] = str(port)
    if reload:
        env["RELOAD"] = "true"

    try:
        proc = subprocess.run(
            ["uv", "run", "httphive-server"],
            env=env,
            check=True,
        )
    except subprocess.CalledProcessError as e:
        err_console.print(f"[red]Server failed to start: {e}[/red]")
        raise click.Abort()


@server_group.command("daemon")
@click.argument("action", type=click.Choice(["start", "stop", "restart", "status"]))
@click.option("--host", default="0.0.0.0", help="Server host")
@click.option("--port", default=8000, type=int, help="Server port")
def daemon(action, host, port):
    """Manage the httphive server as a background process."""
    pid = read_pid()

    if action == "start":
        if pid and is_process_running(pid):
            console.print(f"[yellow]Server already running (PID: {pid})[/yellow]")
            return

        console.print(f"[dim]Starting server on {host}:{port}...[/dim]")

        env = os.environ.copy()
        env["SERVER_HOST"] = host
        env["SERVER_PORT"] = str(port)

        proc = subprocess.Popen(
            ["uv", "run", "httphive-server"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        write_pid(proc.pid)

        import time
        time.sleep(1)

        if is_process_running(proc.pid):
            console.print(f"[green]Server started (PID: {proc.pid})[/green]")
        else:
            err_console.print("[red]Server failed to start[/red]")
            clear_pid()
            raise click.Abort()

    elif action == "stop":
        if not pid or not is_process_running(pid):
            console.print("[yellow]Server not running[/yellow]")
            clear_pid()
            return

        try:
            os.kill(pid, signal.SIGTERM)
            console.print(f"[green]Server stopped (PID: {pid})[/green]")
        except OSError:
            console.print("[yellow]Could not stop server (process may have exited)[/yellow]")
        clear_pid()

    elif action == "restart":
        if pid and is_process_running(pid):
            try:
                os.kill(pid, signal.SIGTERM)
                console.print(f"[dim]Stopped server (PID: {pid})[/dim]")
            except OSError:
                pass

        import time
        time.sleep(1)

        env = os.environ.copy()
        env["SERVER_HOST"] = host
        env["SERVER_PORT"] = str(port)

        proc = subprocess.Popen(
            ["uv", "run", "httphive-server"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        write_pid(proc.pid)

        time.sleep(1)

        if is_process_running(proc.pid):
            console.print(f"[green]Server restarted (PID: {proc.pid})[/green]")
        else:
            err_console.print("[red]Server failed to start[/red]")
            clear_pid()
            raise click.Abort()

    elif action == "status":
        if pid and is_process_running(pid):
            console.print(f"[green]Server running (PID: {pid})[/green]")
        else:
            console.print("[dim]Server not running[/dim]")
            clear_pid()


@server_group.command("migrate")
@click.option("--revision", "-r", default="head", help="Migration revision")
@click.option("--create", "create_init", is_flag=True, help="Create initial migration")
def migrate(revision, create_init):
    """Run database migrations."""
    console.print(f"[dim]Running migration: {revision}...[/dim]")

    try:
        result = subprocess.run(
            [
                "uv", "run", "alembic",
                "upgrade" if revision == "head" else revision,
            ],
            cwd="../../backend",
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            console.print(f"[green]Migration complete: {revision}[/green]")
        else:
            err_console.print(f"[red]Migration failed: {result.stderr}[/red]")
            raise click.Abort()
    except Exception as e:
        err_console.print(f"[red]Migration error: {e}[/red]")
        raise click.Abort()


@server_group.command("createdb")
def createdb():
    """Create database tables."""
    console.print("[dim]Creating database tables...[/dim]")

    from httphive_backend.database import init_db, get_database_url

    url = get_database_url()
    console.print(f"[dim]Database: {url}[/dim]")

    init_db()
    console.print("[green]Tables created successfully[/green]")


def hash_api_key(key: str) -> str:
    """Hash an API key for storage."""
    import hashlib
    return hashlib.sha256(key.encode()).hexdigest()


@server_group.group("apikey")
def apikey_group():
    """Manage API keys."""
    pass


@apikey_group.command("create")
@click.option("--name", "-n", required=True, help="Name for this API key")
def apikey_create(name):
    """Create a new API key."""
    import secrets

    new_key = f"hh_{secrets.token_urlsafe(32)}"
    key_hash = hash_api_key(new_key)

    from httphive_backend.database import init_db, get_session, ApiKey

    init_db()
    session = get_session()

    api_key = ApiKey(
        key_hash=key_hash,
        name=name,
    )
    session.add(api_key)
    session.commit()
    session.close()

    console.print(Panel.fit(
        f"[bold green]API Key Created[/bold green]\n\n"
        f"[yellow]Name:[/yellow] {name}\n\n"
        f"[bold red]This is the only time you'll see this key:[/bold red]\n\n"
        f"[cyan]{new_key}[/cyan]\n\n"
        f"[dim]Store it securely - you won't be able to see it again![/dim]",
        title="[bold]httphive API Key[/bold]",
        border_style="green",
    ))


@apikey_group.command("list")
def apikey_list():
    """List all API keys."""
    from httphive_backend.database import init_db, get_session, ApiKey

    init_db()
    session = get_session()

    keys = session.query(ApiKey).all()
    session.close()

    if not keys:
        console.print("[yellow]No API keys found[/yellow]")
        return

    from rich.table import Table

    table = Table(show_header=True, header_style="bold")
    table.add_column("ID", style="dim")
    table.add_column("Name", style="cyan")
    table.add_column("Active", style="green")
    table.add_column("Created", style="dim")
    table.add_column("Last Used", style="dim")

    for key in keys:
        active = "[green]✓[/green]" if key.is_active else "[red]✗[/red]"
        created = key.created_at.strftime("%Y-%m-%d") if key.created_at else "-"
        last_used = key.last_used_at.strftime("%Y-%m-%d %H:%M") if key.last_used_at else "Never"

        table.add_row(
            key.id[:8] + "...",
            key.name,
            active,
            created,
            last_used,
        )

    console.print(table)


@apikey_group.command("revoke")
@click.argument("key_id")
def apikey_revoke(key_id):
    """Revoke an API key."""
    from httphive_backend.database import init_db, get_session, ApiKey

    init_db()
    session = get_session()

    key = session.query(ApiKey).filter(ApiKey.id == key_id).first()
    if not key:
        err_console.print(f"[red]API key not found: {key_id}[/red]")
        session.close()
        raise click.Abort()

    key_name = key.name
    key.is_active = False
    session.commit()
    session.close()

    console.print(f"[green]API key revoked: {key_name}[/green]")


@apikey_group.command("delete")
@click.argument("key_id")
def apikey_delete(key_id):
    """Delete an API key permanently."""
    from httphive_backend.database import init_db, get_session, ApiKey

    init_db()
    session = get_session()

    key = session.query(ApiKey).filter(ApiKey.id == key_id).first()
    if not key:
        err_console.print(f"[red]API key not found: {key_id}[/red]")
        session.close()
        raise click.Abort()

    key_name = key.name
    session.delete(key)
    session.commit()
    session.close()

    console.print(f"[green]API key deleted: {key_name}[/green]")