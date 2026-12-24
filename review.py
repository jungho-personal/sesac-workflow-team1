"""발표 전에 사건 원문을 기준으로 사과문을 검수합니다."""

import json
import os
import re
from pathlib import Path

from langchain_upstage import ChatUpstage
from pydantic import BaseModel, ConfigDict

from prompt_style import styled_prompt
from state import Evidence

PROMPT_PATH = Path(__file__).parent / "prompts" / "review.md"


class ReviewResult(BaseModel):
    """검수를 마친 발표문과 실제 참고한 원칙입니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    admission: str
    reflection: str
    prevention: str
    reference_note: str

    @property
    def draft(self) -> str:
        """사실 인정과 고찰, 수습책을 차례대로 묶어 발표문을 구성합니다."""
        return "\n\n".join((self.admission, self.reflection, self.prevention))


def has_unsupported_claim(incident: str, text: str) -> bool:
    """사건에 없는 연락 누락과 이미 끝난 반환의 재약속을 걸러냅니다."""
    if not re.search(r"연락|알리|알렸|알리지|전하|전했|통보|고지|공유|말하|말했|문자|메시지", incident):
        if re.search(
            r"(?:연락|통보|안내|고지|공유|전달|말씀).{0,12}(?:누락|없이|않|못|없었|없어|부족|미흡)|"
            r"(?:알리|알려 드리|알려드리|전하|말하|말씀드리)지\s*(?:않|못)|"
            r"(?:안|못)\s*(?:알렸|연락했|전했|말했)", text
        ):
            return True
    returned = re.search(r"돌려\s*(?:줬|주었|드렸)|반납했|반환했", incident)
    return bool(returned and re.search(r"(?:돌려|전달|반납|반환).{0,12}(?:드리겠|주겠|하겠|드릴게|줄게)", text))


def review_draft(incident: str, evidence: Evidence, draft: str) -> dict[str, str]:
    """사건과 초안을 대조하고 검수된 본문에 원래 사례 번호를 붙입니다."""
    model = ChatUpstage(
        model=os.getenv("UPSTAGE_MODEL", "solar-mini-4-5"), temperature=0.2
    ).with_structured_output(ReviewResult, method="json_schema", strict=True)
    sentences = re.split(r"(?<=[.!?])\s+", draft)
    clean = " ".join(line for line in sentences if not has_unsupported_claim(incident, line))
    data = {"incident": incident, "draft": clean}
    prompt = styled_prompt(PROMPT_PATH, "사과문 작성자")
    for _ in range(3):
        result = model.invoke([("system", prompt), ("human", json.dumps(data, ensure_ascii=False))])
        if not isinstance(result, ReviewResult) or not all(result.model_dump().values()):
            raise ValueError("검수 결과 형식이 올바르지 않습니다.")
        if re.search(r"\[\s*(?:문단|쪽|도구)", result.draft + result.reference_note):
            raise ValueError("검수 결과에 임의의 출처가 포함되었습니다.")
        if has_unsupported_claim(incident, result.draft + "\n" + result.reference_note):
            # 잘못된 진술이 다음 검수의 출발점이 되지 않도록 검수 전 걸러 둔 문장으로 돌아갑니다.
            data = {"incident": incident, "draft": clean, "rebuild": True}
            continue
        if 250 <= len(result.draft) <= 500:
            return {
                "draft": result.draft,
                "reference_note": f"{result.reference_note} 사례집 [문단 {evidence['paragraph']}]",
            }
        data.update(draft=result.draft, previous_length=len(result.draft), target_length=350)
    raise ValueError("발표문의 사실관계 또는 분량을 확인해 주세요.")
