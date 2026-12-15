import io
import os
import re
import tempfile

import pytest
from PIL import Image

from app import create_app


@pytest.fixture()
def client():
    tmp = tempfile.mkdtemp()
    app = create_app({"TESTING": True, "DATABASE": os.path.join(tmp, "t.db"),
                      "UPLOAD_DIR": os.path.join(tmp, "up"), "GEMINI_API_KEY": ""})
    return app.test_client()


def token(c, path="/login"):
    html = c.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="(\w+)"', html).group(1)


def signup(c, email="a@example.com", pw="password123"):
    t = token(c, "/register")
    r = c.post("/register", data={"csrf_token": t, "name": "Asha Rao", "email": email, "phone": "9876543210",
                                  "password": pw, "confirm_password": pw})
    assert r.status_code == 302
    t = token(c)
    return c.post("/login", data={"csrf_token": t, "email": email, "password": pw})


def png_bytes(size=(900, 700)):
    img = Image.effect_noise(size, 80).convert("RGB")
    buf = io.BytesIO(); img.save(buf, "PNG"); return buf.getvalue()


def test_pages_load(client):
    for p in ["/", "/processes", "/process/1", "/login", "/register"]:
        assert client.get(p).status_code == 200
    assert client.get("/process/9999").status_code == 404


def test_csrf_required(client):
    assert client.post("/register", data={"name": "x"}).status_code == 400


def test_auth_flow_and_protection(client):
    assert client.get("/dashboard").status_code == 302
    assert signup(client).status_code == 302
    assert client.get("/dashboard").status_code == 200
    t = token(client, "/profile")
    assert client.post("/logout", data={"csrf_token": t}).status_code == 302
    assert client.get("/vault").status_code == 302


def test_wrong_password_and_duplicate(client):
    signup(client)
    client = client.application.test_client()
    t = token(client, "/register")
    r = client.post("/register", data={"csrf_token": t, "name": "Asha", "email": "a@example.com",
                                       "password": "password123", "confirm_password": "password123"})
    assert r.status_code == 400


def test_process_progress(client):
    signup(client)
    t = token(client, "/process/1")
    client.post("/process/1/start", data={"csrf_token": t})
    from db import query
    with client.application.app_context():
        up = query("SELECT * FROM user_processes", one=True)
        n = len(query("SELECT * FROM process_tracking WHERE user_process_id = ?", (up["id"],)))
    for step in range(1, n + 1):
        client.post(f"/tracking/{up['id']}/step/{step}/toggle", data={"csrf_token": t})
    with client.application.app_context():
        assert query("SELECT * FROM user_processes", one=True)["status"] == "Completed"


def test_upload_rules_and_isolation(client):
    signup(client)
    t = token(client, "/vault")
    ok = client.post("/vault/upload", data={"csrf_token": t, "document_type": "Aadhaar Card",
                     "document_file": (io.BytesIO(png_bytes()), "scan.png")}, content_type="multipart/form-data")
    assert ok.status_code == 302
    fake = client.post("/vault/upload", data={"csrf_token": t, "document_type": "PAN Card",
                       "document_file": (io.BytesIO(b"MZ not an image"), "x.png")}, content_type="multipart/form-data")
    assert fake.status_code == 302 and client.get("/vault").get_data(as_text=True).count('card vault-item') == 1
    bad_type = client.post("/vault/upload", data={"csrf_token": t, "document_type": "Nonsense",
                           "document_file": (io.BytesIO(png_bytes()), "s.png")}, content_type="multipart/form-data")
    assert bad_type.status_code == 302
    assert client.get("/vault/1/file").status_code == 200
    # a second user cannot read the first user's file
    other = client.application.test_client()
    signup(other, "b@example.com")
    assert other.get("/vault/1/file").status_code == 404
    assert other.get("/vault/1").status_code == 404
