from __future__ import annotations

import json
import logging
import os
import asyncio
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Literal

from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.concurrency import run_in_threadpool

from app.assets import ASSET_MANIFEST_PATH, MESH_MAP_PATH, verify_model_asset
from app.assistant import InvalidGeneration, validate_generation
from app.chat.intents import ChatIntent
from app.chat.orchestrator import (
    answer_clarification,
    answer_early,
    classify_turn,
    generate_answer,
    generate_answer_async,
    public_snapshot,
    retrieve_evidence,
)
from app.chat.store import (
    ChatSessionConflict,
    ChatSessionNotFound,
    ChatSessionStore,
    PersistentChatSessionStore,
    ChatVersionConflict,
)
from app.content import ContentCatalog
from app.course_manifest import load_course_manifest
from app.contracts import (
    CanonicalId,
    CatalogListData,
    ChatCancelRequest,
    ChatSessionCancelResult,
    ChatSessionDeleted,
    ChatSessionListData,
    ChatSessionResponse,
    ChatTurnRequest,
    CreateChatSessionRequest,
    EntityData,
    EntityKind,
    ErrorBody,
    ErrorCode,
    ExplainRequest,
    ExplainResult,
    EvidenceListData,
    FailureEnvelope,
    GraphPathData,
    GraphStatsData,
    GraphViewData,
    HandoutData,
    HealthData,
    MeshEducationData,
    MechanismData,
    MechanismListData,
    Meta,
    PresentationTopicData,
    PublicSource,
    RetrievalRequest,
    RenameChatSessionRequest,
    SceneData,
    SuccessEnvelope,
    SymptomAssociationData,
    SymptomListData,
    SourceListData,
    TopicListData,
    VisualManifestData,
)
from app.graph import GraphRepository, Neo4jError, load_graph_version, load_seed_data
from app.provider import OpenAICompatibleProvider, ProviderError
from app.retrieval import IndexUnavailable, RetrievalService
from app.safety import SafetyIntent, classify_question, contains_sensitive_chat_input, redact_direct_identifiers

API_PREFIX = "/api/v1"
SCHEMA_VERSION = "1.3.0"
def _course_preview() -> bool:
    return os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() == "true"


def _optional_service_status(name: str) -> str:
    enabled = os.getenv(name, "false").strip().casefold() in {"1", "true", "yes", "on"}
    return "unavailable" if enabled else "disabled"


logger = logging.getLogger("cardioatlas.api")


class ServiceFailure(Exception):
    def __init__(self, status_code: int, code: ErrorCode, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message


@asynccontextmanager
async def lifespan(application: FastAPI):
    repository = GraphRepository.from_env()
    application.state.graph_repository = None
    application.state.graph_status = "not_configured"
    application.state.retrieval_service = None
    application.state.retrieval_status = "unavailable"
    application.state.vector_search_status = "not_configured"
    application.state.vector_backend = "none"
    application.state.vector_fallback_reason = None
    application.state.llm_provider = OpenAICompatibleProvider.from_env()
    chat_db = os.getenv("CHAT_DATABASE_PATH", "").strip() or str(Path(__file__).resolve().parents[2] / "data/chat/cardioatlas-chat.sqlite3")
    application.state.chat_session_store = PersistentChatSessionStore(chat_db)
    if repository is not None:
        try:
            repository.verify()
            application.state.graph_repository = repository
            application.state.graph_status = "ok"
        except (Neo4jError, OSError, TimeoutError):
            repository.close()
            application.state.graph_status = "unavailable"
            logger.warning("Neo4j connectivity check failed; graph APIs are unavailable")
    try:
        application.state.retrieval_service = RetrievalService.from_project_root(
            Path(__file__).resolve().parents[2]
        )
        application.state.retrieval_status = (
            "ready" if application.state.retrieval_service.approved_chunk_count else "empty"
        )
        application.state.vector_search_status = application.state.retrieval_service.vector_search_status
        application.state.vector_backend = application.state.retrieval_service.vector_backend
        application.state.vector_fallback_reason = application.state.retrieval_service.vector_fallback_reason
    except (IndexUnavailable, OSError, ValueError):
        logger.warning("Approved-content retrieval index is unavailable")
    try:
        yield
    finally:
        if application.state.graph_repository is not None:
            application.state.graph_repository.close()
        application.state.chat_session_store.close()

app = FastAPI(
    title="CardioAtlas API",
    version=SCHEMA_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=f"{API_PREFIX}/openapi.json",
    lifespan=lifespan,
)
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://127.0.0.1:5174").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Request-ID", "X-Chat-Client"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


def _failure(request: Request, status_code: int, code: ErrorCode, message: str) -> JSONResponse:
    envelope = FailureEnvelope(
        error=ErrorBody(code=code, message=message),
        meta=Meta(request_id=request.state.request_id, schema_version=SCHEMA_VERSION),
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump(mode="json"))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return _failure(request, 422, ErrorCode.INVALID_INPUT, "请求字段不符合接口契约")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
        return _failure(request, 404, ErrorCode.NOT_FOUND, "接口或资源不存在")
    return _failure(request, exc.status_code, ErrorCode.INTERNAL_ERROR, "服务暂时不可用")


@app.exception_handler(ServiceFailure)
async def service_error(request: Request, exc: ServiceFailure) -> JSONResponse:
    return _failure(request, exc.status_code, exc.code, exc.message)


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception) -> JSONResponse:
    return _failure(request, 500, ErrorCode.INTERNAL_ERROR, "服务暂时不可用")


def _asset_version() -> str:
    try:
        payload = json.loads(ASSET_MANIFEST_PATH.read_text(encoding="utf-8"))
        return payload["asset"]["assetVersion"]
    except (OSError, KeyError, json.JSONDecodeError):
        return "unverified"


def _health_data(request: Request) -> HealthData:
    try:
        verify_model_asset()
        asset_state = "verified"
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        asset_state = "unverified"

    graph_status = getattr(request.app.state, "graph_status", "not_configured")
    try:
        if _course_preview():
            load_course_manifest()
        seed_data = load_seed_data()
        pending_review = any(
            item.reviewStatus.value != "approved"
            for collection in ("sources", "statements", "entities", "relations")
            for item in seed_data[collection]
        )
        content_status = "course_demo" if _course_preview() else ("awaiting_review" if pending_review else "loaded")
        graph_version = seed_data["graphVersion"]
    except (OSError, ValueError):
        content_status = "invalid"
        graph_version = "unavailable"

    fully_ready = graph_status == "ok" and content_status in {"loaded", "course_demo"} and asset_state == "verified"
    return HealthData(
        status="ok" if fully_ready else "degraded",
        services={
            "api": "ok",
            "graph": graph_status,
            "content": content_status,
            "visual_asset": asset_state,
            "retrieval": getattr(request.app.state, "retrieval_status", "unavailable"),
            "vector_search": getattr(request.app.state, "vector_search_status", "not_configured"),
            "vector_backend": getattr(request.app.state, "vector_backend", "none"),
            "vector_fallback": getattr(request.app.state, "vector_fallback_reason", None) or "",
            "llm": getattr(getattr(request.app.state, "llm_provider", None), "status", "disabled"),
            "chat_sessions": "persistent" if isinstance(getattr(request.app.state, "chat_session_store", None), PersistentChatSessionStore) else "ephemeral",
            "web_retrieval": _optional_service_status("WEB_RETRIEVAL_ENABLED"),
            "rerank": _optional_service_status("RERANK_ENABLED"),
        },
        versions={
            "schemaVersion": SCHEMA_VERSION,
            "assetVersion": _asset_version(),
            "graphVersion": graph_version,
        },
    )


@app.get(
    f"{API_PREFIX}/health",
    response_model=SuccessEnvelope[HealthData],
    operation_id="getHealth",
    responses={503: {"model": FailureEnvelope}},
)
async def get_health(request: Request) -> SuccessEnvelope[HealthData]:
    return SuccessEnvelope(
        data=_health_data(request),
        meta=Meta(request_id=request.state.request_id, schema_version=SCHEMA_VERSION),
    )


def _graph_repository(request: Request) -> GraphRepository:
    repository = getattr(request.app.state, "graph_repository", None)
    if repository is None:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用")
    return repository


def _graph_call(request: Request, action: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    repository = _graph_repository(request)
    try:
        return action(repository, *args, **kwargs)
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc


def _retrieval_service(request: Request) -> RetrievalService:
    service = getattr(request.app.state, "retrieval_service", None)
    if service is None:
        raise ServiceFailure(503, ErrorCode.INDEX_UNAVAILABLE, "教学知识检索暂不可用")
    return service


def _success(request: Request, data: Any) -> SuccessEnvelope[Any]:
    return SuccessEnvelope(
        data=data,
        meta=Meta(request_id=request.state.request_id, schema_version=SCHEMA_VERSION),
    )


_CHAT_CLIENT_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


def _chat_client_id(value: str | None) -> str:
    if value is None or not _CHAT_CLIENT_PATTERN.fullmatch(value):
        raise ServiceFailure(400, ErrorCode.INVALID_INPUT, "对话客户端凭据无效")
    return value


def _chat_store(request: Request) -> ChatSessionStore:
    store = getattr(request.app.state, "chat_session_store", None)
    if store is None:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "对话服务暂不可用")
    return store


def _chat_store_error(exc: ChatSessionNotFound | ChatSessionConflict | ChatVersionConflict) -> ServiceFailure:
    if isinstance(exc, ChatSessionNotFound):
        return ServiceFailure(404, ErrorCode.NOT_FOUND, "对话不存在或当前客户端无权访问")
    return ServiceFailure(409, ErrorCode.CONFLICT, "对话状态已变化，请刷新后重试")


def _sse(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"


def _chat_timeout_seconds() -> float:
    try:
        return min(max(float(os.getenv("CHAT_STREAM_TIMEOUT_SECONDS", "30")), 5.0), 90.0)
    except ValueError:
        return 30.0


async def _run_chat_work(
    request: Request,
    active_turn: Any,
    action: Callable[..., Any],
    *args: Any,
) -> tuple[Any | None, str | None]:
    task = asyncio.create_task(run_in_threadpool(action, *args))
    deadline = asyncio.get_running_loop().time() + _chat_timeout_seconds()

    def consume_exception(done: asyncio.Task[Any]) -> None:
        try:
            done.exception()
        except (asyncio.CancelledError, Exception):
            pass

    while not task.done():
        if active_turn.cancel_requested.is_set() or await request.is_disconnected():
            active_turn.cancel_requested.set()
            task.add_done_callback(consume_exception)
            return None, "cancelled"
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            task.add_done_callback(consume_exception)
            return None, "timeout"
        await asyncio.wait({task}, timeout=min(0.1, remaining))
    return task.result(), None


async def _run_chat_async_work(
    request: Request,
    active_turn: Any,
    action: Callable[..., Any],
    *args: Any,
) -> tuple[Any | None, str | None]:
    task = asyncio.create_task(action(*args))
    deadline = asyncio.get_running_loop().time() + _chat_timeout_seconds()
    while not task.done():
        if active_turn.cancel_requested.is_set() or await request.is_disconnected():
            task.cancel()
            try:
                await asyncio.wait_for(task, timeout=0.25)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
            return None, "cancelled"
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            task.cancel()
            try:
                await asyncio.wait_for(task, timeout=0.25)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
            return None, "timeout"
        await asyncio.wait({task}, timeout=min(0.1, remaining))
    return task.result(), None


def _cancelled_chat_result() -> dict[str, Any]:
    return {
        "status": "degraded",
        "answerMode": "none",
        "answer": "已停止生成。",
        "citations": [],
        "evidence": [],
        "queryMode": "unavailable",
        "indexVersion": "not-completed",
        "visualActions": [],
        "relatedEntityIds": [],
        "safetyNotice": "本轮回答已取消。",
        "subgraph": None,
    }


def _failed_chat_result(message: str) -> dict[str, Any]:
    return {
        "status": "degraded",
        "answerMode": "none",
        "answer": message,
        "citations": [],
        "evidence": [],
        "queryMode": "unavailable",
        "indexVersion": "unavailable",
        "visualActions": [],
        "relatedEntityIds": [],
        "safetyNotice": "未生成医学结论。",
        "subgraph": None,
    }


async def _stream_chat_turn(
    request: Request,
    store: ChatSessionStore,
    client_id: str,
    session_id: str,
    payload: ChatTurnRequest,
    turn: dict[str, Any],
):
    request_id = turn["requestId"]
    message_id = turn["userMessageId"]
    active_turn = turn["activeTurn"]
    seq = 0
    streamed_answer_parts: list[str] = []

    def event(name: str, **data: Any) -> str:
        nonlocal seq
        seq += 1
        return _sse(name, {"requestId": request_id, "seq": seq, **data})

    session = turn["session"]
    if turn["duplicate"]:
        yield event(
            "accepted",
            messageId=turn.get("assistantMessageId", message_id),
            userMessageId=message_id,
            version=session["version"],
        )
        if (
            (turn["assistantMessage"] is None or turn["assistantMessage"].get("status") == "pending")
            and active_turn is not None
        ):
            _, wait_status = await _run_chat_work(request, active_turn, active_turn.finished.wait, _chat_timeout_seconds())
            if wait_status is not None:
                yield event("error", message="本轮消息仍在处理中，请刷新会话状态。")
                return
            try:
                latest = store.get(client_id, session_id)
            except ChatSessionNotFound:
                yield event("error", message="对话已过期，请新建对话。")
                return
            user_index = next((index for index, item in enumerate(latest["messages"]) if item["id"] == message_id), -1)
            assistant = latest["messages"][user_index + 1] if 0 <= user_index < len(latest["messages"]) - 1 else None
        else:
            assistant = turn["assistantMessage"]
        if assistant is None:
            yield event("error", message="没有找到可恢复的回答，请重新发送问题。")
            return
        if assistant.get("snapshot"):
            yield event("evidence", snapshot=assistant["snapshot"])
        assistant_content = assistant.get("content", "")
        if assistant_content:
            yield event("delta", text=assistant_content)
        yield event("done", status=assistant["status"], answerMode=(assistant.get("snapshot") or {}).get("answerMode", "none"), version=store.get(client_id, session_id)["version"], message=assistant)
        return

    yield event(
        "accepted",
        messageId=turn.get("assistantMessageId", message_id),
        userMessageId=message_id,
        version=session["version"],
    )
    try:
        yield event("stage", stage="safety_check")
        prior_messages = session["messages"][:-1]
        classification = classify_turn(payload.content, prior_messages)
        store.update_user_intent(client_id, session_id, message_id, classification.intent.value)
        snapshot = answer_early(classification)
        if turn.get("protectedInput") and classification.intent == ChatIntent.URGENT:
            snapshot = answer_early(classification)
        provider = getattr(request.app.state, "llm_provider", None)

        if (
            snapshot is None
            and classification.intent == ChatIntent.SYMPTOM_INFORMATION
            and classification.needs_clarification
        ):
            yield event("stage", stage="clarifying")
            clarification_queue: asyncio.Queue[str] = asyncio.Queue()

            async def queue_clarification_delta(text: str) -> None:
                await clarification_queue.put(text)

            clarification_task = asyncio.create_task(
                _run_chat_async_work(
                    request,
                    active_turn,
                    answer_clarification,
                    classification,
                    payload.content,
                    provider,
                    queue_clarification_delta,
                )
            )
            try:
                while not clarification_task.done() or not clarification_queue.empty():
                    try:
                        text = await asyncio.wait_for(clarification_queue.get(), timeout=0.05)
                    except asyncio.TimeoutError:
                        continue
                    streamed_answer_parts.append(text)
                    yield event("delta", text=text)
                clarification, failure = await clarification_task
            finally:
                if not clarification_task.done():
                    active_turn.cancel_requested.set()
            if failure == "cancelled":
                snapshot = _cancelled_chat_result()
                completed = store.complete_turn(
                    client_id, session_id, request_id, snapshot["answer"], classification.intent.value,
                    snapshot, status="cancelled",
                )
                if completed:
                    yield event("done", status="cancelled", answerMode="none", version=completed["session"]["version"], message=completed["message"])
                return
            if failure == "timeout" or clarification is None:
                snapshot = _failed_chat_result("追问生成超时，系统没有生成医学结论。请稍后重试。")
            else:
                snapshot = clarification

        if snapshot is None:
            yield event("stage", stage="rewriting")
            yield event("stage", stage="retrieving")
            retrieval_service = getattr(request.app.state, "retrieval_service", None)
            if retrieval_service is None:
                snapshot = _failed_chat_result("教学知识检索当前不可用；系统没有生成医学解释。")
                provider_question = payload.content
                personal = True
            else:
                retrieval_result, failure = await _run_chat_work(
                    request,
                    active_turn,
                    retrieve_evidence,
                    payload.content,
                    classification,
                    prior_messages,
                    retrieval_service,
                    getattr(request.app.state, "graph_repository", None),
                )
                if failure == "cancelled":
                    snapshot = _cancelled_chat_result()
                    completed = store.complete_turn(
                        client_id, session_id, request_id, snapshot["answer"], classification.intent.value,
                        snapshot, status="cancelled",
                    )
                    if completed:
                        yield event("done", status="cancelled", answerMode="none", version=completed["session"]["version"], message=completed["message"])
                    return
                if failure == "timeout":
                    snapshot = _failed_chat_result("本轮处理超时，系统没有生成医学解释。请稍后重试。")
                    provider_question = payload.content
                    personal = False
                elif retrieval_result is None:
                    snapshot = _failed_chat_result("本轮处理失败，系统没有生成医学解释。")
                    provider_question = payload.content
                    personal = False
                else:
                    snapshot, provider_question, personal = retrieval_result

            if (
                snapshot.get("evidence")
                and not personal
                and provider is not None
                and getattr(provider, "enabled", False)
            ):
                provider_stream = getattr(provider, "generate_stream_async", None)
                yield event("stage", stage="generating")
                if callable(provider_stream):
                    delta_queue: asyncio.Queue[str] = asyncio.Queue()

                    async def queue_verified_part(text: str) -> None:
                        await delta_queue.put(text)

                    generation_task = asyncio.create_task(
                        _run_chat_async_work(
                            request,
                            active_turn,
                            generate_answer_async,
                            snapshot,
                            provider_question,
                            provider,
                            queue_verified_part,
                        )
                    )
                    try:
                        while not generation_task.done() or not delta_queue.empty():
                            try:
                                text = await asyncio.wait_for(delta_queue.get(), timeout=0.05)
                            except asyncio.TimeoutError:
                                continue
                            streamed_answer_parts.append(text)
                            yield event("delta", text=text)
                        generated, failure = await generation_task
                    finally:
                        if not generation_task.done():
                            active_turn.cancel_requested.set()
                            # Let the work supervisor cancel and close the provider request.
                            await generation_task
                else:
                    generated, failure = await _run_chat_async_work(
                        request,
                        active_turn,
                        generate_answer_async,
                        snapshot,
                        provider_question,
                        provider,
                    )
                if failure == "cancelled":
                    snapshot = _cancelled_chat_result()
                    completed = store.complete_turn(
                        client_id, session_id, request_id, snapshot["answer"], classification.intent.value,
                        snapshot, status="cancelled",
                    )
                    if completed:
                        yield event("done", status="cancelled", answerMode="none", version=completed["session"]["version"], message=completed["message"])
                    return
                if failure == "timeout" or generated is None:
                    snapshot = _failed_chat_result("回答整理超时，系统没有生成新的医学结论；请稍后重试。")
                else:
                    snapshot = generated

        if active_turn.cancel_requested.is_set() or await request.is_disconnected():
            snapshot = _cancelled_chat_result()
            status = "cancelled"
        else:
            yield event("stage", stage="validating")
            snapshot = public_snapshot(snapshot)
            status = "completed"

        intent = classification.intent.value
        if payload.webMode and snapshot.get("answerMode") not in {"blocked", "none"}:
            notice = "在线检索当前不可用；本次回答仅使用本地教学资料。"
            current_notice = str(snapshot.get("safetyNotice", "")).strip()
            if notice not in current_notice:
                snapshot["safetyNotice"] = f"{current_notice} {notice}".strip()
        assistant_content = snapshot.get("answer", "本轮未生成回答。")
        completed = store.complete_turn(
            client_id, session_id, request_id, assistant_content, intent, snapshot, status=status,
        )
        if completed is None:
            yield event("error", message="对话已过期，请新建对话。")
            return
        snapshot = completed["message"]["snapshot"]
        yield event("evidence", snapshot=snapshot)
        answer_mode = (snapshot or {}).get("answerMode", "none")
        streamed_answer = "".join(streamed_answer_parts)
        if streamed_answer and streamed_answer != assistant_content:
            # Discard partial model text if final citation/metadata validation fails.
            yield event("reset")
            streamed_answer = ""
        if not streamed_answer and assistant_content:
            # Only provider-generated, individually validated answer parts stream live.
            # Fixed safety copy and stored excerpts are emitted as complete text.
            yield event("delta", text=assistant_content)
        yield event(
            "done",
            status=completed["message"]["status"],
            answerMode=(snapshot or {}).get("answerMode", "none"),
            version=completed["session"]["version"],
            message=completed["message"],
        )
    except asyncio.CancelledError:
        active_turn.cancel_requested.set()
        cancelled = _cancelled_chat_result()
        store.complete_turn(
            client_id,
            session_id,
            request_id,
            cancelled["answer"],
            "cancelled",
            cancelled,
            status="cancelled",
        )
        raise
    except Exception:
        logger.warning("chat turn failed request_id=%s", request_id)
        failed = _failed_chat_result("本轮处理失败，系统没有生成医学解释。请稍后重试。")
        completed = store.complete_turn(
            client_id, session_id, request_id, failed["answer"], "medical_education", failed, status="failed",
        )
        yield event("error", message=failed["answer"])
        if completed is None:
            return


@app.get(
    f"{API_PREFIX}/catalog/entities",
    response_model=SuccessEnvelope[CatalogListData],
    operation_id="listEntities",
    responses={422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def list_entities(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    kind: EntityKind | None = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
) -> SuccessEnvelope[CatalogListData]:
    data = _graph_call(request, lambda repo: repo.list_entities(q, kind, page, size))
    return _success(request, data)


@app.get(
    f"{API_PREFIX}/catalog/entities/{{entity_id}}",
    response_model=SuccessEnvelope[EntityData],
    operation_id="getEntity",
    responses={404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_entity(
    request: Request,
    entity_id: CanonicalId,
) -> SuccessEnvelope[EntityData]:
    repository = _graph_repository(request)
    try:
        data = repository.get_entity(entity_id)
        if data is None:
            status = repository.entity_review_status(entity_id)
            code = ErrorCode.CONTENT_NOT_APPROVED if status else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "该实体尚未发布或不存在")
        data["courseEducation"] = ContentCatalog(Path(__file__).resolve().parents[2]).encyclopedia_article(entity_id)
        return _success(request, data)
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc


@app.get(
    f"{API_PREFIX}/catalog/sources",
    response_model=SuccessEnvelope[SourceListData],
    operation_id="listSources",
    responses={422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def list_sources(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
) -> SuccessEnvelope[SourceListData]:
    return _success(request, _graph_call(request, lambda repo: {"items": repo.list_sources(q)}))


@app.get(
    f"{API_PREFIX}/catalog/sources/{{source_id}}",
    response_model=SuccessEnvelope[PublicSource],
    operation_id="getSource",
    responses={404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_source(
    request: Request,
    source_id: CanonicalId,
) -> SuccessEnvelope[PublicSource]:
    repository = _graph_repository(request)
    try:
        data = repository.get_source(source_id)
        if data is None:
            status = repository.source_review_status(source_id)
            code = ErrorCode.CONTENT_NOT_APPROVED if status else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "该来源尚未发布或不存在")
        return _success(request, data)
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc


@app.get(
    f"{API_PREFIX}/symptoms",
    response_model=SuccessEnvelope[SymptomListData],
    operation_id="listSymptoms",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def list_symptoms(request: Request) -> SuccessEnvelope[SymptomListData]:
    items = _graph_call(
        request,
        lambda repo: repo.list_entities(None, EntityKind.SYMPTOM, 1, 100)["items"],
    )
    return _success(
        request,
        {
            "items": items,
            "safetyNotice": "症状表现可能与多种情况相关；本页面仅供一般教育，不用于诊断。若急症正在发生，请联系当地急救服务。",
        },
    )


@app.get(
    f"{API_PREFIX}/symptoms/{{symptom_id}}/associations",
    response_model=SuccessEnvelope[SymptomAssociationData],
    operation_id="getSymptomAssociations",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_symptom_associations(
    request: Request,
    symptom_id: str,
    depth: int = Query(default=2, ge=1, le=2),
) -> SuccessEnvelope[SymptomAssociationData]:
    repository = _graph_repository(request)
    try:
        entity = repository.get_entity(symptom_id)
        if entity is None:
            status = repository.entity_review_status(symptom_id)
            code = ErrorCode.CONTENT_NOT_APPROVED if status else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "该症状主题尚未审核发布或不存在")
        if entity["entity"]["kind"] != EntityKind.SYMPTOM.value:
            raise ServiceFailure(404, ErrorCode.NOT_FOUND, "症状主题不存在")
        data = repository.symptom_associations(symptom_id, depth, load_graph_version())
        if data is None:
            raise ServiceFailure(404, ErrorCode.CONTENT_NOT_APPROVED, "该症状关联内容尚未审核发布")
        return _success(request, data)
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc


@app.get(
    f"{API_PREFIX}/mechanisms",
    response_model=SuccessEnvelope[MechanismListData],
    operation_id="listMechanisms",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def list_mechanisms(request: Request) -> SuccessEnvelope[MechanismListData]:
    items = _graph_call(
        request,
        lambda repo: repo.list_entities(None, EntityKind.MECHANISM, 1, 100)["items"],
    )
    return _success(request, {"items": items})


@app.get(
    f"{API_PREFIX}/mechanisms/{{mechanism_id}}",
    response_model=SuccessEnvelope[MechanismData],
    operation_id="getMechanism",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_mechanism(request: Request, mechanism_id: str) -> SuccessEnvelope[MechanismData]:
    repository = _graph_repository(request)
    try:
        data = repository.get_entity(mechanism_id)
        if data is None:
            status = repository.entity_review_status(mechanism_id)
            code = ErrorCode.CONTENT_NOT_APPROVED if status else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "机制内容尚未审核发布或不存在")
        if data["entity"]["kind"] != EntityKind.MECHANISM.value:
            raise ServiceFailure(404, ErrorCode.NOT_FOUND, "机制主题不存在")
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        scene_id = data["entity"].get("visualSceneId") or catalog.course_scene_for_mechanism(mechanism_id)
        scene = catalog.scene(scene_id) if scene_id else None
        if scene is None:
            raise ServiceFailure(404, ErrorCode.CONTENT_NOT_APPROVED, "该机制尚无审核通过的原理示意场景")
        source_ids = list(dict.fromkeys(source_id for step in scene["steps"] for source_id in step["sourceIds"]))
        return _success(
            request,
            {
                "entity": data["entity"],
                "scene": scene,
                "steps": scene["steps"],
                "sourceIds": source_ids,
                "limitations": ["原理示意；非患者影像", "非流体力学计算", "不表示个体病灶或狭窄程度"],
            },
        )
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "审核内容目录暂不可用") from exc


@app.post(
    f"{API_PREFIX}/retrieval/search",
    response_model=SuccessEnvelope[EvidenceListData],
    operation_id="searchEvidence",
    responses={422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def search_evidence(request: Request, payload: RetrievalRequest) -> SuccessEnvelope[EvidenceListData]:
    if not payload.query.strip():
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "检索内容不能为空")
    safety = classify_question(payload.query)
    if safety.intent != SafetyIntent.EDUCATION:
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "该接口仅支持一般知识检索，不接收个人健康描述或急症问题")
    service = _retrieval_service(request)
    try:
        data = service.search(payload.query, payload.entityIds, payload.topK)
    except IndexUnavailable as exc:
        raise ServiceFailure(503, ErrorCode.INDEX_UNAVAILABLE, "教学知识检索暂不可用") from exc
    return _success(request, data)


@app.post(
    f"{API_PREFIX}/assistant/explain",
    response_model=SuccessEnvelope[ExplainResult],
    operation_id="explainMedicalKnowledge",
    responses={422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def explain_medical_knowledge(request: Request, payload: ExplainRequest) -> SuccessEnvelope[ExplainResult]:
    if not payload.question.strip():
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "问题不能为空")

    safety = classify_question(payload.question)
    if safety.intent == SafetyIntent.URGENT:
        return _success(
            request,
            {
                "status": "blocked",
                "answerMode": "blocked",
                "answer": "如你或他人正在出现疑似心脏急症表现，请立即联系所在地急救服务并尽快获得现场专业帮助。系统不能判断病因或严重程度。",
                "citations": [],
                "evidence": [],
                "queryMode": "unavailable",
                "indexVersion": "not-queried",
                "visualActions": [],
                "relatedEntityIds": [],
                "safetyNotice": "急症提示，不是诊断或分诊。",
            },
        )
    if safety.intent == SafetyIntent.PERSONAL_MEDICAL:
        return _success(
            request,
            {
                "status": "blocked",
                "answerMode": "blocked",
                "answer": "本系统只提供一般医学知识学习，不处理个人健康描述、检查结果、诊断或治疗问题。请勿提交个人病情资料。",
                "citations": [],
                "evidence": [],
                "queryMode": "unavailable",
                "indexVersion": "not-queried",
                "visualActions": [],
                "relatedEntityIds": [],
                "safetyNotice": "个人健康问题不会发送给大模型；本系统不提供个人诊断或治疗建议。",
            },
        )

    service = getattr(request.app.state, "retrieval_service", None)
    if service is None:
        return _success(
            request,
            {
                "status": "degraded",
                "answerMode": "none",
                "answer": "教学知识检索当前不可用，系统没有生成医学解释。",
                "citations": [],
                "evidence": [],
                "queryMode": "unavailable",
                "indexVersion": "unavailable",
                "visualActions": [],
                "relatedEntityIds": [],
                "safetyNotice": "仅供一般知识学习，不用于个人诊断或治疗。",
            },
        )
    try:
        retrieval = service.search(
            payload.question,
            [payload.contextEntityId] if payload.contextEntityId else None,
            6,
        )
        evidence = retrieval["items"]
    except IndexUnavailable:
        evidence = []
        index_unavailable = True
        retrieval = {"queryMode": "unavailable", "indexVersion": "unavailable"}
    else:
        index_unavailable = False

    if not evidence:
        return _success(
            request,
            {
                "status": "degraded" if index_unavailable else "insufficient_evidence",
                "answerMode": "none",
                "answer": "教学资料索引当前不可用，系统没有生成医学解释。" if index_unavailable else "当前教学资料中没有足够证据回答此问题；系统未调用大模型，也不会用模型记忆补充医学结论。",
                "citations": [],
                "evidence": [],
                "queryMode": retrieval["queryMode"],
                "indexVersion": retrieval["indexVersion"],
                "visualActions": [],
                "relatedEntityIds": [],
                "safetyNotice": "仅供一般知识学习，不用于个人诊断或治疗。",
            },
        )

    excerpt_citations = [
        {
            "sourceId": item["sourceId"],
            "chunkId": item["chunkId"],
            "statementIds": item["statementIds"],
            "url": item["url"],
        }
        for item in evidence
    ]
    related_ids = list(dict.fromkeys(entity_id for item in evidence for entity_id in item["entityIds"]))
    try:
        allowed_visual_actions = ContentCatalog(Path(__file__).resolve().parents[2]).allowed_visual_actions(related_ids)
    except (OSError, ValueError):
        allowed_visual_actions = []

    provider = getattr(request.app.state, "llm_provider", None)
    if provider is not None and provider.enabled:
        try:
            generated = provider.generate(payload.question, evidence, allowed_visual_actions)
            validated = validate_generation(generated, evidence, allowed_visual_actions)
            return _success(
                request,
                {
                    "status": "ok",
                    "answerMode": "model",
                    "answer": validated["answer"],
                    "citations": validated["citations"],
                    "evidence": evidence,
                    "queryMode": retrieval["queryMode"],
                    "indexVersion": retrieval["indexVersion"],
                    "visualActions": validated["visualActions"],
                    "relatedEntityIds": validated["relatedEntityIds"],
                    "safetyNotice": "受控模型只整理本次检索证据；不提供个人诊断、分诊或治疗建议。",
                },
            )
        except (ProviderError, InvalidGeneration, ValueError):
            logger.warning("LLM generation failed validation or provider checks; returning reviewed excerpts")

    return _success(
        request,
        {
            "status": "degraded",
            "answerMode": "excerpt",
            "answer": "大模型未启用或当前不可用；以下仅列出本次检索命中的教学资料摘录，系统没有生成或扩展医学结论。",
            "citations": excerpt_citations,
            "evidence": evidence,
            "queryMode": retrieval["queryMode"],
            "indexVersion": retrieval["indexVersion"],
            "visualActions": allowed_visual_actions,
            "relatedEntityIds": related_ids,
            "safetyNotice": "仅供一般知识学习，不用于个人诊断或治疗。",
        },
    )


@app.post(
    f"{API_PREFIX}/chat/sessions",
    response_model=SuccessEnvelope[ChatSessionResponse],
    status_code=201,
    operation_id="createChatSession",
    responses={400: {"model": FailureEnvelope}, 409: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def create_chat_session(
    request: Request,
    payload: CreateChatSessionRequest,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionResponse]:
    client_id = _chat_client_id(x_chat_client)
    if payload.title and contains_sensitive_chat_input(payload.title):
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "对话标题不能包含个人健康或身份信息")
    try:
        return _success(request, {"session": _chat_store(request).create(client_id, payload.title)})
    except ChatSessionConflict as exc:
        raise _chat_store_error(exc) from exc


@app.get(
    f"{API_PREFIX}/chat/sessions",
    response_model=SuccessEnvelope[ChatSessionListData],
    operation_id="listChatSessions",
    responses={400: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def list_chat_sessions(
    request: Request,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionListData]:
    client_id = _chat_client_id(x_chat_client)
    return _success(request, {"sessions": _chat_store(request).list(client_id)})


@app.get(
    f"{API_PREFIX}/chat/sessions/{{session_id}}",
    response_model=SuccessEnvelope[ChatSessionResponse],
    operation_id="getChatSession",
    responses={400: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def get_chat_session(
    request: Request,
    session_id: str,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionResponse]:
    client_id = _chat_client_id(x_chat_client)
    try:
        return _success(request, {"session": _chat_store(request).get(client_id, session_id)})
    except ChatSessionNotFound as exc:
        raise _chat_store_error(exc) from exc


@app.patch(
    f"{API_PREFIX}/chat/sessions/{{session_id}}",
    response_model=SuccessEnvelope[ChatSessionResponse],
    operation_id="renameChatSession",
    responses={400: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def rename_chat_session(
    request: Request,
    session_id: str,
    payload: RenameChatSessionRequest,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionResponse]:
    client_id = _chat_client_id(x_chat_client)
    if contains_sensitive_chat_input(payload.title):
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "对话标题不能包含个人健康或身份信息")
    try:
        return _success(request, {"session": _chat_store(request).rename(client_id, session_id, payload.title)})
    except ChatSessionNotFound as exc:
        raise _chat_store_error(exc) from exc


@app.delete(
    f"{API_PREFIX}/chat/sessions/{{session_id}}",
    response_model=SuccessEnvelope[ChatSessionDeleted],
    operation_id="deleteChatSession",
    responses={400: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def delete_chat_session(
    request: Request,
    session_id: str,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionDeleted]:
    client_id = _chat_client_id(x_chat_client)
    try:
        _chat_store(request).delete(client_id, session_id)
    except ChatSessionNotFound as exc:
        raise _chat_store_error(exc) from exc
    return _success(request, {"deleted": True})


@app.post(
    f"{API_PREFIX}/chat/sessions/{{session_id}}/messages",
    operation_id="sendChatMessage",
    response_class=StreamingResponse,
    responses={
        200: {"description": "Validated response delivered as Server-Sent Events.", "content": {"text/event-stream": {"schema": {"type": "string"}}}},
        400: {"model": FailureEnvelope},
        404: {"model": FailureEnvelope},
        409: {"model": FailureEnvelope},
        422: {"model": FailureEnvelope},
    },
)
def send_chat_message(
    request: Request,
    session_id: str,
    payload: ChatTurnRequest,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> StreamingResponse:
    client_id = _chat_client_id(x_chat_client)
    content = payload.content.strip()
    if not content:
        raise ServiceFailure(422, ErrorCode.INVALID_INPUT, "消息内容不能为空")
    classification = classify_turn(content, [])
    urgent = classification.intent == ChatIntent.URGENT
    stored_content = "[个人信息未保存]" if urgent else redact_direct_identifiers(content)
    try:
        turn = _chat_store(request).begin_turn(
            client_id,
            session_id,
            payload.clientMessageId,
            payload.expectedVersion,
            stored_content,
        )
        turn["protectedInput"] = urgent
    except (ChatSessionNotFound, ChatSessionConflict, ChatVersionConflict) as exc:
        raise _chat_store_error(exc) from exc
    return StreamingResponse(
        _stream_chat_turn(request, _chat_store(request), client_id, session_id, payload, turn),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.post(
    f"{API_PREFIX}/chat/sessions/{{session_id}}/cancel",
    response_model=SuccessEnvelope[ChatSessionCancelResult],
    operation_id="cancelChatTurn",
    responses={400: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}},
)
def cancel_chat_turn(
    request: Request,
    session_id: str,
    payload: ChatCancelRequest,
    x_chat_client: str = Header(alias="X-Chat-Client"),
) -> SuccessEnvelope[ChatSessionCancelResult]:
    client_id = _chat_client_id(x_chat_client)
    try:
        cancelled = _chat_store(request).cancel(client_id, session_id, payload.requestId)
    except ChatSessionNotFound as exc:
        raise _chat_store_error(exc) from exc
    return _success(request, {"cancelled": cancelled})


@app.get(
    f"{API_PREFIX}/present/topics",
    response_model=SuccessEnvelope[TopicListData],
    operation_id="listPresentationTopics",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def list_presentation_topics(request: Request) -> SuccessEnvelope[TopicListData]:
    try:
        return _success(request, {"items": ContentCatalog(Path(__file__).resolve().parents[2]).list_topics()})
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "审核内容目录暂不可用") from exc


@app.get(
    f"{API_PREFIX}/present/topics/{{topic_id}}",
    response_model=SuccessEnvelope[PresentationTopicData],
    operation_id="getPresentationTopic",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_presentation_topic(
    request: Request,
    topic_id: str,
    audience: Literal["patient", "professional"] = Query(default="patient"),
) -> SuccessEnvelope[PresentationTopicData]:
    try:
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        data = catalog.topic(topic_id, audience)
        if data is None:
            code = ErrorCode.CONTENT_NOT_APPROVED if catalog.has_unapproved_topic(topic_id) else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "讲解专题尚未审核发布或不存在")
        return _success(request, data)
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "审核内容目录暂不可用") from exc


@app.get(
    f"{API_PREFIX}/present/topics/{{topic_id}}/handout",
    response_model=SuccessEnvelope[HandoutData],
    operation_id="getHandoutData",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_handout_data(
    request: Request,
    topic_id: str,
    audience: Literal["patient", "professional"] = Query(default="patient"),
) -> SuccessEnvelope[HandoutData]:
    try:
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        data = catalog.handout(topic_id, audience)
        if data is None:
            code = ErrorCode.CONTENT_NOT_APPROVED if catalog.has_unapproved_topic(topic_id) else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "讲解专题尚未审核发布或不存在")
        return _success(request, data)
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "审核内容目录暂不可用") from exc


@app.get(
    f"{API_PREFIX}/visual/manifest",
    response_model=SuccessEnvelope[VisualManifestData],
    operation_id="getVisualManifest",
    responses={503: {"model": FailureEnvelope}},
)
def get_visual_manifest(request: Request) -> SuccessEnvelope[VisualManifestData]:
    try:
        verify_model_asset()
        asset = json.loads(ASSET_MANIFEST_PATH.read_text(encoding="utf-8"))["asset"]
        mesh_map = json.loads(MESH_MAP_PATH.read_text(encoding="utf-8"))
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        data = {
            "assetVersion": asset["assetVersion"],
            "meshMappings": [
                {"entityId": item["entityId"], "meshNames": item["meshNames"], "renderMode": item["renderMode"]}
                for item in mesh_map["mappings"]
                if item["reviewStatus"] == "approved" or (_course_preview() and item["reviewStatus"] == "draft")
            ],
            "sceneIds": catalog.approved_scene_ids(),
            "license": asset["license"],
        }
        return _success(request, data)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        raise ServiceFailure(503, ErrorCode.ASSET_NOT_VERIFIED, "视觉资产校验失败") from exc


@app.get(
    f"{API_PREFIX}/visual/mesh-education",
    response_model=SuccessEnvelope[MeshEducationData],
    operation_id="getVisualMeshEducation",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_visual_mesh_education(
    request: Request,
    source_concept_id: str = Query(pattern=r"^(UBERON|FMA):\d+$"),
) -> SuccessEnvelope[MeshEducationData]:
    try:
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        data = catalog.mesh_education(source_concept_id)
        if data is None:
            raise ServiceFailure(404, ErrorCode.CONTENT_NOT_APPROVED, "该结构的介绍当前不可用")
        return _success(request, data)
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "结构介绍目录暂不可用") from exc


@app.get(
    f"{API_PREFIX}/visual/scenes/{{scene_id}}",
    response_model=SuccessEnvelope[SceneData],
    operation_id="getVisualScene",
    responses={422: {"model": FailureEnvelope}, 404: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_visual_scene(request: Request, scene_id: str) -> SuccessEnvelope[SceneData]:
    try:
        catalog = ContentCatalog(Path(__file__).resolve().parents[2])
        data = catalog.scene(scene_id)
        if data is None:
            code = ErrorCode.CONTENT_NOT_APPROVED if catalog.has_unapproved_scene(scene_id) else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "原理示意场景尚未审核发布或不存在")
        return _success(request, data)
    except (OSError, ValueError) as exc:
        raise ServiceFailure(503, ErrorCode.INTERNAL_ERROR, "审核内容目录暂不可用") from exc


@app.get(
    f"{API_PREFIX}/graph/neighborhood",
    response_model=SuccessEnvelope[GraphViewData],
    operation_id="getGraphNeighborhood",
    responses={404: {"model": FailureEnvelope}, 422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_graph_neighborhood(
    request: Request,
    entity_id: CanonicalId,
    depth: int = Query(default=1, ge=1, le=2),
) -> SuccessEnvelope[GraphViewData]:
    repository = _graph_repository(request)
    try:
        data = repository.neighborhood(entity_id, depth, 60, load_graph_version())
        if data is None:
            status = repository.entity_review_status(entity_id)
            code = ErrorCode.CONTENT_NOT_APPROVED if status else ErrorCode.NOT_FOUND
            raise ServiceFailure(404, code, "该实体尚未发布或不存在")
        return _success(request, data)
    except Neo4jError as exc:
        raise ServiceFailure(503, ErrorCode.GRAPH_UNAVAILABLE, "知识图谱暂不可用") from exc


@app.get(
    f"{API_PREFIX}/graph/path",
    response_model=SuccessEnvelope[GraphPathData],
    operation_id="getGraphPath",
    responses={422: {"model": FailureEnvelope}, 503: {"model": FailureEnvelope}},
)
def get_graph_path(
    request: Request,
    from_id: CanonicalId,
    to_id: CanonicalId,
    max_depth: int = Query(default=3, ge=1, le=3),
) -> SuccessEnvelope[GraphPathData]:
    return _success(request, _graph_call(request, lambda repo: repo.find_path(from_id, to_id, max_depth)))


@app.get(
    f"{API_PREFIX}/graph/stats",
    response_model=SuccessEnvelope[GraphStatsData],
    operation_id="getGraphStats",
    responses={503: {"model": FailureEnvelope}},
)
def get_graph_stats(request: Request) -> SuccessEnvelope[GraphStatsData]:
    return _success(request, _graph_call(request, lambda repo: repo.stats(load_graph_version())))
