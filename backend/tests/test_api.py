import os
from fastapi.testclient import TestClient

os.environ["NETMENTOR_DATA_DIR"] = "/tmp/netmentor-test"
from netmentor.main import app

client = TestClient(app)

def test_lessons_and_session_flow():
    lessons = client.get("/api/lessons").json()
    assert len(lessons) == 4
    session = client.post("/api/sessions?lesson_id=packet-journey").json()
    first = client.post(f"/api/sessions/{session['id']}/command", json={"command":"ip neigh"}).json()
    assert first["score"] == 50
    second = client.post(f"/api/sessions/{session['id']}/command", json={"command":"ping 10.10.0.20"}).json()
    assert second["status"] == "solved"

def test_disallows_arbitrary_commands():
    session = client.post("/api/sessions?lesson_id=dns-mystery").json()
    result = client.post(f"/api/sessions/{session['id']}/command", json={"command":"rm -rf /"}).json()
    assert "not available" in result["output"]

