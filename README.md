# httphive

CLI tool that stores HTTP/URL information in a local SQLite database with bidirectional sync to a remote backend API server.

## Features

- **Add URLs** - Add URLs from stdin/pipe with validation, duplicate detection
- **Auto-parse probe output** - Automatically extract status, probe result, working methods from httpx/nuclei output
- **List URLs** - Table/plain/json output formats, tag/search filtering
- **Delete** - Delete by ID, URL, or wipe entire database with dry-run and force flags
- **Sync** - Bidirectional sync with remote server (last-write-wins conflict resolution)
- **Server** - Manage backend (start, daemon, migrate, createdb, apikey management)

## Architecture

- **Local-first** with SQLite
- **Remote** PostgreSQL support
- **Bidirectional sync** using `synced_at` timestamp
- **No duplicates** based on URL
- **12-factor app** principles for authentication (env vars)
- **Extensible parsers** for tool output (httpx, nuclei, katana, naabu)

## Environment Variables

| Variable | Description |
|----------|-------------|
| `API_KEY` | Authentication (primary) |
| `HTTPHIVE_SERVER_URL` | CLI server URL |
| `DATABASE_URL` | Server DB connection |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | PostgreSQL connection |

## Commands

### CLI

```bash
httphive add <url>                        # Add URL from argument
cat urls.txt | httphive add              # Add URLs from stdin
httpx -sc -probe -l urls.txt | httphive add    # Add with probe data from httpx
httpx -sc -probe -l urls.txt | httphive add --force  # Force update existing entries
httphive list                           # List URLs with filters
httphive delete                         # Delete entries
httphive sync                           # Sync with remote server
httphive sync --pull --full             # Pull all entries from server
httphive server                         # Server management
```

### Server

```bash
httphive server start        # Start backend server
httphive server migrate    # Run migrations
httphive server createdb   # Create database
httphive server apikey    # Manage API keys
```

## Supported Input Formats

The `add` command automatically parses output from security tools:

| Tool | Format | Example | Extracted |
|------|--------|---------|----------|
| httpx -sc | `URL [STATUS]` | `https://example.com [200]` | status_code |
| httpx -probe | `URL [RESULT]` | `https://example.com [SUCCESS]` | probe_result |
| httpx -sc -probe | `URL [RESULT] [STATUS]` | `https://example.com [SUCCESS] [200]` | probe_result, status_code |
| httpx -x all | `URL [METHODS]` | `https://example.com [GET,POST]` | working_methods |
| httpx full | `URL [RESULT] [STATUS] [METHODS]` | `https://example.com [SUCCESS] [200] [GET,POST]` | all fields |
| nuclei | `[id] [type] [severity] URL` | `[log4j] [http] [critical] https://example.com` | severity |

## Completed

- CLI commands (add, list, delete, sync, server)
- Backend API with FastAPI
- SQLite + PostgreSQL support
- API key authentication
- Alembic migrations
- Extensible parser system for tool output
- New fields: probe_result, working_methods, severity