from __future__ import annotations

import json
import os
import shlex
import sqlite3
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATA_DIR = Path(os.getenv("NETMENTOR_DATA_DIR", Path.home() / ".local/share/netmentor"))
DB_PATH = DATA_DIR / "netmentor.db"

LESSONS: dict[str, dict[str, Any]] = {
    "packet-journey": {
        "id": "packet-journey", "title": "The packet journey", "topic": "LAN fundamentals",
        "difficulty": "Foundation", "duration": "12 min", "color": "#65e6c4",
        "mission": "Trace how workstation-a discovers and reaches api-server across a Linux bridge.",
        "prediction": "Before probing: which protocol discovers api-server's MAC address?",
        "hints": ["Start at Layer 2. Inspect the neighbour table.", "Try `ip neigh`, then send traffic with `ping 10.10.0.20`.", "The first ICMP packet waits while ARP resolves 10.10.0.20."],
        "goal_commands": ["ip neigh", "ping"],
        "nodes": [
            {"id":"client","label":"workstation-a","kind":"host","ip":"10.10.0.10/24","x":40,"y":130},
            {"id":"bridge","label":"br-lab0","kind":"bridge","ip":"Layer 2","x":330,"y":130},
            {"id":"server","label":"api-server","kind":"service","ip":"10.10.0.20/24 :8080","x":620,"y":130},
        ],
        "edges": [{"source":"client","target":"bridge","label":"veth-a"},{"source":"bridge","target":"server","label":"veth-b"}],
    },
    "broken-route": {
        "id":"broken-route","title":"The missing route","topic":"Routing","difficulty":"Intermediate","duration":"18 min","color":"#7da7ff",
        "mission":"client can reach its gateway but not the service subnet. Find the routing error.",
        "prediction":"Which routing-table field decides the next hop for 10.20.0.20?",
        "hints":["Prove local reachability before blaming the service.","Compare `ip route` with the destination prefix.","The route to 10.20.0.0/24 points at an unreachable next hop."],
        "goal_commands":["ping 10.10.0.1","ip route"],
        "nodes":[{"id":"client","label":"client","kind":"host","ip":"10.10.0.10/24","x":20,"y":130},{"id":"router","label":"router","kind":"router","ip":"10.10.0.1 ↔ 10.20.0.1","x":325,"y":130},{"id":"server","label":"service","kind":"service","ip":"10.20.0.20/24 :8080","x":650,"y":130}],
        "edges":[{"source":"client","target":"router","label":"10.10.0.0/24"},{"source":"router","target":"server","label":"10.20.0.0/24"}],
    },
    "dns-mystery": {
        "id":"dns-mystery","title":"IP works, name fails","topic":"DNS","difficulty":"Intermediate","duration":"15 min","color":"#c78cff",
        "mission":"The API answers by IP, but api.lab does not resolve. Locate the failed layer.",
        "prediction":"What does reaching the IP successfully prove—and what does it not prove?",
        "hints":["Separate name resolution from transport reachability.","Compare `ping 10.10.0.20` and `dig api.lab`.","The configured resolver has no api.lab record."],
        "goal_commands":["ping 10.10.0.20","dig api.lab"],
        "nodes":[{"id":"client","label":"workstation","kind":"host","ip":"10.10.0.10/24","x":20,"y":130},{"id":"dns","label":"lab-dns","kind":"dns","ip":"10.10.0.53 :53","x":330,"y":30},{"id":"server","label":"api.lab","kind":"service","ip":"10.10.0.20 :8080","x":650,"y":130}],
        "edges":[{"source":"client","target":"dns","label":"DNS · UDP 53"},{"source":"client","target":"server","label":"TCP 8080"}],
    },
    "silent-service": {
        "id":"silent-service","title":"The silent service","topic":"TCP","difficulty":"Intermediate","duration":"16 min","color":"#ffb86b",
        "mission":"Packets reach the server, but the application connection is refused. Explain why.",
        "prediction":"How does connection refused differ from a timeout at packet level?",
        "hints":["A refusal is a response, not silence.","Inspect listeners with `ss -lnt`.","Nothing is listening on TCP port 8080, so the kernel returns RST."],
        "goal_commands":["ss -lnt","curl"],
        "nodes":[{"id":"client","label":"client","kind":"host","ip":"10.10.0.10/24","x":40,"y":130},{"id":"firewall","label":"nftables","kind":"firewall","ip":"ACCEPT tcp/8080","x":330,"y":130},{"id":"server","label":"web","kind":"service","ip":"10.10.0.20 :8080","x":620,"y":130}],
        "edges":[{"source":"client","target":"firewall","label":"SYN"},{"source":"firewall","target":"server","label":"RST"}],
    },
}

class CommandIn(BaseModel):
    command: str

class PredictionIn(BaseModel):
    prediction: str

def db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("""CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY, lesson_id TEXT NOT NULL, status TEXT NOT NULL,
        prediction TEXT NOT NULL DEFAULT '', commands TEXT NOT NULL DEFAULT '[]',
        hints INTEGER NOT NULL DEFAULT 0, score INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
    connection.commit()
    return connection

def session_payload(row: sqlite3.Row) -> dict[str, Any]:
    result = dict(row)
    result["commands"] = json.loads(result["commands"])
    result["lesson"] = LESSONS[result["lesson_id"]]
    return result

def safe_run(argv: list[str]) -> str:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=2, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return "Unavailable"

def host_snapshot() -> dict[str, Any]:
    return {
        "links": safe_run(["ip", "-brief", "link"]),
        "addresses": safe_run(["ip", "-brief", "address"]),
        "routes": safe_run(["ip", "route"]),
        "neighbours": safe_run(["ip", "neigh"]),
        "sockets": safe_run(["ss", "-lntup"]),
    }

def simulate(lesson_id: str, raw: str) -> tuple[str, str | None]:
    try:
        parts = shlex.split(raw)
    except ValueError:
        return "netmentor: unmatched quote", None
    if not parts:
        return "", None
    command = " ".join(parts)
    allowed = {"ip", "ping", "dig", "ss", "curl", "traceroute", "help", "clear"}
    if parts[0] not in allowed:
        return f"{parts[0]}: not available in this lab. Try help.", None
    if parts[0] == "help":
        return "Available: ip addr | ip link | ip route | ip neigh | ping <ip> | dig <name> | ss -lnt | curl <url>", None
    if parts[0] == "ip":
        if "route" in parts:
            output = "default via 10.10.0.254 dev eth0\n10.10.0.0/24 dev eth0 proto kernel scope link src 10.10.0.10"
            if lesson_id == "broken-route": output += "\n10.20.0.0/24 via 10.10.0.99 dev eth0  # suspicious"
            return output, "route"
        if "neigh" in parts:
            return "10.10.0.20 dev eth0 lladdr 02:42:ac:10:00:20 REACHABLE", "arp"
        if "link" in parts:
            return "1: lo: <LOOPBACK,UP> mtu 65536\n2: eth0@if3: <BROADCAST,MULTICAST,UP> mtu 1500", None
        return "eth0    UP    10.10.0.10/24", None
    if parts[0] == "ping":
        target = parts[-1]
        if lesson_id == "broken-route" and target.startswith("10.20"):
            return f"From 10.10.0.99 icmp_seq=1 Destination Host Unreachable", "drop"
        return f"64 bytes from {target}: icmp_seq=1 ttl=64 time=0.21 ms", "icmp"
    if parts[0] == "dig":
        name = parts[-1]
        if lesson_id == "dns-mystery":
            return f";; ->>HEADER<<- opcode: QUERY, status: NXDOMAIN\n;; QUESTION SECTION:\n;{name}. IN A", "dns-fail"
        return f"{name}. 60 IN A 10.10.0.20", "dns"
    if parts[0] == "ss":
        return "State  Recv-Q Send-Q Local Address:Port\nLISTEN 0 128 10.10.0.20:22", "tcp"
    if parts[0] == "curl":
        if lesson_id == "silent-service": return "curl: (7) Failed to connect to 10.10.0.20 port 8080: Connection refused", "rst"
        return "HTTP/1.1 200 OK\n\nhello from api-server", "tcp"
    return "traceroute to 10.20.0.20\n1  10.10.0.1  0.31 ms\n2  * * *", "route"

app = FastAPI(title="NetMentor API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
connections: dict[str, list[WebSocket]] = {}

@app.get("/api/health")
def health(): return {"status":"ok","mode":"simulated","version":"0.1.0"}

@app.get("/api/lessons")
def lessons(): return list(LESSONS.values())

@app.get("/api/host")
def inspect_host(): return host_snapshot()

@app.get("/api/progress")
def progress():
    with db() as conn:
        rows = conn.execute("SELECT lesson_id, MAX(score) score, COUNT(*) attempts FROM sessions GROUP BY lesson_id").fetchall()
    stats = {r["lesson_id"]: dict(r) for r in rows}
    return [{"lesson_id": key, "topic": lesson["topic"], "score": stats.get(key, {}).get("score", 0), "attempts": stats.get(key, {}).get("attempts", 0)} for key, lesson in LESSONS.items()]

@app.post("/api/sessions")
def create_session(lesson_id: str):
    if lesson_id not in LESSONS: raise HTTPException(404, "Unknown lesson")
    now = datetime.now(UTC).isoformat(); session_id = uuid.uuid4().hex[:12]
    with db() as conn:
        conn.execute("INSERT INTO sessions VALUES (?, ?, 'active', '', '[]', 0, 0, ?, ?)", (session_id, lesson_id, now, now)); conn.commit()
        row = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
    return session_payload(row)

@app.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    with db() as conn: row = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
    if not row: raise HTTPException(404, "Unknown session")
    return session_payload(row)

@app.post("/api/sessions/{session_id}/prediction")
def save_prediction(session_id: str, body: PredictionIn):
    with db() as conn:
        conn.execute("UPDATE sessions SET prediction=?, updated_at=? WHERE id=?", (body.prediction[:1000], datetime.now(UTC).isoformat(), session_id)); conn.commit()
    return {"ok": True}

async def broadcast(session_id: str, message: dict[str, Any]):
    for socket in connections.get(session_id, [])[:]:
        try: await socket.send_json(message)
        except Exception: connections[session_id].remove(socket)

@app.post("/api/sessions/{session_id}/command")
async def command(session_id: str, body: CommandIn):
    with db() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if not row: raise HTTPException(404, "Unknown session")
        commands = json.loads(row["commands"]); output, packet = simulate(row["lesson_id"], body.command)
        commands.append({"command":body.command,"output":output,"at":datetime.now(UTC).isoformat()})
        goals = LESSONS[row["lesson_id"]]["goal_commands"]
        matched = sum(any(goal in entry["command"] for entry in commands) for goal in goals)
        score = round(matched / len(goals) * 100); status = "solved" if score == 100 else "active"
        conn.execute("UPDATE sessions SET commands=?, score=?, status=?, updated_at=? WHERE id=?", (json.dumps(commands), score, status, datetime.now(UTC).isoformat(), session_id)); conn.commit()
    await broadcast(session_id, {"type":"packet","packet":packet,"command":body.command,"score":score,"status":status})
    return {"output":output,"packet":packet,"score":score,"status":status}

@app.post("/api/sessions/{session_id}/hint")
def hint(session_id: str):
    with db() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if not row: raise HTTPException(404, "Unknown session")
        hints = LESSONS[row["lesson_id"]]["hints"]; index = min(row["hints"], len(hints)-1)
        conn.execute("UPDATE sessions SET hints=hints+1, updated_at=? WHERE id=?", (datetime.now(UTC).isoformat(), session_id)); conn.commit()
    return {"hint":hints[index],"level":index+1}

@app.websocket("/ws/sessions/{session_id}")
async def session_socket(websocket: WebSocket, session_id: str):
    await websocket.accept(); connections.setdefault(session_id, []).append(websocket)
    await websocket.send_json({"type":"connected","session_id":session_id})
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        connections[session_id].remove(websocket)

