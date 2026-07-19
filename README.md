# NetMentor

NetMentor is a visual networking lab for refreshing Linux, LAN, routing, DNS, and TCP knowledge through investigation instead of passive reading.

It presents a broken or unexplained network scenario, asks the learner to predict what is happening, provides an isolated terminal and interactive topology, records the evidence they gather, and offers progressively stronger hints. A read-only Host Explorer connects the concepts back to the networking stack on the machine running NetMentor.

> **Current status:** the complete web learning flow is usable today, but lab networks are deterministic simulations. NetMentor does not yet create real Linux network namespaces or apply changes to the host. See [Current boundaries](#current-boundaries) for the exact distinction.

## What you can do

- Work through four guided networking investigations.
- Explore an interactive topology with hosts, bridges, routers, DNS servers, firewalls, and services.
- Run familiar diagnostic commands in an embedded terminal.
- Watch protocol events animate across the topology.
- Write a prediction before investigating so the lesson tests reasoning rather than command memorization.
- Ask for progressive hints based on the current scenario.
- Collect deterministic evidence and solve each case.
- Track attempts and mastery between browser sessions.
- Inspect the real host's interfaces, addresses, routes, neighbours, and listening sockets without modifying them.

## Lesson pack

### 1. The packet journey

Trace traffic between two hosts connected through a Linux bridge. The lesson reviews:

- Ethernet and MAC addresses
- broadcast domains
- ARP neighbour discovery
- Linux bridges and virtual interfaces
- ICMP echo traffic
- the relationship between Layer 2 and Layer 3

### 2. The missing route

Investigate a client that can reach its gateway but cannot reach a remote service subnet. The lesson reviews:

- directly connected routes
- destination prefixes and longest-prefix matching
- gateways and next hops
- forwarding between subnets
- unreachable next hops
- separating local-link failures from routing failures

### 3. IP works, name fails

Diagnose an application that is reachable by IP address but not by hostname. The lesson reviews:

- the DNS query path
- resolver configuration
- `NXDOMAIN`
- distinguishing name resolution from transport reachability
- using `dig` and `ping` as independent tests

### 4. The silent service

Explain why a reachable server refuses an application connection. The lesson reviews:

- TCP listeners
- SYN, RST, refusal, and timeout behavior
- firewall reachability versus application availability
- inspecting sockets with `ss`
- interpreting client errors from `curl`

## Interface tour

### Overview

The dashboard recommends the next lesson, shows the learning path, and summarizes available labs, diagnostic tools, and safety status.

### Lab workspace

The lab screen combines four synchronized areas:

1. **Mission panel** — describes the incident and asks for a prediction.
2. **Topology canvas** — visualizes nodes, links, addressing, and protocol movement.
3. **Lab terminal** — accepts diagnostic commands and displays scenario-specific output.
4. **Evidence panel** — tracks whether the learner has collected enough independent observations to support a diagnosis.

The terminal currently supports this intentionally small command set:

```text
ip addr
ip link
ip route
ip neigh
ping <address>
dig <name>
ss -lnt
curl <url>
traceroute <address>
help
clear
```

Commands are parsed into argument lists. They are never passed to a host shell.

### Host Explorer

Host Explorer runs a fixed set of read-only commands:

```text
ip -brief link
ip -brief address
ip route
ip neigh
ss -lntup
```

The browser cannot supply additional host commands or arguments. Host Explorer does not use `sudo` and cannot change interfaces, routes, firewall rules, sockets, or services.

### Progress

Progress is calculated from deterministic lesson evidence. For each lesson, NetMentor stores the highest score and number of attempts. Data remains local in SQLite.

## Architecture

```text
Browser
  React + TypeScript + Vite
  React Flow topology + xterm.js terminal
           │
           │ REST and WebSocket over loopback
           ▼
Local API
  FastAPI + Pydantic
  lesson engine + command simulator
  read-only host inspector
           │
           ▼
SQLite
  sessions, commands, predictions, hints, scores
```

### Frontend

The frontend lives in `frontend/` and uses:

- React 19 and TypeScript
- Vite for development and production builds
- Bun for dependency installation and script execution
- `@xyflow/react` for the topology canvas
- xterm.js for the embedded terminal
- Lucide for interface icons
- custom CSS for the visual system and responsive desktop layout

During development, Vite proxies `/api` and `/ws` to the backend at `127.0.0.1:8000`.

### Backend

The backend lives in `backend/` and uses:

- Python 3.12
- FastAPI and Pydantic
- SQLite from the Python standard library
- fixed-argument subprocess calls for read-only host inspection
- a deterministic scenario engine for command output and grading
- a WebSocket channel for live session events

Lesson definitions contain topology nodes, edges, learning objectives, predictions, progressive hints, and required evidence. The model-facing and privileged-execution boundaries are intentionally separate from grading: an AI explanation must never be able to mark its own answer correct or authorize a system change.

### Data model

Each session stores:

- session and lesson identifiers
- lifecycle status (`active` or `solved`)
- the learner's prediction
- commands and simulated outputs
- number of requested hints
- deterministic evidence score
- creation and update timestamps

By default the database is stored at:

```text
~/.local/share/netmentor/netmentor.db
```

Set `NETMENTOR_DATA_DIR` to place it elsewhere.

## Requirements

- Ubuntu or another Linux distribution with `iproute2`
- Python 3.12 or newer
- Bun 1.3.5 or newer
- `ip` and `ss` for Host Explorer

The simulated lessons do not require root, Docker, Kubernetes, packet-capture capabilities, or internet access after dependencies are installed.

## Installation

From the project directory:

```bash
cd /home/rushikeshg25/personal/netmentor
make install
```

This command:

1. Creates `.venv` using Python.
2. Installs the backend and its test dependencies.
3. Installs the frontend with `bun install --frozen-lockfile`.

To perform the same steps manually:

```bash
python3 -m venv .venv
.venv/bin/pip install -e 'backend[dev]'
cd frontend
bun install --frozen-lockfile
```

## Running locally

NetMentor uses two local development processes.

Start the API from the repository root:

```bash
.venv/bin/uvicorn netmentor.main:app --app-dir backend --reload
```

Start the frontend in another terminal:

```bash
cd frontend
bun run dev
```

Open <http://127.0.0.1:5173>. The backend is available at <http://127.0.0.1:8000>, and its generated API documentation is available at <http://127.0.0.1:8000/docs>.

Both services bind to loopback by default. Do not expose the development servers to a LAN without adding authentication and reviewing the host-inspection endpoints.

## Configuration

Copy `.env.example` if you want to prepare optional AI configuration:

```bash
cp .env.example .env
```

Available variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `NETMENTOR_DATA_DIR` | `~/.local/share/netmentor` | SQLite and future local runtime data |
| `NETMENTOR_LLM_BASE_URL` | `http://127.0.0.1:8787/v1` | Planned OpenAI-compatible mentor endpoint |
| `NETMENTOR_LLM_API_KEY` | none | Planned endpoint authentication |
| `NETMENTOR_LLM_MODEL` | `gpt-5.5` | Planned mentor model identifier |

The current release uses deterministic hints and does not send lesson data to an LLM. The LLM variables document the intended integration and are not consumed yet.

## API reference

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Return version and runtime mode |
| `GET` | `/api/lessons` | List lesson definitions and topologies |
| `GET` | `/api/host` | Return the fixed read-only host snapshot |
| `GET` | `/api/progress` | Return mastery and attempt counts |
| `POST` | `/api/sessions?lesson_id=…` | Start a lesson session |
| `GET` | `/api/sessions/{id}` | Read a session and its lesson |
| `POST` | `/api/sessions/{id}/prediction` | Save the learner's prediction |
| `POST` | `/api/sessions/{id}/command` | Execute a supported simulated command |
| `POST` | `/api/sessions/{id}/hint` | Return the next progressive hint |
| `WS` | `/ws/sessions/{id}` | Receive live session and packet events |

Interactive OpenAPI documentation is generated by FastAPI at `/docs` while the backend is running.

## Development commands

```bash
# Print the two development commands
make dev

# Run backend tests and build the frontend
make test

# Create a production frontend build
make build
```

Frontend-only commands:

```bash
cd frontend
bun run dev
bun run build
bun run test
```

## Testing

Backend tests currently verify:

- all lesson definitions are returned
- sessions can be created
- diagnostic evidence updates the score
- completing required evidence solves a lesson
- arbitrary commands are rejected instead of reaching the shell

The production build runs TypeScript checking before Vite compilation:

```bash
make test
```

Tests use a temporary data directory and do not touch the normal SQLite database.

## Safety model

NetMentor treats educational content, AI output, browser input, and learner commands as untrusted.

Current safeguards include:

- Loopback-only development defaults.
- No `sudo` usage by the backend.
- No general-purpose host shell endpoint.
- A small allowlist for simulated lab commands.
- `shlex` parsing with no shell expansion, redirection, pipelines, or command substitution.
- Fixed `argv` arrays for host inspection.
- Deterministic grading independent from hints or future model output.
- No host firewall, routing, DNS, interface, or service mutation.

Before adding real labs, the privileged component must remain a separate minimal helper. It should accept only typed, validated operations such as creating a named namespace or veth pair; tag every resource with a session ID; reject arbitrary commands; drop learner processes back to the invoking UID; and guarantee idempotent cleanup after success, failure, interruption, or restart.

## Current boundaries

Implemented now:

- complete local web interface
- four interactive lesson families
- deterministic command simulation and grading
- progressive hints
- packet-event visualization
- local session and progress persistence
- read-only host inspection
- REST and WebSocket backend

Not implemented yet:

- real network namespaces, veth pairs, bridges, or namespace-local services
- real packet capture or protocol decoding
- LLM-generated explanations or adaptive lesson selection
- active LAN discovery
- host firewall or routing changes
- automatic remediation
- authentication for remote access

These are explicit boundaries, not hidden fallbacks. The simulator establishes the teaching workflow and safety contract before privileged execution is introduced.

## Roadmap

1. Add a minimal privileged helper with a typed operation protocol and idempotent cleanup.
2. Port the four simulated scenarios to real Linux network namespaces.
3. Stream real packet events from namespace-local captures into the topology.
4. Add optional OpenAI-compatible explanations while keeping grading deterministic.
5. Add knowledge assessment, spaced repetition, and adaptive lesson selection.
6. Add opt-in, bounded LAN discovery and passive device baselining.
7. Package the built frontend with the backend for a single-command local launch.

## Troubleshooting

### The UI says the backend is unavailable

Confirm the API is running:

```bash
curl http://127.0.0.1:8000/api/health
```

Expected response:

```json
{"status":"ok","mode":"simulated","version":"0.1.0"}
```

### Host Explorer shows `Unavailable`

Verify `ip` and `ss` are installed and available on `PATH`:

```bash
command -v ip
command -v ss
```

On Ubuntu, both are provided by `iproute2`.

### Frontend dependencies are out of sync

Use the committed Bun lockfile:

```bash
cd frontend
bun install --frozen-lockfile
```

### Reset local progress

Stop the backend, then move or remove the SQLite file under `~/.local/share/netmentor/`. This permanently clears local session history, so make a copy first if the data matters.

## Project layout

```text
netmentor/
├── backend/
│   ├── netmentor/
│   │   └── main.py        # API, lessons, simulator, persistence, host inspection
│   ├── tests/
│   │   └── test_api.py
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── App.tsx        # screens and topology workspace
│   │   ├── Terminal.tsx   # xterm.js integration
│   │   ├── styles.css     # visual system
│   │   └── types.ts
│   ├── package.json
│   └── vite.config.ts
├── .env.example
├── Makefile
└── README.md
```

## Privacy

NetMentor stores progress locally and currently makes no AI or analytics requests. Host Explorer returns network metadata only to the local browser session. Some output can still contain private addresses, interface names, process names, or listening services, so review it before sharing screenshots or logs.

