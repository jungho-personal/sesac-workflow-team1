"""기자회견 중 요청한 사용자에게만 보여 줄 조언과 답변 예시를 만듭니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage

from state import State

PROMPT_PATH = Path(__file__).parent / "prompts" / "advisor.md"


def advise(state: State) -> dict[str, str]:
    """입력란이 비었으면 답변을 제안하고 글이 있으면 비공개로 첨삭합니다."""
    incident = state["incident"].strip()
    statement = state["published_statement"].strip()
    question = state["reporter_question"].strip()
    evidence = state["selected_evidence"]
    if not incident or not statement or not question or not evidence:
        raise ValueError("사건 설명, 발표문, 기자 질문과 선택한 근거가 필요합니다.")

    paragraph = evidence["paragraph"]
    text = evidence["text"].strip()
    if type(paragraph) is not int or paragraph < 1 or not text:
        raise ValueError("선택한 문단 번호나 원문이 올바르지 않습니다.")

    answer_draft = state["answer_draft"].strip()
    data = {
        "round_number": len(state["interview_history"]) + 1,
        "interview_history": state["interview_history"],
        "mode": "revision" if answer_draft else "suggestion",
        "answer_draft": answer_draft,
        "incident": incident,
        "published_statement": statement,
        "reporter_question": question,
        "selected_evidence": text,
    }
    model = ChatUpstage(model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"))
    response = model.invoke(
        [
            ("system", PROMPT_PATH.read_text(encoding="utf-8")),
            ("human", json.dumps(data, ensure_ascii=False)),
        ]
    )
    lines = [line.strip() for line in response.text.splitlines() if line.strip()]
    if len(lines) != 2 or re.search(r"\[\s*(?:문단|쪽|도구)", response.text):
        raise ValueError("출처 표시 없이 조언과 추천 답변이 한 줄씩 필요합니다.")

    # 적용 버튼으로 공개 답변에 조언이나 출처가 복사되지 않도록 분리합니다.
    guidance, answer = lines
    return {
        "advice": f"{guidance} [문단 {paragraph}]",
        "recommended_answer": answer,
    }
