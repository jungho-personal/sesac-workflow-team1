"""기자회견 중 요청한 사용자에게만 보여 줄 조언과 답변 예시를 만듭니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict

from prompt_style import corporate_mode, styled_prompt
from state import State

PROMPT_PATH = Path(__file__).parent / "prompts" / "advisor.md"


class AdvisorResult(BaseModel):
    """비공개 조언과 입력란에 적용할 답변을 구분합니다."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    advice: str
    recommended_answer: str
    source_id: str


def advice_sources(state: State) -> dict[str, str]:
    """선택된 사례와 전략의 원문을 문서명과 문단 번호로 구분합니다."""
    sources: dict[str, str] = {}
    case = state["selected_evidence"]
    for document, evidence in (
        ("사례집", [case] if case is not None else []),
        ("사과 전략", state["selected_strategies"]),
    ):
        for item in evidence:
            paragraph = item.get("paragraph")
            text = item.get("text")
            if type(paragraph) is not int or paragraph < 1:
                raise ValueError("선택한 문단 번호가 올바르지 않습니다.")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("선택한 문단의 원문이 필요합니다.")
            sources[f"{document} [문단 {paragraph}]"] = text.strip()
    return sources


def advise(state: State) -> dict[str, str]:
    """입력란이 비었으면 답변을 제안하고 글이 있으면 비공개로 첨삭합니다."""
    incident = state["incident"].strip()
    statement = state["published_statement"].strip()
    question = state["reporter_question"].strip()
    sources = advice_sources(state)
    if not incident or not statement or not question or not sources:
        raise ValueError("사건 설명, 발표문, 기자 질문과 선택한 근거가 필요합니다.")

    answer_draft = state["answer_draft"].strip()
    data = {
        "round_number": len(state["interview_history"]) + 1,
        "interview_history": state["interview_history"],
        "mode": "revision" if answer_draft else "suggestion",
        "answer_draft": answer_draft,
        "incident": incident,
        "published_statement": statement,
        "reporter_question": question,
        "sources": sources,
    }
    model = ChatUpstage(
        model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0.3
    ).with_structured_output(AdvisorResult, method="json_schema", strict=True)
    if corporate_mode():
        prompt = PROMPT_PATH.with_name("advisor_light.md").read_text(encoding="utf-8")
    else:
        prompt = styled_prompt(PROMPT_PATH, "비공개 보좌관")
    response = model.invoke(
        [
            ("system", prompt),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    if not isinstance(response, AdvisorResult):
        raise ValueError("보좌관의 응답 형식이 올바르지 않습니다.")
    if response.source_id not in sources:
        raise ValueError("선택된 근거에 없는 출처입니다.")
    for field in (response.advice, response.recommended_answer):
        if not field or re.search(r"\[\s*(?:문단|쪽|도구)", field):
            raise ValueError("조언과 추천 답변은 비어 있거나 출처를 포함할 수 없습니다.")

    # 적용 버튼으로 공개 답변에 조언이나 출처가 복사되지 않도록 분리합니다.
    return {
        "advice": f"{response.advice} {response.source_id}",
        "recommended_answer": response.recommended_answer,
    }
