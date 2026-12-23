"""발표문과 선택한 사례·사과 전략을 바탕으로 기자 질문을 만듭니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict

from prompt_style import styled_prompt
from state import MAX_ROUNDS, State

PROMPT_PATH = Path(__file__).parent / "prompts" / "reporter.md"


class ReporterResult(BaseModel):
    """이번 라운드에서 공개할 질문 하나입니다."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    question: str
    source_id: str


def question_key(question: str) -> str:
    """이전 질문과 비교할 때 자동으로 붙인 문단 번호와 공백을 제외합니다."""
    text = re.sub(r"(?:(?:사례집|사과 전략)\s*)?\[문단 \d+\]", "", question)
    return re.sub(r"\s+", "", text).replace("？", "?")


def case_context(text: str, round_number: int) -> str:
    """예시 대사를 제외하고 이번 질문에 필요한 사례의 쟁점만 추립니다."""
    fields = {"사건", "논란 행동", "상대방에게 미친 영향"}
    if round_number == MAX_ROUNDS:
        fields.add("수습책")
    parts = [part for part in text.split(" | ") if part.partition(":")[0] in fields]
    return " | ".join(parts) or text


def question_sources(state: State, round_number: int) -> dict[str, str]:
    """문서명과 원래 문단 번호로 선택된 취재 자료를 구분합니다."""
    sources: dict[str, str] = {}
    case = state["selected_evidence"]
    for document, evidence in (
        ("사례집", [case] if case else []),
        ("사과 전략", state["selected_strategies"]),
    ):
        for item in evidence:
            paragraph = item["paragraph"]
            text = item["text"]
            if type(paragraph) is not int or paragraph < 1 or not isinstance(text, str) or not text.strip():
                raise ValueError("선택한 문단 번호나 원문이 올바르지 않습니다.")
            source_id = f"{document} [문단 {paragraph}]"
            text = text.strip()
            sources[source_id] = case_context(text, round_number) if document == "사례집" else text
    return sources


def ask(state: State) -> dict[str, str]:
    """공개 질문 하나에 모델이 선택한 근거의 문서명과 문단 번호를 붙입니다."""
    incident = state["incident"].strip()
    statement = state["published_statement"].strip()
    history = state["interview_history"]
    if len(history) >= MAX_ROUNDS:
        raise ValueError("기자회견의 모든 답변이 제출되었습니다.")
    round_number = len(history) + 1
    sources = question_sources(state, round_number)
    if not incident or not statement or not sources:
        raise ValueError("사건 설명, 발표문과 선택한 근거가 필요합니다.")

    # 세션 전체를 넘기면 비공개 추천이나 미제출 초안까지 노출될 수 있습니다.
    data = {
        "round_number": round_number,
        "incident": incident,
        "published_statement": statement,
        "sources": sources,
        "interview_history": history,
        "last_answer": history[-1]["answer"] if history else None,
    }
    model = ChatUpstage(
        model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0.3
    ).with_structured_output(ReporterResult, method="json_schema", strict=True)
    response = model.invoke(
        [
            ("system", styled_prompt(PROMPT_PATH, "기자")),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    if not isinstance(response, ReporterResult):
        raise ValueError("기자 질문의 응답 형식이 올바르지 않습니다.")
    if response.source_id not in sources:
        raise ValueError("선택된 근거에 없는 출처입니다.")
    question = response.question.replace("？", "?")
    if "?" not in question and question.removesuffix(".").endswith(("습니까", "나요", "까요")):
        question = question.removesuffix(".") + "?"
    if question.count("?") != 1 or not question.endswith("?") or not question[:-1].strip():
        raise ValueError("기자 질문은 물음표로 끝나는 한 개의 질문이어야 합니다.")
    if re.search(r"\[\s*(?:문단|쪽|도구)", question):
        raise ValueError("기자 질문에 모델이 생성한 출처가 포함되었습니다.")
    if any(question_key(question) == question_key(turn["question"]) for turn in history):
        raise ValueError("이전 라운드와 같은 질문이 생성되었습니다.")
    return {"reporter_question": f"{question} {response.source_id}"}
