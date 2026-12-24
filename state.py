"""사과문 작성과 기자회견 그래프에서 공유하는 사건 상태입니다."""

from typing import Literal, TypedDict

MAX_ROUNDS = 3


class InterviewTurn(TypedDict):
    """사용자가 제출해 확정된 공개 문답 한 쌍입니다."""

    round_number: int
    question: str
    answer: str


class IncidentAnalysis(TypedDict):
    """사과 대상 여부와 전략 검색에 사용할 사건 분석 결과입니다."""

    is_apology_case: bool
    primary_type: str
    secondary_types: list[str]
    core_issue: str
    search_query: str


class CaseMatch(TypedDict):
    """원문에서 확인한 근거와 이번 사건에 제안할 대책을 구분합니다."""

    match_type: Literal["direct", "principle"]
    quote: str
    principle: str
    application: str


class Evidence(TypedDict):
    """사례집 또는 사과 전략 문서의 원래 문단 번호와 원문입니다."""

    paragraph: int
    text: str


class Judgment(TypedDict):
    """전체 기자회견의 한 평가 항목에 대한 판정과 근거입니다."""

    value: bool
    reason: str


class Evaluation(TypedDict, total=False):
    """평가 전에는 비어 있고 채점 전에는 여섯 항목을 모두 검증합니다."""

    admission: Judgment
    empathy: Judgment
    prevention: Judgment
    evasion: Judgment
    contradiction: Judgment
    aggression: Judgment


class State(TypedDict):
    """한 사건에 대해 사용자 행동 사이에 유지하는 그래프 상태입니다."""

    action: Literal["", "submit_incident", "publish", "request_advice", "submit_answer", "retry"]
    incident: str
    incident_analysis: IncidentAnalysis | None
    candidates: list[Evidence]
    strategy_candidates: list[Evidence]
    selected_evidence: Evidence | None
    case_match: CaseMatch | None
    selected_strategies: list[Evidence]
    draft: str
    reference_note: str
    published_statement: str
    interview_history: list[InterviewTurn]
    reporter_question: str
    answer_draft: str
    advice: str
    recommended_answer: str
    submitted_round: int | None  # 화면에 질문을 표시할 때 확정한 제출 대상 번호
    final_answer: str
    evaluation: Evaluation
    score: int | None
    ending: str
    message: str
    error: Literal["search_error", "model_error", "evaluation_format_error"] | None
    node_history: list[str]
    tool_history: list[str]


def create_initial_state() -> State:
    """다른 사건이나 세션과 목록 및 사전을 공유하지 않는 초기 상태를 만듭니다."""
    return {
        "action": "",
        "incident": "",
        "incident_analysis": None,
        "candidates": [],
        "strategy_candidates": [],
        "selected_evidence": None,
        "case_match": None,
        "selected_strategies": [],
        "draft": "",
        "reference_note": "",
        "published_statement": "",
        "interview_history": [],
        "reporter_question": "",
        "answer_draft": "",
        "advice": "",
        "recommended_answer": "",
        "submitted_round": None,
        "final_answer": "",
        "evaluation": {},
        "score": None,
        "ending": "",
        "message": "",
        "error": None,
        "node_history": [],
        "tool_history": [],
    }
