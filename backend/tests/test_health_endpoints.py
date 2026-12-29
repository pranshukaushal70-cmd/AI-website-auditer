from conftest import local_test_client

from brand_platform.config import Settings
from brand_platform.db import Database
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


def test_durable_readiness_requires_both_external_services(tmp_path):
    settings = Settings(data_dir=tmp_path, job_mode="durable")
    seed = Database(settings.db_path)
    seed.create_audit("1" * 32, "https://old.example/", "old.example", 1, "test")
    seed.enqueue_audit("2" * 32, "https://new.example/", "new.example", 1, "test", False,
                       None, None, 10, 2)
    app = create_app(settings)
    with local_test_client(app) as client:
        assert app.state.db.get_audit("1" * 32)["status"] == "interrupted"
        assert app.state.db.get_audit("2" * 32)["status"] == "queued"
        assert client.get("/api/live").status_code == 200
        assert client.get("/api/ready").status_code == 503
        app.state.db.touch_service("worker", "test-worker")
        assert client.get("/api/ready").status_code == 503
        app.state.db.touch_service("scheduler", "test-scheduler")
        assert client.get("/api/ready").status_code == 200
