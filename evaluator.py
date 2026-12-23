"""가상 기자회견의 최종 답변을 평가하고 인용한 표현을 원문과 대조합니다."""

import json
import os
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict, StrictBool

from state import Evaluation, State

PROMPT_PATH = Path(__file__).parent / "prompts" / "evaluator.md"


class EvidenceJudgment(BaseModel):
    """모델의 판정과 원문 대조에 사용할 인용 구절입니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    value: StrictBool
    reason: str
    answer_quote: str = ""
    statement_quote: str = ""


def parse_evaluation(text: str, answer: str, statement: str) -> Evaluation:
    """여섯 항목과 인용을 검증하고 공통 State의 판정 형식으로 변환합니다."""
    items = json.loads(text)
    if not isinstance(items, dict) or set(items) != set(Evaluation.__annotations__):
        raise ValueError("평가 항목이 정확히 여섯 개여야 합니다.")

    evaluation: Evaluation = {}
    for key, raw in items.items():
        item = EvidenceJudgment.model_validate(raw)
        reason = ""
        if item.value:
            if not item.reason or not item.answer_quote or item.answer_quote not in answer:
                raise ValueError("판단 이유나 최종 답변의 인용을 확인할 수 없습니다.")
            reason = f"답변 “{item.answer_quote}” — {item.reason}"
            if key == "contradiction":
                if not item.statement_quote or item.statement_quote not in statement:
                    raise ValueError("모순되는 발표문 인용을 확인할 수 없습니다.")
                reason = f"발표문 “{item.statement_quote}” / {reason}"
        evaluation[key] = {"value": item.value, "reason": reason}
    return evaluation


def evaluate(state: State) -> dict:
    """공개 맥락과 제출한 답변만 모델에 보내고 검증된 판정을 반환합니다."""
    data = {
        "incident": state["incident"].strip(),
        "published_statement": state["published_statement"].strip(),
        "reporter_question": state["reporter_question"].strip(),
        "final_answer": state["final_answer"].strip(),
    }
    if not all(data.values()):
        raise ValueError("사건 설명, 발표문, 기자 질문과 최종 답변이 필요합니다.")

    model = ChatUpstage(model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"))
    response = model.invoke(
        [
            ("system", PROMPT_PATH.read_text(encoding="utf-8")),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    try:
        evaluation = parse_evaluation(
            response.text, data["final_answer"], data["published_statement"]
        )
    except ValueError:
        return {
            "evaluation": {},
            "error": "evaluation_format_error",
            "message": "평가 형식이나 인용 근거를 확인할 수 없습니다. 다시 제출해 주세요.",
        }
    return {"evaluation": evaluation}
