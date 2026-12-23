"""세 라운드의 답변을 종합 평가하고 인용한 표현을 원문과 대조합니다."""

import json
import os
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt

from state import MAX_ROUNDS, Evaluation, InterviewTurn, State

PROMPT_PATH = Path(__file__).parent / "prompts" / "evaluator.md"


class EvidenceJudgment(BaseModel):
    """모델의 판정과 원문 대조에 사용할 인용 구절입니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    value: StrictBool
    reason: str
    round_number: StrictInt | None = None
    answer_quote: str = ""
    earlier_round: StrictInt | None = None
    earlier_quote: str = ""


def parse_evaluation(text: str, history: list[InterviewTurn], statement: str) -> Evaluation:
    """여섯 항목과 인용을 검증하고 공통 State의 판정 형식으로 변환합니다."""
    items = json.loads(text)
    if not isinstance(items, dict) or set(items) != set(Evaluation.__annotations__):
        raise ValueError("평가 항목이 정확히 여섯 개여야 합니다.")

    if len(history) != MAX_ROUNDS or any(
        turn["round_number"] != number for number, turn in enumerate(history, 1)
    ):
        raise ValueError("세 라운드의 문답이 순서대로 필요합니다.")
    # 0은 발표문, 1~3은 해당 라운드의 답변입니다. 기자 질문은 인용 대상에서 제외합니다.
    sources = [statement, *(turn["answer"] for turn in history)]
    evaluation: Evaluation = {}
    for key, raw in items.items():
        item = EvidenceJudgment.model_validate(raw)
        reason = ""
        if item.value:
            number = item.round_number
            if number is None or not 1 <= number <= MAX_ROUNDS:
                raise ValueError("인용한 라운드 번호가 올바르지 않습니다.")
            if not item.reason or not item.answer_quote or item.answer_quote not in sources[number]:
                raise ValueError("판단 이유나 해당 라운드의 답변 인용을 확인할 수 없습니다.")
            reason = f"{number}차 답변 “{item.answer_quote}” — {item.reason}"
            if key == "contradiction":
                earlier = item.earlier_round
                if earlier is None or not 0 <= earlier < number:
                    raise ValueError("충돌하는 이전 발언의 순서가 올바르지 않습니다.")
                if not item.earlier_quote or item.earlier_quote not in sources[earlier]:
                    raise ValueError("이전 발언에서 인용을 확인할 수 없습니다.")
                label = "발표문" if earlier == 0 else f"{earlier}차 답변"
                reason = f"{label} “{item.earlier_quote}” / {reason}"
        evaluation[key] = {"value": item.value, "reason": reason}
    return evaluation


def evaluate(state: State) -> dict:
    """사건과 공개 발표문, 확정된 문답 세 쌍만 모델에 보내 종합 판정합니다."""
    history = state["interview_history"]
    if len(history) != MAX_ROUNDS or any(
        turn["round_number"] != number or not turn["question"].strip() or not turn["answer"].strip()
        for number, turn in enumerate(history, 1)
    ):
        raise ValueError("세 라운드의 공개 문답이 모두 필요합니다.")
    data = {
        "incident": state["incident"].strip(),
        "published_statement": state["published_statement"].strip(),
        "interview_history": history,
    }
    if not all(data.values()):
        raise ValueError("사건 설명과 발표문이 필요합니다.")

    model = ChatUpstage(model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"))
    response = model.invoke(
        [
            ("system", PROMPT_PATH.read_text(encoding="utf-8")),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    try:
        evaluation = parse_evaluation(
            response.text, history, data["published_statement"]
        )
    except ValueError:
        return {
            "evaluation": {},
            "error": "evaluation_format_error",
            "message": "평가 형식이나 인용 근거를 확인할 수 없습니다. 평가를 다시 시도해 주세요.",
        }
    return {"evaluation": evaluation}
