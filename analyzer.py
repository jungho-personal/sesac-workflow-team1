"""사용자 사건을 분류하고 검색된 사례에서 적용 가능한 원칙을 확인합니다."""

import json
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict, StrictInt

from state import State

ROOT = Path(__file__).resolve().parent
MODEL_NAME = "solar-mini-4-5"


class Analysis(BaseModel):
    """사건에 없는 사실을 덧붙이지 않고 검색에 사용할 쟁점을 정리합니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    primary_type: Literal[
        "음식 독점", "약속 지각", "빌린 물건 반납 지연", "약속·합의 위반", "거짓말·사실 은폐",
        "책임 회피", "배려 부족·이기적 행동", "업무 태만·부주의", "소통 부족", "신뢰 훼손",
        "부적절한 언행", "타인의 자산·권리 침해", "시간·일정 관리 실패", "기타 사건", "사건 아님",
    ]
    secondary_types: list[str]
    core_issue: str
    search_query: str


class Selection(BaseModel):
    """선택한 근거의 원문 구절과 응용한 대책입니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    paragraph: StrictInt | None
    match_type: Literal["direct", "principle", "none"]
    quote: str
    principle: str
    application: str


def analyze(state: State) -> dict:
    """검색 전 사과할 행동과 잘못의 유형을 분석합니다."""
    if (ROOT / ".env").is_file():
        load_dotenv(ROOT / ".env")
    model = ChatUpstage(model=MODEL_NAME, temperature=0).with_structured_output(
        Analysis, method="json_schema", strict=True
    )
    prompt = (ROOT / "prompts/analyzer.md").read_text(encoding="utf-8")
    result = model.invoke([("system", prompt), ("human", state["incident"])])
    if not isinstance(result, Analysis):
        raise ValueError("사건 분석 결과를 확인해 주세요.")
    is_case = result.primary_type != "사건 아님"
    if is_case and not (result.core_issue and result.search_query):
        raise ValueError("사건 검색어가 비어 있습니다.")
    return {"incident_analysis": {**result.model_dump(), "is_apology_case": is_case}}


def select_case(state: State) -> dict:
    """후보에서 실제로 인용할 수 있는 구절이 있는 사례만 선택합니다."""
    candidates = []
    for item in state["candidates"]:
        fields = [
            part for part in item["text"].split(" | ")
            if part.startswith(("유형:", "사건:", "논란 행동:", "상대방에게 미친 영향:", "사과문 구성:", "수습책:"))
        ]
        candidates.append({"paragraph": item["paragraph"], "text": " | ".join(fields) or item["text"]})
    data = {"incident": state["incident"], "analysis": state["incident_analysis"], "candidates": candidates}
    prompt = (ROOT / "prompts/checker.md").read_text(encoding="utf-8")
    model = ChatUpstage(model=MODEL_NAME, temperature=0).with_structured_output(
        Selection, method="json_schema", strict=True
    )
    for _ in range(2):
        result = model.invoke([("system", prompt), ("human", json.dumps(data, ensure_ascii=False))])
        if not isinstance(result, Selection):
            raise ValueError("근거 선택 결과를 확인해 주세요.")
        if result.paragraph is None or result.match_type == "none":
            return {"selected_evidence": None, "case_match": None}
        case = next((c for c in state["candidates"] if c["paragraph"] == result.paragraph), None)
        if not case:
            return {"selected_evidence": None, "case_match": None}
        if (
            len(result.quote) >= 4
            and result.quote in case["text"]
            and result.principle
            and result.application
        ):
            return {"selected_evidence": case, "case_match": result.model_dump(exclude={"paragraph"})}
        data["retry_quote"] = True
    raise ValueError("선택한 원문 구절을 확인할 수 없습니다.")
