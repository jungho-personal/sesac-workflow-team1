"""사건 제출부터 기자회견 채점까지 사용자 행동별로 실행하는 그래프입니다."""

from collections.abc import Callable

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from state import MAX_ROUNDS, Evaluation, Evidence, InterviewTurn, State, create_initial_state

FALLBACK_MESSAGE = (
    "사례집과 사과 전략에서 이 상황에 맞는 근거를 찾지 못했습니다. ‘지원 사례 보기’를 "
    "참고해 어떤 행동을 했고 상대방과 어떤 약속이나 기대가 있었는지 적어 주세요."
)
NOT_INCIDENT_MESSAGE = (
    "사과할 상황을 적어 주세요. 예를 들어 팀과 합의한 도구를 바꾸고 알리지 않은 일을 설명할 수 있어요."
)
ENDINGS = (
    (90, "🏆 위기를 기회로 만든 사과의 신"),
    (70, "👏 성공적인 이미지 회복"),
    (50, "😐 여전히 싸늘한 민심"),
    (30, "🔥 사과문에 대한 사과문 필요"),
    (0, "💀 보좌관 사직서 제출"),
)
Node = Callable[[State], dict]


def has_evidence(state: State) -> bool:
    """사례와 전략 중 하나라도 선택됐는지 확인합니다."""
    return bool(state["selected_evidence"] or state["selected_strategies"])


def route_retry(state: State) -> str:
    """실패한 단계의 입력이 남아 있을 때만 해당 노드에서 재개합니다."""
    if not state["error"] or not state["node_history"]:
        return END

    failed = state["node_history"][-1]
    completed = len(state["interview_history"])
    if not completed and not state["published_statement"] and state["incident"].strip():
        if failed == "analyze":
            return "analyze"
        if failed == "search" and state["incident_analysis"]:
            return "search"
        if failed == "check" and (state["candidates"] or state["strategy_candidates"]):
            return "check"
        if failed == "write" and has_evidence(state):
            return "write"
    if failed == "ask" and completed < MAX_ROUNDS and not state["reporter_question"]:
        return "ask"
    if completed == MAX_ROUNDS:
        if failed == "evaluate":
            return "evaluate"
        if failed == "score" and valid_evaluation(state["evaluation"]):
            return "score"
    return END


def route_action(state: State) -> str:
    """현재 단계에서 가능한 행동만 실행하고 나머지는 호출 없이 종료합니다."""
    action = state["action"]
    if action == "submit_incident":
        return "analyze" if state["incident"].strip() else END
    if state["score"] is not None:
        return END
    if action == "retry":
        return route_retry(state)
    completed = len(state["interview_history"])
    if completed >= MAX_ROUNDS:
        return END
    if action == "publish" and not completed and not state["reporter_question"]:
        return "ask" if state["draft"].strip() and has_evidence(state) else END
    if state["published_statement"] and state["reporter_question"].strip():
        if action == "request_advice":
            return "advise"
        # 같은 문장도 다른 질문의 답일 수 있으므로 제출 당시의 라운드로 구분합니다.
        submitted = state.get("submitted_round")
        if (
            action == "submit_answer"
            and type(submitted) is int
            and submitted == completed + 1
            and state["final_answer"].strip()
        ):
            return "save_answer"
    return END


def tracked(name: str, node: Node) -> Node:
    """실패한 호출도 기록하고 이전 실행의 오류와 안내를 지웁니다."""

    def run(state: State) -> dict:
        """입력 세션을 직접 변경하지 않고 실행 결과와 기록을 반환합니다."""
        current = state.copy()
        new_incident = name == "analyze" and state["action"] == "submit_incident"
        if new_incident:
            current = create_initial_state()
            current["incident"] = state["incident"].strip()
            current["action"] = "submit_incident"
        current["error"] = None
        current["message"] = ""
        current["tool_history"] = current["tool_history"].copy()
        history = [*current["node_history"], name]
        try:
            result = node(current)
        except ImportError:
            # 모듈 설치나 연결 문제는 모델 호출 실패와 구분합니다.
            raise
        except Exception:
            if name == "search":
                result = {
                    "error": "search_error",
                    "message": "검색에 실패했습니다. 다시 시도해 주세요.",
                }
            elif name == "score":
                result = {
                    "error": "evaluation_format_error",
                    "message": "채점에 실패했습니다. 점수 계산을 다시 시도해 주세요.",
                }
            else:
                result = {
                    "error": "model_error",
                    "message": "AI 호출에 실패했습니다. 다시 시도해 주세요.",
                }
        if name == "advise":
            # 입력란 원본은 화면에서 관리하고 실패한 재요청에 이전 추천을 남기지 않습니다.
            result["answer_draft"] = ""
            if result.get("error"):
                result.update(advice="", recommended_answer="")
        if name == "ask":
            # 첫 질문 생성에 실패해도 발표한 문장은 재시도에 그대로 사용합니다.
            result["published_statement"] = current["published_statement"]
        return {
            **(current if new_incident else {}),
            "error": None,
            "message": "",
            **result,
            "node_history": history,
            "tool_history": current["tool_history"],
        }

    return run


def analyze(state: State) -> dict:
    """사건을 분석하고 분기와 전략 검색에 필요한 값을 확인합니다."""
    import check

    if not hasattr(check, "analyze"):
        return {"error": "model_error", "message": "사건 분석 함수가 아직 연결되지 않았습니다."}
    result = check.analyze(state)
    if result.get("error"):
        return result
    analysis = result.get("incident_analysis")
    if not isinstance(analysis, dict) or type(analysis.get("is_apology_case")) is not bool:
        raise ValueError("사과 대상 여부를 확인할 수 없습니다.")
    query = analysis.get("search_query")
    if analysis["is_apology_case"] and (not isinstance(query, str) or not query.strip()):
        raise ValueError("전략 검색어가 비어 있습니다.")
    return {"incident_analysis": analysis}


def route_analysis(state: State) -> str:
    """사과할 사건만 검색하고 분석 오류와 범위 밖 입력을 구분합니다."""
    analysis = state["incident_analysis"]
    if state["error"] or analysis is None:
        return END
    return "search" if analysis["is_apology_case"] else "fallback"


def search(state: State) -> dict:
    """사건 원문과 전략 검색어로 각각 검색하고 두 호출이 성공하면 함께 저장합니다."""
    import retrieval

    analysis = state["incident_analysis"]
    if analysis is None:
        raise ValueError("사건 분석 결과가 필요합니다.")
    if not hasattr(retrieval, "search_strategies"):
        return {"error": "search_error", "message": "전략 검색 함수가 아직 연결되지 않았습니다."}

    state["tool_history"].append("search_documents")
    cases = retrieval.search_documents(state["incident"], 3)
    state["tool_history"].append("search_strategies")
    strategies = retrieval.search_strategies(analysis["search_query"].strip(), 3)
    return {"candidates": cases, "strategy_candidates": strategies}


def restore_evidence(selected: object, candidates: list[Evidence]) -> Evidence | None:
    """문서별 후보에서 선택한 번호의 원문만 복원합니다."""
    number = selected.get("paragraph") if isinstance(selected, dict) else None
    if type(number) is not int or number < 1:
        return None
    return next((item for item in candidates if item["paragraph"] == number), None)


def check(state: State) -> dict:
    """선택된 번호를 검색 후보와 대조하고 원문을 복원합니다."""
    if not state["candidates"] and not state["strategy_candidates"]:
        return {"selected_evidence": None, "selected_strategies": []}
    from check import check as select_evidence

    result = select_evidence(state)
    if result.get("error"):
        return result
    case = restore_evidence(result.get("selected_evidence"), state["candidates"])
    strategies: list[Evidence] = []
    for selected in result.get("selected_strategies", []):
        item = restore_evidence(selected, state["strategy_candidates"])
        if item and item not in strategies:
            strategies.append(item)
            if len(strategies) == 2:
                break
    return {"selected_evidence": case, "selected_strategies": strategies}


def fallback(state: State) -> dict:
    """사과 대상이 아닌 입력과 두 문서 모두 근거가 없는 경우를 구분합니다."""
    analysis = state["incident_analysis"]
    if analysis and not analysis["is_apology_case"]:
        return {"message": NOT_INCIDENT_MESSAGE}
    return {"message": FALLBACK_MESSAGE}


def write(state: State) -> dict:
    """선택한 근거를 바탕으로 초안과 참고 내용을 작성합니다."""
    from write import write as write_draft

    return write_draft(state)


def ask(state: State) -> dict:
    """확정된 발표문과 이전 문답을 바탕으로 이번 질문을 생성합니다."""
    from reporter import ask as ask_reporter

    state["published_statement"] = state["published_statement"] or state["draft"]
    return ask_reporter(state)


def save_answer(state: State) -> dict:
    """공개 문답 한 쌍을 확정하고 이번 라운드의 입력과 비공개 추천을 비웁니다."""
    history = state["interview_history"]
    turn: InterviewTurn = {
        "round_number": len(history) + 1,
        "question": state["reporter_question"],
        "answer": state["final_answer"].strip(),
    }
    return {
        "interview_history": [*history, turn],
        "reporter_question": "",
        "submitted_round": None,
        "final_answer": "",
        "answer_draft": "",
        "advice": "",
        "recommended_answer": "",
    }


def route_saved_answer(state: State) -> str:
    """문답이 모두 모이면 평가하고 그 전에는 다음 질문을 생성합니다."""
    if state["error"]:
        return END
    return "evaluate" if len(state["interview_history"]) == MAX_ROUNDS else "ask"


def advise(state: State) -> dict:
    """보좌관의 비공개 추천을 요청합니다."""
    from advisor import advise as request_advice

    return request_advice(state)


def valid_evaluation(evaluation: Evaluation) -> bool:
    """여섯 항목의 불리언 판정과 참인 항목의 근거를 확인합니다."""
    if not isinstance(evaluation, dict) or set(evaluation) != set(Evaluation.__annotations__):
        return False
    for item in evaluation.values():
        if not isinstance(item, dict) or type(item.get("value")) is not bool:
            return False
        reason = item.get("reason")
        if not isinstance(reason, str) or (item["value"] and not reason.strip()):
            return False
    return True


def evaluate(state: State) -> dict:
    """공개된 맥락과 제출한 답변만 전달하고 채점 가능한지 검사합니다."""
    from evaluator import evaluate as evaluate_answer

    public = create_initial_state()
    public.update(
        incident=state["incident"],
        published_statement=state["published_statement"],
        interview_history=state["interview_history"],
    )
    result = evaluate_answer(public)
    if result.get("error"):
        return {**result, "evaluation": {}}
    if not valid_evaluation(result.get("evaluation", {})):
        return {
            "evaluation": {},
            "error": "evaluation_format_error",
            "message": "평가 항목이나 판단 근거가 올바르지 않습니다. 평가를 다시 시도해 주세요.",
        }
    return result


def score(state: State) -> dict:
    """검증된 판정값만 계산 도구로 보내고 점수에 맞는 엔딩을 선택합니다."""
    from team_tools import calculate_reaction

    values = {key: item["value"] for key, item in state["evaluation"].items()}
    state["tool_history"].append("calculate_reaction")
    points = calculate_reaction(values)
    if type(points) is not int or not 0 <= points <= 100:
        raise ValueError("점수는 0에서 100 사이의 정수여야 합니다.")
    ending = next(title for minimum, title in ENDINGS if points >= minimum)
    return {"score": points, "ending": ending}


def route_evidence(state: State) -> str:
    """근거가 없을 때만 문서 밖 안내로 이동합니다."""
    if state["error"]:
        return END
    return "write" if has_evidence(state) else "fallback"


def build_graph() -> CompiledStateGraph:
    """한 번의 사용자 행동을 처리하는 그래프를 컴파일합니다."""
    graph = StateGraph(State)
    for node in (analyze, search, check, write, fallback, ask, advise, save_answer, evaluate, score):
        graph.add_node(node.__name__, tracked(node.__name__, node))
    graph.add_conditional_edges(
        START,
        route_action,
        ["analyze", "search", "check", "write", "ask", "advise", "save_answer", "evaluate", "score", END],
    )
    graph.add_conditional_edges("analyze", route_analysis, ["search", "fallback", END])
    graph.add_conditional_edges(
        "search", lambda s: END if s["error"] else "check", ["check", END]
    )
    graph.add_conditional_edges("check", route_evidence, ["write", "fallback", END])
    graph.add_conditional_edges("save_answer", route_saved_answer, ["ask", "evaluate", END])
    graph.add_conditional_edges(
        "evaluate", lambda s: END if s["error"] else "score", ["score", END]
    )
    for name in ("write", "fallback", "ask", "advise", "score"):
        graph.add_edge(name, END)
    return graph.compile()


if __name__ == "__main__":
    print(build_graph().get_graph().draw_mermaid())
