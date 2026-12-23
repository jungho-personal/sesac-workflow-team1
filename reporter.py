"""발표문과 선택한 사례를 바탕으로 기자 질문을 만듭니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict

from state import MAX_ROUNDS, State

PROMPT_PATH = Path(__file__).parent / "prompts" / "reporter.md"


class ReporterResult(BaseModel):
    """이번 라운드에서 공개할 질문 하나입니다."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    question: str


def question_key(question: str) -> str:
    """이전 질문과 비교할 때 자동으로 붙인 문단 번호와 공백을 제외합니다."""
    return re.sub(r"\[문단 \d+\]|\s+", "", question).replace("？", "?")


def case_context(text: str, round_number: int) -> str:
    """예시 대사를 제외하고 이번 질문에 필요한 사례의 쟁점만 추립니다."""
    fields = {"사건", "논란 행동", "상대방에게 미친 영향"}
    if round_number == MAX_ROUNDS:
        fields.add("수습책")
    parts = [part for part in text.split(" | ") if part.partition(":")[0] in fields]
    return " | ".join(parts) or text


def ask(state: State) -> dict[str, str]:
    """공개 발표문에 관한 질문 하나에 검색 원문의 문단 번호를 붙입니다."""
    incident = state["incident"].strip()
    statement = state["published_statement"].strip()
    evidence = state["selected_evidence"]
    history = state["interview_history"]
    if len(history) >= MAX_ROUNDS:
        raise ValueError("기자회견의 모든 답변이 제출되었습니다.")
    if not incident or not statement or not evidence:
        raise ValueError("사건 설명, 발표문과 선택한 근거가 필요합니다.")

    paragraph = evidence["paragraph"]
    text = evidence["text"].strip()
    if type(paragraph) is not int or paragraph < 1 or not text:
        raise ValueError("선택한 문단 번호나 원문이 올바르지 않습니다.")

    # 세션 전체를 넘기면 비공개 추천이나 미제출 초안까지 노출될 수 있습니다.
    data = {
        "round_number": len(history) + 1,
        "incident": incident,
        "published_statement": statement,
        "selected_evidence": case_context(text, len(history) + 1),
        "interview_history": history,
        "last_answer": history[-1]["answer"] if history else None,
    }
    model = ChatUpstage(
        model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0.3
    ).with_structured_output(ReporterResult, method="json_schema", strict=True)
    response = model.invoke(
        [
            ("system", PROMPT_PATH.read_text(encoding="utf-8")),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    if not isinstance(response, ReporterResult):
        raise ValueError("기자 질문의 응답 형식이 올바르지 않습니다.")
    question = response.question.replace("？", "?")
    if "?" not in question and question.removesuffix(".").endswith(("습니까", "나요", "까요")):
        question = question.removesuffix(".") + "?"
    if question.count("?") != 1 or not question.endswith("?") or not question[:-1].strip():
        raise ValueError("기자 질문은 물음표로 끝나는 한 개의 질문이어야 합니다.")
    if re.search(r"\[\s*(?:문단|쪽|도구)", question):
        raise ValueError("기자 질문에 모델이 생성한 출처가 포함되었습니다.")
    if any(question_key(question) == question_key(turn["question"]) for turn in history):
        raise ValueError("이전 라운드와 같은 질문이 생성되었습니다.")
    return {"reporter_question": f"{question} [문단 {paragraph}]"}
