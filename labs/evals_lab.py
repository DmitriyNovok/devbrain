import asyncio
import json
import re
from pathlib import Path
from typing import Any

from app.services import answer as answer_module
from core.ollama import OllamaClient

DATASET_PATH = Path(__file__).with_name("evals_dataset.json")
REPORT_PATH = Path(__file__).with_name("evals_report.json")


def load_cases(path: Path) -> list[dict[str, Any]]:
    # json.loads — разобрать JSON-строку в Python-список/словарь
    return json.loads(path.read_text(encoding="utf-8"))


async def run_case(case: dict[str, Any]) -> str:
    async def fake_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
        return [
            {
                "title": case["title"],
                "url": case["url"],
                "snippet": case["context"],
            }
        ]

    original_search = answer_module.web_search
    answer_module.web_search = fake_search  # подмена, как Http::fake() в Laravel
    try:
        result = await answer_module.answer_question(case["question"])
        return str(result["answer"])
    finally:
        answer_module.web_search = original_search


def grade_case(case: dict[str, Any], answer: str) -> bool:
    answer_lower = answer.lower()
    if re.search(r"[\u4e00-\u9fff]", answer):
        return False
    is_valid = all(item.lower() in answer_lower for item in case["must_contain"])
    is_clean = all(item.lower() not in answer_lower for item in case["forbid"])
    return is_valid and is_clean


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r['passed'])
    pass_rate = round(passed / total, 2) if total > 0 else 0.0
    return {
        "passed": passed,
        "total": total,
        "score": f"{passed}/{total}",
        "pass_rate": pass_rate
    }


async def run_suite(
    cases: list[dict[str, Any]], label: str, system_prompt: str
) -> dict[str, Any]:
    original_prompt = answer_module.SYSTEM_PROMPT
    answer_module.SYSTEM_PROMPT = system_prompt
    results: list[dict[str, Any]] = []
    try:
        for number, case in enumerate(cases, start=1):
            answer = await run_case(case)
            passed = grade_case(case, answer)
            results.append(
                {
                    "number": number,
                    "question": case["question"],
                    "passed": bool(passed),
                    "answer": answer,
                }
            )
            mark = "PASS" if passed else "FAIL"
            print(f"{label} [{number:2}] {mark}", flush=True)
    finally:
        answer_module.SYSTEM_PROMPT = original_prompt

    summary = summarize(results) or {"passed": 0, "total": 0, "score": "0/0", "pass_rate": 0.0}
    print(f"{label} ИТОГ: {summary['score']} (pass_rate={summary['pass_rate']})\n", flush=True)
    return {"label": label, "system_prompt": system_prompt, "summary": summary, "results": results}


async def main() -> None:
    cases = load_cases(DATASET_PATH)
    local_client = OllamaClient("http://localhost:11434", "qwen2.5:7b")
    original_client_cls = answer_module.OllamaClient
    answer_module.OllamaClient = lambda base_url, model: local_client  # type: ignore[assignment]

    candidate_prompt = (
        answer_module.SYSTEM_PROMPT
        + " Отвечай строго только по-русски и только кириллицей: любые иероглифы и иные алфавиты запрещены."
    )
    try:
        run_a = await run_suite(cases, "A (текущий промпт)", answer_module.SYSTEM_PROMPT)
        run_b = await run_suite(cases, "B (с кандидатом)", candidate_prompt)
    finally:
        answer_module.OllamaClient = original_client_cls

    REPORT_PATH.write_text(
        json.dumps({"A": run_a, "B": run_b}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Сравнение: A={run_a['summary']['score']} vs B={run_b['summary']['score']}")
    print(f"Полный отчёт: {REPORT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
