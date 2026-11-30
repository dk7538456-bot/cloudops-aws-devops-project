# OpsBeacon

**A calm, local-first incident command dashboard for cloud operations practice.** Create incidents, assign owners, update response status, and keep an audit trail in a small SQLite database. It runs without cloud credentials or third-party Python packages.

![OpsBeacon incident command dashboard](docs/dashboard-preview.svg)

## What it demonstrates

- Python HTTP and JSON API built with the standard library
- SQLite persistence with an incident event history
- Health endpoint for container and platform probes
- Docker Compose with a non-root user, read-only filesystem, dropped Linux capabilities, and persistent data volume
- GitHub Actions checks for compilation, API behavior, and container build
- Responsive operations dashboard with search, filters, severity, and status controls

## Run it

### Python (no dependencies)

Requires Python 3.10 or newer.

```bash
python app.py
```

Open [http://localhost:8080](http://localhost:8080). The first launch creates three sample incidents. Data is stored in `data/opsbeacon.db`.

### Docker Compose

Requires Docker with the Compose plugin.

```bash
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080). To stop the service, press `Ctrl+C`, then run `docker compose down`. Incident data remains in the named volume. To also remove the volume and its data, run `docker compose down --volumes`.

Change the local port with `OPSBEACON_PORT=8090 docker compose up --build`.

## API

All API responses are JSON. The service listens on port `8080` by default; configure `PORT` or `OPSBEACON_DB` through environment variables.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Database-backed health check |
| `GET` | `/api/incidents` | List incidents, critical first |
| `POST` | `/api/incidents` | Open an incident |
| `GET` | `/api/incidents/{id}` | Read an incident |
| `GET` | `/api/incidents/{id}/events` | Read its response history |
| `PATCH` | `/api/incidents/{id}` | Change status |
| `DELETE` | `/api/incidents/{id}` | Delete a demo incident |

Create an incident:

```bash
curl -X POST http://localhost:8080/api/incidents \
  -H 'Content-Type: application/json' \
  -d '{"title":"Elevated API latency","service":"Checkout API","severity":"high","owner":"Platform","summary":"p95 above SLO"}'
```

Move it into investigation (replace `INCIDENT_ID` with the returned id):

```bash
curl -X PATCH http://localhost:8080/api/incidents/INCIDENT_ID \
  -H 'Content-Type: application/json' -d '{"status":"investigating"}'
```

Allowed severities are `critical`, `high`, `medium`, and `low`. Allowed statuses are `open`, `investigating`, `mitigated`, and `resolved`.

## Run checks

```bash
python -m py_compile app.py
python -m unittest discover -s tests -v
```

The GitHub Actions workflow runs these checks and builds the Docker image for every push and pull request to `main`.

## Architecture

```text
Browser ──HTTP──> Python standard-library server ──> SQLite volume
                       ├── /                  dashboard
                       ├── /api/incidents      incident CRUD
                       └── /health             DB-backed probe
```

## Scope

This is a learning/demo app. It has no authentication, authorization, alert ingestion, or multi-user coordination. Keep it on localhost or a trusted lab network; do not expose it to the public internet or store real incident or customer data. For a production service, add identity-aware access control, TLS, input and audit retention policies, backups, and a managed database.

## License

MIT. See [LICENSE](LICENSE).
