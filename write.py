"""선택한 사례를 참고해 패러디 사과문을 작성합니다."""

import json
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, StrictStr

from state import Evidence, State

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "writer.md"
ENV_PATH = Path(__file__).resolve().parent / ".env"
MODEL_NAME = "solar-mini-4-5"


class WriteResult(BaseModel):
    """생성된 사과문과 참고한 내용을 담습니다."""

    draft: StrictStr
    reference_note: StrictStr


def prepare_reference(evidence: Evidence) -> dict[str, str | int]:
    """사례에서 사과문 구성과 수습책만 추려 생성용 근거를 만듭니다."""
    fields: dict[str, str] = {}
    for part in evidence["text"].split(" | "):
        name, separator, value = part.partition(":")
        name = name.strip()
        if separator and name in ("사과문 구성", "수습책"):
            if name in fields or not value.strip():
                raise ValueError("참고 사례의 구성과 수습책을 확인해 주세요.")
            fields[name] = value.strip()
    if fields:
        if len(fields) != 2:
            raise ValueError("참고 사례의 구성과 수습책이 모두 필요합니다.")
        return {
            "paragraph": evidence["paragraph"],
            "apology_structure": fields["사과문 구성"],
            "recovery": fields["수습책"],
        }
    # 항목 구분이 없는 기존 문단도 공통 Evidence 규격에 따라 처리합니다.
    return {"paragraph": evidence["paragraph"], "text": evidence["text"]}


def write(state: State) -> dict:
    """사용자 사건과 선택 근거로 사과문과 참고 설명을 돌려줍니다."""
    evidence = state["selected_evidence"]
    if evidence is None:
        raise ValueError("선택된 근거가 없어 사과문을 작성할 수 없습니다.")
    try:
        if ENV_PATH.is_file():
            load_dotenv(ENV_PATH)
        prompt = PROMPT_PATH.read_text(encoding="utf-8")
        model = ChatUpstage(model=MODEL_NAME, temperature=0.5).with_structured_output(WriteResult)
        payload = json.dumps(
            {"incident": state["incident"], "evidence": prepare_reference(evidence)},
            ensure_ascii=False,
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
