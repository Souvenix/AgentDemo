"""Web server for OpenCode Agent."""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .main import create_agent, get_model_config, get_provider, get_runtime, load_env


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=20000)
    session_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    session_id: str
    response: str
    runtime: str
    provider: str
    model: str


class ConfigRequest(BaseModel):
    session_id: str | None = Field(default=None, max_length=128)
    runtime: str | None = None
    provider: str | None = None
    model: str | None = None
    base_url: str | None = None


class ConfigResponse(BaseModel):
    session_id: str
    runtime: str
    provider: str
    model: str
    base_url: str | None
    runtimes: list[str]
    providers: list[str]
    provider_models: dict[str, list[str]]


class AgentSessionManager:
    """Keep one agent instance per session for contextual conversation."""

    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}
        self._lock = Lock()

        self.default_runtime = "legacy"
        self.default_provider = "glm"
        self.default_model = "glm-4-flash"
        self.default_base_url: str | None = None

        self.provider_models: dict[str, list[str]] = {
            "glm": ["glm-4-flash", "glm-4.7-flash"],
            "openrouter": [
                "anthropic/claude-3-haiku",
                "anthropic/claude-3.5-sonnet",
                "openai/gpt-4o-mini",
            ],
            "openai": ["gpt-4", "gpt-4o", "gpt-4o-mini"],
        }
        self.provider_base_urls: dict[str, str | None] = {
            "glm": "https://open.bigmodel.cn/api/paas/v4",
            "openrouter": "https://openrouter.ai/api/v1",
            "openai": "https://api.openai.com/v1",
        }

        self.api_keys: dict[str, str] = {}

    def configure(self):
        load_env()
        self.default_provider = get_provider()
        self.default_runtime = get_runtime()
        self.default_model, self.default_base_url = get_model_config(self.default_provider)

        glm_model = os.getenv("GLM_MODEL", "glm-4-flash")
        openrouter_model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3-haiku")
        openai_model = os.getenv("OPENAI_MODEL", "gpt-4")

        self.provider_models["glm"] = list(dict.fromkeys([glm_model, *self.provider_models["glm"]]))
        self.provider_models["openrouter"] = list(
            dict.fromkeys([openrouter_model, *self.provider_models["openrouter"]])
        )
        self.provider_models["openai"] = list(dict.fromkeys([openai_model, *self.provider_models["openai"]]))

        self.api_keys = {
            "glm": os.getenv("GLM_API_KEY", ""),
            "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
            "openai": os.getenv("OPENAI_API_KEY", ""),
        }

    def _resolve_config(
        self,
        runtime: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> dict[str, Any]:
        runtimes = {"legacy", "langchain"}
        providers = {"glm", "openrouter", "openai"}

        resolved_runtime = (runtime or self.default_runtime).lower().strip()
        if resolved_runtime not in runtimes:
            raise ValueError(f"invalid runtime: {resolved_runtime}")

        resolved_provider = (provider or self.default_provider).lower().strip()
        if resolved_provider not in providers:
            raise ValueError(f"invalid provider: {resolved_provider}")

        if model and model.strip():
            resolved_model = model.strip()
        else:
            resolved_model = self.provider_models.get(resolved_provider, [self.default_model])[0]

        resolved_base_url = base_url if base_url is not None else self.provider_base_urls.get(resolved_provider)

        return {
            "runtime": resolved_runtime,
            "provider": resolved_provider,
            "model": resolved_model,
            "base_url": resolved_base_url,
        }

    def _create_agent_for_config(self, config: dict[str, Any]):
        api_key = self.api_keys.get(config["provider"], "")
        if not api_key:
            raise RuntimeError(f"missing API key for provider: {config['provider']}")

        return create_agent(
            runtime=config["runtime"],
            provider=config["provider"],
            api_key=api_key,
            model=config["model"],
            base_url=config["base_url"],
        )

    def _default_config(self) -> dict[str, Any]:
        return self._resolve_config(
            runtime=self.default_runtime,
            provider=self.default_provider,
            model=self.default_model,
            base_url=self.default_base_url,
        )

    def get_or_create(self, session_id: str, override: dict[str, Any] | None = None):
        with self._lock:
            target_config = override or self._default_config()
            entry = self._sessions.get(session_id)

            if entry and entry["config"] == target_config:
                return entry["agent"], entry["config"]

            if entry:
                try:
                    entry["agent"].close()
                except Exception:
                    pass

            agent = self._create_agent_for_config(target_config)
            self._sessions[session_id] = {"agent": agent, "config": target_config}
            return agent, target_config

    def set_config(self, session_id: str, runtime=None, provider=None, model=None, base_url=None):
        override = self._resolve_config(runtime=runtime, provider=provider, model=model, base_url=base_url)
        _, config = self.get_or_create(session_id, override=override)
        return config

    def get_config(self, session_id: str | None = None):
        with self._lock:
            if session_id and session_id in self._sessions:
                return self._sessions[session_id]["config"]
            return self._default_config()

    def close_all(self):
        with self._lock:
            for entry in self._sessions.values():
                try:
                    entry["agent"].close()
                except Exception:
                    pass
            self._sessions.clear()


class WebCLI:
    """Bridge Agent CLI callbacks into async stream events."""

    def __init__(self, loop: asyncio.AbstractEventLoop, queue: asyncio.Queue[dict[str, Any]]):
        self._loop = loop
        self._queue = queue

    def _emit(self, event_type: str, payload: dict[str, Any]):
        event = {"type": event_type, **payload}
        self._loop.call_soon_threadsafe(self._queue.put_nowait, event)

    def print_user_input(self, text: str):
        self._emit("user_echo", {"text": text})

    def print_think(self, text: str):
        self._emit("think", {"text": text})

    def print_action(self, tool_name: str, params: dict, result: str | None = None):
        self._emit("action", {"tool": tool_name, "params": params, "result": result})

    def print_response(self, text: str):
        self._emit("response", {"text": text})

    def print_final(self, text: str):
        self._emit("final", {"text": text})

    def print_error(self, text: str):
        self._emit("error", {"message": text})


def to_sse(event: dict[str, Any]) -> bytes:
    data = json.dumps(event, ensure_ascii=False)
    return f"data: {data}\n\n".encode("utf-8")


manager = AgentSessionManager()
ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"

app = FastAPI(title="OpenCode Agent Web", version="1.2.0")
app.mount("/assets", StaticFiles(directory=str(WEB_DIR)), name="assets")


@app.on_event("startup")
def _on_startup():
    manager.configure()


@app.on_event("shutdown")
def _on_shutdown():
    manager.close_all()


@app.get("/")
def index():
    return FileResponse(str(WEB_DIR / "index.html"))


@app.get("/api/health")
def health():
    cfg = manager.get_config(None)
    return {
        "status": "ok",
        "runtime": cfg["runtime"],
        "provider": cfg["provider"],
        "model": cfg["model"],
    }


@app.get("/api/config", response_model=ConfigResponse)
def get_config(session_id: str | None = None):
    sid = session_id or str(uuid.uuid4())
    cfg = manager.get_config(session_id)
    return ConfigResponse(
        session_id=sid,
        runtime=cfg["runtime"],
        provider=cfg["provider"],
        model=cfg["model"],
        base_url=cfg["base_url"],
        runtimes=["legacy", "langchain"],
        providers=["glm", "openrouter", "openai"],
        provider_models=manager.provider_models,
    )


@app.post("/api/config", response_model=ConfigResponse)
def set_config(payload: ConfigRequest):
    sid = payload.session_id or str(uuid.uuid4())
    try:
        cfg = manager.set_config(
            sid,
            runtime=payload.runtime,
            provider=payload.provider,
            model=payload.model,
            base_url=payload.base_url,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid config: {exc}") from exc

    return ConfigResponse(
        session_id=sid,
        runtime=cfg["runtime"],
        provider=cfg["provider"],
        model=cfg["model"],
        base_url=cfg["base_url"],
        runtimes=["legacy", "langchain"],
        providers=["glm", "openrouter", "openai"],
        provider_models=manager.provider_models,
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is empty")

    session_id = payload.session_id or str(uuid.uuid4())
    try:
        agent, cfg = manager.get_or_create(session_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent init error: {exc}") from exc

    try:
        result = await asyncio.to_thread(agent.run, message, None)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}") from exc

    return ChatResponse(
        session_id=session_id,
        response=result,
        runtime=cfg["runtime"],
        provider=cfg["provider"],
        model=cfg["model"],
    )


@app.post("/api/chat/stream")
async def chat_stream(payload: ChatRequest):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is empty")

    session_id = payload.session_id or str(uuid.uuid4())
    try:
        agent, cfg = manager.get_or_create(session_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent init error: {exc}") from exc

    async def event_generator():
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        loop = asyncio.get_running_loop()
        cli = WebCLI(loop, queue)

        def worker():
            try:
                result = agent.run(message, cli=cli)
                cli.print_final(result)
            except Exception as exc:
                cli.print_error(f"Agent error: {exc}")
            finally:
                cli._emit("done", {})

        task = asyncio.create_task(asyncio.to_thread(worker))

        yield to_sse(
            {
                "type": "meta",
                "session_id": session_id,
                "runtime": cfg["runtime"],
                "provider": cfg["provider"],
                "model": cfg["model"],
            }
        )

        try:
            while True:
                event = await queue.get()
                yield to_sse(event)
                if event.get("type") == "done":
                    break
        finally:
            await task

    return StreamingResponse(event_generator(), media_type="text/event-stream")


def main():
    import uvicorn

    host = os.getenv("WEB_HOST", "127.0.0.1")
    port = int(os.getenv("WEB_PORT", "8000"))
    uvicorn.run("src.web_server:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
