import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.main import create_app  # noqa: E402


def test_health_endpoint_in_simulation_mode():
    app = create_app(simulation_override=True)
    with TestClient(app) as client:
        # Allow simulation thread to emit at least one frame
        time.sleep(0.25)
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["simulation_active"] is True
        assert body["camera_available"] is True
        assert body["status"] == ("ok" if body["model_available"] else "degraded")
        assert isinstance(body["model_available"], bool)
        assert isinstance(body["model_status"], str)

        # Latest still-image endpoint returns valid JPEG with no-store caching
        img_res = client.get("/api/video/latest")
        assert img_res.status_code == 200
        assert img_res.headers["content-type"] == "image/jpeg"
        assert "no-store" in img_res.headers.get("cache-control", "")
        assert img_res.content[:2] == b"\xff\xd8"
