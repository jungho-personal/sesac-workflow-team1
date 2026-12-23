"""선택한 사례를 참고해 패러디 사과문을 작성합니다."""

import json
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, StrictStr

from state import State

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "writer.md"
ENV_PATH = Path(__file__).resolve().parent / ".env"
MODEL_NAME = "solar-mini-4-5"


class WriteResult(BaseModel):
    """생성된 사과문과 참고한 내용을 담습니다."""

    draft: StrictStr
    reference_note: StrictStr


def write(state: State) -> dict:
    """사용자 사건과 선택 근거로 사과문과 참고 설명을 돌려줍니다."""
    evidence = state["selected_evidence"]
    if evidence is None:
        raise ValueError("선택된 근거가 없어 사과문을 작성할 수 없습니다.")
    try:
        if ENV_PATH.is_file():
            load_dotenv(ENV_PATH)
        prompt = PROMPT_PATH.read_text(encoding="utf-8")
        model = ChatUpstage(model=MODEL_NAME, temperature=0.3).with_structured_output(WriteResult)
        payload = json.dumps(
            {"incident": state["incident"], "evidence": evidence}, ensure_ascii=False
        )
        result = model.invoke([SystemMessage(content=prompt), HumanMessage(content=payload)])
        if not isinstance(result, WriteResult):
            raise ValueError("사과문 결과의 형식이 올바르지 않습니다.")
        draft, note = result.draft.strip(), result.reference_note.strip()
        if not draft or not note or re.search(r"\[문단\s*\d+\]", draft + note):
            raise ValueError("사과문 또는 참고 설명을 확인해 주세요.")
    except Exception:
        raise RuntimeError("사과문 작성에 실패했습니다. 다시 시도해 주세요.") from None
    return {"draft": draft, "reference_note": f"{note} [문단 {evidence['paragraph']}]"}
