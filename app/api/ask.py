from fastapi import APIRouter, HTTPException

from app.models.ask import AskRequest, AskResponse
from app.services.answer import answer_question
from core.ollama import OllamaError

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:
    try:
        result = await answer_question(request.question)
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail="модель недоступна") from exc

    return AskResponse(answer=result["answer"], sources=result["sources"])
