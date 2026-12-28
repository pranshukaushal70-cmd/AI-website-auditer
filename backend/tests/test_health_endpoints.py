from conftest import local_test_client

from brand_platform.config import Settings
from brand_platform.main import create_app


def test_liveness_and_readiness_reflect_scheduler_state(tmp_path):
    app = create_app(Settings(data_dir=tmp_path))
    with local_test_client(app) as client:
        assert client.get("/api/live").json() == {"status": "alive"}
        ready = client.get("/api/ready")
        assert ready.status_code == 200
        assert ready.json()["schema_version"] >= 9
        app.state.monitor.stop()
        assert client.get("/api/ready").status_code == 503
