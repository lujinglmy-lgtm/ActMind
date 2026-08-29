from fastapi.testclient import TestClient
import json

from actmind.main import app


def test_login_session_and_stream() -> None:
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "demo", "password": "demo123456"},
        )
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created = client.post("/api/v1/sessions", json={"title": "测试"}, headers=headers)
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]

        with client.stream(
            "POST",
            f"/api/v1/sessions/{session_id}/messages/stream",
            json={"content": "布洛芬有哪些禁忌"},
            headers={**headers, "Accept": "text/event-stream"},
        ) as response:
            body = "".join(response.iter_text())
        assert response.status_code == 200
        assert "event: route" in body
        assert "medicine_agent" in body
        assert "event: complete" in body

        detail = client.get(f"/api/v1/sessions/{session_id}", headers=headers)
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 2


def test_three_primary_scenarios_route_to_expected_agents() -> None:
    cases = [
        ("你好", "general_agent"),
        ("布洛芬有哪些禁忌", "medicine_agent"),
        ("帮我查询物流", "order_agent"),
    ]
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "demo", "password": "demo123456"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        for query, expected_agent in cases:
            created = client.post("/api/v1/sessions", json={}, headers=headers)
            session_id = created.json()["id"]
            with client.stream(
                "POST",
                f"/api/v1/sessions/{session_id}/messages/stream",
                json={"content": query},
                headers={**headers, "Accept": "text/event-stream"},
            ) as response:
                body = "".join(response.iter_text())
            assert expected_agent in body


def test_session_can_be_renamed_and_deleted() -> None:
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "demo", "password": "demo123456"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        created = client.post("/api/v1/sessions", json={}, headers=headers)
        session_id = created.json()["id"]

        renamed = client.patch(
            f"/api/v1/sessions/{session_id}",
            json={"title": "退款问题"},
            headers=headers,
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "退款问题"

        deleted = client.delete(f"/api/v1/sessions/{session_id}", headers=headers)
        assert deleted.status_code == 204
        missing = client.get(f"/api/v1/sessions/{session_id}", headers=headers)
        assert missing.status_code == 404


def test_multi_step_order_query_runs_tools_and_persists_trace() -> None:
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "demo", "password": "demo123456"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        created = client.post("/api/v1/sessions", json={}, headers=headers)
        session_id = created.json()["id"]
        with client.stream(
            "POST",
            f"/api/v1/sessions/{session_id}/messages/stream",
            json={"content": "订单 AM20260001 现在是什么状态，快递到哪里了？"},
            headers={**headers, "Accept": "text/event-stream"},
        ) as response:
            body = "".join(response.iter_text())

        assert response.status_code == 200
        assert body.count("event: agent_status") >= 4
        assert "get_order_detail" in body
        assert "get_logistics" in body
        assert "上海转运中心" in body
        start_data = next(
            line.removeprefix("data: ")
            for block in body.split("\n\n")
            if block.startswith("event: start")
            for line in block.splitlines()
            if line.startswith("data: ")
        )
        trace_id = json.loads(start_data)["trace_id"]

        steps = client.get(
            f"/api/v1/sessions/{session_id}/traces/{trace_id}/steps",
            headers=headers,
        )
        assert steps.status_code == 200
        observed = [
            row["tool_name"] for row in steps.json() if row["state"] == "OBSERVE"
        ]
    assert observed == ["get_order_detail", "get_logistics"]
