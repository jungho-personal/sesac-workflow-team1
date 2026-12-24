"""세 라운드의 답변을 종합 평가하고 인용한 표현을 원문과 대조합니다."""

import json
import os
from pathlib import Path

from langchain_core.exceptions import OutputParserException
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt

from prompt_style import styled_prompt
from state import MAX_ROUNDS, Evaluation, InterviewTurn, State

PROMPT_PATH = Path(__file__).parent / "prompts" / "evaluator.md"


class EvidenceJudgment(BaseModel):
    """모델의 판정과 원문 대조에 사용할 인용 구절입니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    value: StrictBool
    reason: str
    round_number: StrictInt | None
    answer_quote: str


class ContradictionJudgment(EvidenceJudgment):
    """발언 모순은 비교 대상이 된 앞선 발언도 함께 받습니다."""

    earlier_round: StrictInt | None
    earlier_quote: str


class Compatibility(BaseModel):
    """두 인용이 동시에 사실일 수 있는지 확인합니다."""

    model_config = ConfigDict(extra="forbid")
    compatible: StrictBool


class EvaluationResult(BaseModel):
    """세 문답에 대한 여섯 판정을 모두 요구합니다."""

    model_config = ConfigDict(extra="forbid")

    admission: EvidenceJudgment
    empathy: EvidenceJudgment
    prevention: EvidenceJudgment
    evasion: EvidenceJudgment
    contradiction: ContradictionJudgment
    aggression: EvidenceJudgment


def parse_evaluation(
    result: EvaluationResult, history: list[InterviewTurn], statement: str
) -> Evaluation:
    """라운드별 인용을 검증하고 공통 State의 판정 형식으로 변환합니다."""
    if not isinstance(result, EvaluationResult):
        raise ValueError("구조화된 평가 결과가 필요합니다.")
    if len(history) != MAX_ROUNDS or any(
        turn["round_number"] != number for number, turn in enumerate(history, 1)
    ):
        raise ValueError("세 라운드의 문답이 순서대로 필요합니다.")
    # 0은 발표문, 1~3은 해당 라운드의 답변입니다. 기자 질문은 인용 대상에서 제외합니다.
    sources = [statement, *(turn["answer"] for turn in history)]
    evaluation: Evaluation = {}
    for key, item in result:
        reason = ""
        # 거짓인 이유를 모델이 덧붙여도 채점에 쓰지 않습니다. 잘못된 인용은 거부합니다.
        if not item.value and (item.round_number is not None or item.answer_quote):
            raise ValueError("거짓인 항목에 라운드 번호나 인용이 있습니다.")
        if key == "contradiction" and not item.value:
            if item.earlier_round is not None or item.earlier_quote:
                raise ValueError("모순이 없으면 이전 발언 인용은 비워야 합니다.")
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
    statement = state["published_statement"].strip()
    if not state["incident"].strip() or not statement:
        raise ValueError("사건 설명과 발표문이 필요합니다.")
    data = {
        "context": {
            "incident": state["incident"].strip(),
            "questions": [turn["question"] for turn in history],
        },
        "statement_for_contradiction_only": statement,
        "answers_to_grade": [
            {"round_number": turn["round_number"], "answer": turn["answer"]}
            for turn in history
        ],
    }

    model = ChatUpstage(
        model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0
    ).with_structured_output(EvaluationResult, method="json_schema", strict=True)
    messages = [
        ("system", styled_prompt(PROMPT_PATH, "여론 평가자")),
        ("human", json.dumps(data, ensure_ascii=False)),
    ]
    try:
        response = model.invoke(messages)
        evaluation = parse_evaluation(response, history, statement)
        if evaluation["contradiction"]["value"]:
            # 오판 시 감점이 큰 항목이므로 첫 판정의 이유를 보여 주지 않고 대조합니다.
            pair = response.contradiction
            quotes = {"earlier": pair.earlier_quote, "later": pair.answer_quote}
            verifier = ChatUpstage(
                model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0
            ).with_structured_output(Compatibility, method="json_schema", strict=True)
            prompt = PROMPT_PATH.with_name("compatibility.md").read_text(encoding="utf-8")
            verified = verifier.invoke([
                ("system", prompt), ("human", json.dumps(quotes, ensure_ascii=False))
            ])
            if not isinstance(verified, Compatibility):
                raise ValueError("발언 대조 결과가 올바르지 않습니다.")
            if verified.compatible:
                evaluation["contradiction"] = {"value": False, "reason": ""}
    except (ValueError, OutputParserException):
        return {
            "evaluation": {},
            "error": "evaluation_format_error",
            "message": "평가 형식이나 인용 근거를 확인할 수 없습니다. 평가를 다시 시도해 주세요.",
        }
    return {"evaluation": evaluation}
