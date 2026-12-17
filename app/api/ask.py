import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models.ask import AskRequest, AskResponse
from app.services.answer import answer_question, stream_answer
from core.ollama import OllamaError

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:
    try:
        result = await answer_question(request.question)
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail="модель недоступна") from exc

    return AskResponse(answer=result["answer"], sources=result["sources"])


def _sse(payload: dict) -> str:
    event = payload["type"]
    if event == "token":
        data = json.dumps({"text": payload["text"]}, ensure_ascii=False)
    elif event == "sources":
        data = json.dumps(payload["sources"], ensure_ascii=False)
    elif event == "error":
        data = json.dumps({"message": payload["message"]}, ensure_ascii=False)
    else:
        data = "{}"
    return f"event: {event}\ndata: {data}\n\n"


async def _event_stream(question: str) -> AsyncIterator[str]:
    async for payload in stream_answer(question):
        yield _sse(payload)


@router.post("/ask/stream")
async def ask_stream(request: AskRequest) -> StreamingResponse:
    return StreamingResponse(
        _event_stream(request.question),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
