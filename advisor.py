"""기자회견 중 요청한 사용자에게만 보여 줄 조언과 답변 예시를 만듭니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage

from state import State

PROMPT_PATH = Path(__file__).parent / "prompts" / "advisor.md"


def advise(state: State) -> dict[str, str]:
    """공개된 회견 내용과 선택한 사례를 바탕으로 비공개 추천만 반환합니다."""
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

    data = {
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

    # 답변 예시만 복사할 수 있도록 출처는 조언에 붙입니다.
    guidance, answer = lines
    return {"advice": f"{guidance} [문단 {paragraph}]\n\n{answer}"}
