from __future__ import annotations

import json
import uuid as _uuid
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from app.api.schemas import (
    ChatSessionDetailResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
    QueryRequest,
    ResponseMessageResponse,
    SourceResponse,
)
from app.domain.entities.chat_session import ChatSession
from app.domain.entities.user_query import QueryStatus, UserQuery
from app.services.question_validator import validate_question

router = APIRouter()


def _session_not_found() -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "error": "SESSION_NOT_FOUND",
            "message": "Chat session with the given ID does not exist.",
        },
    )


@router.post("/sessions", status_code=201)
async def create_session(request: Request) -> JSONResponse:
    now = datetime.now(timezone.utc)
    session = ChatSession(
        id=_uuid.uuid4(),
        title=None,
        message_count=0,
        created_at=now,
        updated_at=now,
    )
    repo = request.app.state.session_repository
    await repo.save(session)
    resp = ChatSessionResponse.from_entity(session)
    return JSONResponse(status_code=201, content=resp.model_dump(by_alias=True))


@router.get("/sessions")
async def list_sessions(request: Request) -> JSONResponse:
    repo = request.app.state.session_repository
    sessions = await repo.find_all()
    items = [ChatSessionResponse.from_entity(s) for s in sessions]
    body = ChatSessionListResponse(sessions=items, total=len(items))
    return JSONResponse(content=body.model_dump(by_alias=True))


@router.get("/sessions/{session_id}")
async def get_session(request: Request, session_id: UUID) -> JSONResponse:
    session_repo = request.app.state.session_repository
    session = await session_repo.find_by_id(session_id)
    if session is None:
        return _session_not_found()

    query_repo = request.app.state.query_repository
    context_repo = request.app.state.context_repository
    response_repo = request.app.state.response_repository

    queries = await query_repo.find_by_session_id(session_id)
    queries.sort(key=lambda q: q.created_at)

    messages: list[dict] = []
    for q in queries:
        messages.append({
            "type": "query",
            "id": str(q.id),
            "questionText": q.question_text,
            "status": q.status.value if hasattr(q.status, "value") else str(q.status),
            "createdAt": q.created_at.isoformat(),
        })

        ai_resp = await response_repo.find_by_query_id(q.id)
        if ai_resp is not None:
            contexts = await context_repo.find_by_query_id(q.id)
            sources = [
                {
                    "documentFilename": ctx.document_filename,
                    "chunkExcerpt": ctx.chunk_text[:200],
                    "relevanceScore": ctx.relevance_score,
                    "rank": ctx.rank,
                }
                for ctx in contexts
            ]
            messages.append({
                "type": "response",
                "id": str(ai_resp.id),
                "queryId": str(ai_resp.query_id),
                "answerText": ai_resp.answer_text,
                "sources": sources,
                "modelId": ai_resp.model_id,
                "createdAt": ai_resp.created_at.isoformat(),
            })

    detail = ChatSessionDetailResponse(
        id=str(session.id),
        title=session.title,
        message_count=len(messages),
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
        messages=messages,
    )
    return JSONResponse(content=detail.model_dump(by_alias=True))


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(request: Request, session_id: UUID) -> Response:
    session_repo = request.app.state.session_repository
    session = await session_repo.find_by_id(session_id)
    if session is None:
        return _session_not_found()

    query_repo = request.app.state.query_repository
    context_repo = request.app.state.context_repository
    response_repo = request.app.state.response_repository

    queries = await query_repo.find_by_session_id(session_id)
    for q in queries:
        await context_repo.delete_by_query_id(q.id)
        await response_repo.delete_by_query_id(q.id)

    await query_repo.delete_by_session_id(session_id)
    await session_repo.delete(session_id)
    return Response(status_code=204)


@router.post("/sessions/{session_id}/query")
async def submit_query(request: Request, session_id: UUID) -> Response:
    body = await request.json()
    question = body.get("question", "")

    validate_question(question)

    session_repo = request.app.state.session_repository
    session = await session_repo.find_by_id(session_id)
    if session is None:
        return _session_not_found()

    pipeline = request.app.state.rag_pipeline_service
    if not await pipeline.check_documents_available():
        return JSONResponse(
            status_code=422,
            content={
                "error": "NO_DOCUMENTS_INDEXED",
                "message": "No documents have been indexed yet. Please upload documents before asking questions.",
            },
        )

    now = datetime.now(timezone.utc)
    query = UserQuery(
        id=_uuid.uuid4(),
        session_id=session_id,
        question_text=question,
        question_embedding=None,
        status=QueryStatus.PENDING,
        failure_reason=None,
        created_at=now,
        completed_at=None,
    )
    query_repo = request.app.state.query_repository
    await query_repo.save(query)

    async def _sse_stream():
        yield _sse_event("query_created", {"queryId": str(query.id), "status": "pending"})

        async for event in pipeline.execute(query):
            event_type = event["event"]
            data = event["data"]

            if event_type == "complete":
                data = {
                    "queryId": str(query.id),
                    "answerText": data["answer_text"],
                    "modelId": data["model_id"],
                    "promptTokenCount": data["prompt_tokens"],
                    "completionTokenCount": data["completion_tokens"],
                    "latencyMs": data["latency_ms"],
                }

            yield _sse_event(event_type, data)

    return StreamingResponse(_sse_stream(), media_type="text/event-stream")


def _sse_event(event_type: str, data) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
