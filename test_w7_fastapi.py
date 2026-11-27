from fastapi.testclient import TestClient
from w7_fastapi_practice import app

client = TestClient(app)


def test_ping_stays_public():
    # 不带密钥也能访问 /ping，且中间件照样写回耗时与请求 ID
    resp = client.get("/ping")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert "X-Request-ID" in resp.headers


def test_chat_requires_valid_api_key():
    # 不带 X-API-Key 必须被 Depends 拦成 401
    resp = client.post("/chat", json={"prompt": "hello"})
    assert resp.status_code == 401


def test_chat_success_and_filters_internal_fields():
    # 带对密钥 -> 返回 201 且敏感内部字段被 response_model 剥离
    resp = client.post(
        "/chat",
        json={"prompt": "hello", "session_id": "s1"},
        headers={"X-API-Key": "w7-secret-key"},
    )
    assert resp.status_code == 201
    assert resp.json() == {
        "session_id": "s1",
        "reply": "[temp=0.7] 收到指令: hello",
    }


def test_chat_overload_triggers_global_handler():
    # 带对密钥 + 触发过载 -> 被全局异常处理器转成 503，且 trace ID 前后对得上
    resp = client.post(
        "/chat",
        json={"prompt": "test overload"},
        headers={"X-API-Key": "w7-secret-key", "X-Request-ID": "trace-42"},
    )
    assert resp.status_code == 503
    assert resp.json()["error"] == "AgentBusy"
    assert resp.json()["request_id"] == "trace-42"
    assert resp.headers["X-Request-ID"] == "trace-42"