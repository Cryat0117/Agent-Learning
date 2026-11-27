import time
import uuid
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(title="W7 FastAPI Practice", version="1.0.0")

DEMO_API_KEY = "w7-secret-key"

def verify_api_key(x_api_key: str | None = Header(default=None, description="接口访问密钥")):
    if x_api_key != DEMO_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效或缺失 X-API-Key"
        )
    return x_api_key

class AgentBusyError(Exception):
    def __init__(self, reason: str):
        self.reason = reason

@app.exception_handler(AgentBusyError)
async def agent_busy_handler(request: Request, exc: AgentBusyError):
    rep_id = getattr(request.state, "request_id", "unknown")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": "AgentBusy", "detail": exc.reason, "request_id": rep_id}
    )

@app.middleware("http")
async def add_request_id_and_timing(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:8]
    request.state.request_id = req_id
    start = time.perf_counter()

    response = await call_next(request)

    cost_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Process-Time-Ms"] = str(cost_ms)
    return response

@app.get("/ping")
async def ping():
    return {"status": "ok"}

@app.get("/sessions/{session_id}/messages")
def list_messages(
    session_id: int = Path(..., ge=1, le=9999, description="会话 ID，范围 1-9999"),
    limit: int = Query(default=10, gt=0, le=50, description="返回消息的最大数量，范围 1-50"),
    keyword: str | None = Query(default=None, min_length=1, max_length=20, description="搜索关键字，长度 1-20"),
):
    return {
        "session_id": session_id,
        "limit": limit,
        "keyword": keyword,
        "items": [f"msg-{i}" for i in range(1, min(limit, 3) + 1)],
    }

class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=200, description="聊天请求的提示语，长度 1-200")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="采样温度，范围 0.0-2.0")
    session_id: str = Field(default="default", min_length=1, max_length=32, description="会话 ID，范围 1-32")

class ChatResponse(BaseModel):
    session_id: str
    reply: str

@app.post(
        "/chat", 
          response_model=ChatResponse, 
          status_code=status.HTTP_201_CREATED,
          dependencies=[Depends(verify_api_key)]
          )
def mock_chat(rep: ChatRequest):
    if "overload" in rep.prompt:
        raise AgentBusyError("模型网关限流中，请稍后重试")
    return {
        "session_id": rep.session_id,
        "reply": f"[temp={rep.temperature}] 收到指令: {rep.prompt}",
        "internal_cost_yuan": 0.012,
        "debug_secret": "do-not-leak"
    }