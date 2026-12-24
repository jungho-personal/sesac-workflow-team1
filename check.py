"""검색된 후보에서 사건의 행동과 쟁점에 맞는 근거를 고릅니다."""

import json
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, StrictInt

from state import State

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "checker.md"
ENV_PATH = Path(__file__).resolve().parent / ".env"
MODEL_NAME = "solar-mini-4-5"


class CheckResult(BaseModel):
    """모델이 선택한 문단 번호 또는 근거 없음입니다."""

    paragraph: StrictInt | None


def check(state: State) -> dict:
    """후보 가운데 적합한 원문 하나를 고르거나 근거 없음을 돌려줍니다."""
    candidates = state["candidates"]
    if not candidates:
        return {"selected_evidence": None}
    try:
        if ENV_PATH.is_file():
            load_dotenv(ENV_PATH)
        prompt = PROMPT_PATH.read_text(encoding="utf-8")
        model = ChatUpstage(model=MODEL_NAME, temperature=0).with_structured_output(CheckResult)
        payload = json.dumps(
            {"incident": state["incident"], "candidates": candidates}, ensure_ascii=False
        )
        result = model.invoke([SystemMessage(content=prompt), HumanMessage(content=payload)])
        if not isinstance(result, CheckResult):
            raise ValueError("근거 선택 결과의 형식이 올바르지 않습니다.")
    except Exception:
        # 호출 실패를 근거 부족으로 바꾸지 않아 재시도 안내와 구분합니다.
        raise RuntimeError("사건 분석에 실패했습니다. 다시 시도해 주세요.") from None

    for candidate in candidates:
        if candidate["paragraph"] == result.paragraph:
            return {"selected_evidence": candidate}
    return {"selected_evidence": None}
