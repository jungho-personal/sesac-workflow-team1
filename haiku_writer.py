"""동일한 기업 공식 입장문 지침으로 Claude와 Solar를 비교합니다."""

import json
import os
import re
from pathlib import Path

from review import ReviewResult, has_unsupported_claim
from state import State
from write import prepare_reference

MODEL_NAME = "claude-haiku-5-5"
PROMPT_PATH = Path(__file__).parent / "prompts" / "haiku_writer.md"
MOTIVE_PATTERNS = (r"잊|깜[빡박]|까먹|망각|잃어버", r"먹고\s*싶|식욕|욕심|탐나", r"착각|혼동")


def write_apology(state: State) -> dict[str, str]:
    """선택된 사례의 구성과 수습책을 참고해 세 단락의 발표문을 작성합니다."""
    evidence = state["selected_evidence"]
    if not evidence:
        raise ValueError("선택한 사례가 필요합니다.")
    if os.getenv("APN_WRITER") == "solar-corporate":
        from langchain_upstage import ChatUpstage

        model = ChatUpstage(
            model="solar-mini-4-5", max_tokens=3000, timeout=60, max_retries=1
        ).with_structured_output(ReviewResult, method="json_schema", strict=True)
    else:
        if not os.getenv("ANTHROPIC_API_KEY"):
            return {"error": "model_error", "message": "ANTHROPIC_API_KEY 설정을 확인해 주세요."}
        from langchain_anthropic import ChatAnthropic

        model = ChatAnthropic(
            model=MODEL_NAME, max_tokens=3000, timeout=60, max_retries=1
        ).with_structured_output(ReviewResult, method="json_schema")
    incident = state["incident"]
    data = {"incident": incident, "reference": prepare_reference(evidence)}
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    for _ in range(3):
        result = model.invoke([("system", prompt), ("human", json.dumps(data, ensure_ascii=False))])
        if not isinstance(result, ReviewResult) or not all(result.model_dump().values()):
            raise ValueError("발표문 형식이 올바르지 않습니다.")
        text = result.draft + "\n" + result.reference_note
        invented_motive = any(
            re.search(pattern, result.reflection) and not re.search(pattern, incident)
            for pattern in MOTIVE_PATTERNS
        )
        if invented_motive or re.search(r"\[\s*(?:문단|쪽|도구)", text) or has_unsupported_claim(incident, text):
            data["recheck_facts"] = True
            continue
        if 250 <= len(result.draft) <= 500:
            return {
                "draft": result.draft,
                "reference_note": f"{result.reference_note} 사례집 [문단 {evidence['paragraph']}]",
            }
        data["previous_length"] = len(result.draft)
    raise ValueError("발표문의 사실관계 또는 분량을 확인해 주세요.")
