"""APN의 공통 문체와 현재 발화자의 지침을 결합합니다."""

import os
from pathlib import Path


def corporate_mode() -> bool:
    """두 비교 모델에 동일한 기업 공식 입장문 문체를 적용합니다."""
    return os.getenv("APN_WRITER") in ("haiku", "solar-corporate")


def styled_prompt(path: Path, role: str) -> str:
    """역할별 예시가 다른 역할의 출력에 섞이지 않도록 해당 절만 가져옵니다."""
    if corporate_mode() and role in ("기자", "여론 평가자"):
        corporate = path.with_name("corporate.md").read_text(encoding="utf-8")
        voice = corporate.split(f"### {role}\n", 1)[1].split("### ", 1)[0]
        return path.read_text(encoding="utf-8") + "\n\n" + voice

    style = path.with_name("style.md").read_text(encoding="utf-8")
    shared, voices = style.split("\n## 역할별 목소리", 1)
    voices, limits = voices.split("\n## 공통 경계", 1)
    intro, *sections = voices.split("\n### ")
    voice = next(section for section in sections if section.startswith(role + "\n"))
    # 문체 예시의 사건과 수량이 실제 답변으로 복제되지 않게 지침만 전달합니다.
    shared = shared.split("## 표현의 강도")[0] + shared[shared.index("## 실제 출력에 적용할 기준"):]
    voice = "\n".join(line for line in voice.splitlines() if not line.startswith(">"))
    # 평가에는 공통 창작 지침을 전달하지 않습니다.
    if role == "여론 평가자":
        return voice + "\n\n" + path.read_text(encoding="utf-8")
    return "\n\n".join((
        path.read_text(encoding="utf-8"),
        shared, intro, "### " + voice, "## 공통 경계" + limits,
    ))
