"""APN 가상 기자회견의 사건 접수부터 여론 평가까지 표시합니다."""

import re
import time
from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st
from langgraph.graph.state import CompiledStateGraph

from graph import build_graph
from state import MAX_ROUNDS, State, create_initial_state
from team_tools import SCORES

ASSETS = Path(__file__).parent / "assets"
HEADLINES = (
    "김자반 신제품에 밥 다섯 공기 실종… 밥솥, 긴급 취사 돌입",
    "‘5분만 더’ 외친 직장인, 두 시간 뒤 발견… 알람 7개 침묵",
    "고양이, 12만 원짜리 집 외면… 배송 상자에 장기 입주",
    "한 입만 달라던 친구, 햄버거 절반 확보… 한 입 기준 논란",
    "러닝머신 6개월째 가동 중단… 빨래 건조 실적은 역대 최고",
    "단체 채팅방 8명 전원 ‘아무거나’… 점심 메뉴 협상 결렬",
    "양말 한 짝 또 행방불명… 세탁기 측 ‘들어올 때부터 혼자’",
    "주말 대청소 중 졸업앨범 발견… 작업 3시간째 중단",
    "무료 배송까지 500원… 3만 원 추가 결제에 가계 비상",
    "‘딱 한 판만’ 선언한 게이머, 일출과 함께 기자회견 예고",
)
COMMENTS = (
    (90, "사고는 본인이 쳤는데 박수도 본인이 받네요. 보좌관은 퇴근해도 되겠습니다."),
    (70, "미꾸라지도 한 수 배우러 왔습니다. 이제 약속까지 지키면 완벽하겠네요."),
    (50, "사과문은 뜨거웠는데 민심은 아직 해동 중입니다."),
    (30, "기자들이 노트북을 다시 열었습니다. 내일도 여기서 뵙죠."),
    (0, "보좌관이 방금 이력서 공개 설정을 켰습니다."),
)
STEPS = ("사건 접수", "발표 준비", "기자회견", "여론 결과")
EXAMPLES = {
    "피자 한 조각": "친구들과 피자를 먹다가 마지막 한 조각을 묻지 않고 혼자 먹었습니다.",
    "약속 지각": "친구에게 미리 연락하지 않고 약속에 30분 늦었습니다.",
    "우산 반납 지연": "친구에게 빌린 우산을 약속한 날보다 일주일 늦게 돌려줬습니다.",
}
LABELS = {
    "admission": "잘못 인정", "empathy": "공감 표현", "prevention": "재발 방지",
    "evasion": "책임 회피", "contradiction": "발언 모순", "aggression": "공격적 태도",
}
LOADING = {
    "submit_incident": ("APN  /  사과문 작성 중", "사례를 검토하고 발표문을 준비하고 있습니다.", 2.5),
    "publish": ("APN  /  기자회견 준비 중", "기자단이 첫 질문을 준비하고 있습니다.", 2.5),
    "request_advice": ("비공개  /  보좌관 연결 중", "보좌관이 비공개 답변을 준비하고 있습니다.", 0),
    "submit_answer": ("APN  /  후속 질문 준비 중", "기자가 답변을 확인하고 있습니다.", 0),
    "grading": ("APN  /  여론 집계 중", "세 문답을 종합해 가상 여론을 계산하고 있습니다.", 3),
    "retry": ("APN  /  재시도 중", "실패한 단계부터 다시 진행합니다.", 0),
}


@st.cache_resource
def get_graph() -> CompiledStateGraph:
    """사례집 단일 검색 그래프를 컴파일하고 세션 간에 재사용합니다."""
    return build_graph()


@st.cache_data
def stylesheet(css: str) -> str:
    """배포 환경에서도 로컬 이미지가 보이도록 스타일에 포함합니다."""
    for name in ("press-room.png", "reporter.svg", "advisor.svg"):
        mime = "png" if name.endswith(".png") else "svg+xml"
        data = b64encode((ASSETS / name).read_bytes()).decode("ascii")
        css = css.replace(f"url({name})", f"url(data:image/{mime};base64,{data})")
    return f"<style>{css}</style>"


def reset(incident: str = "") -> None:
    """새 사건을 시작하면서 이전 회견과 입력란을 함께 비웁니다."""
    st.session_state.clear()
    st.session_state.case = create_initial_state()
    st.session_state.incident = incident


def queue(action: str, number: int = 0) -> None:
    """버튼을 누른 시점의 동작과 화면에 표시한 라운드를 기록합니다."""
    st.session_state.pending = (action, number)


def press_topic(incident: str) -> str:
    """입력에 나타난 쟁점으로 방송 제목을 만들고 낯선 사건은 짧게 발췌합니다."""
    text = " ".join(incident.split())
    if re.search(r"빌린|빌렸|빌려|돌려|반납", text):
        item = next((word for word in ("우산", "책", "충전기", "보조배터리", "노트북")
                     if word in text), "빌린 물건")
        return f"{item} 반납 지연 논란" if re.search(r"늦|지연|못 돌려|안 돌려", text) else f"{item} 대여 논란"
    if re.search(r"지각|늦었|늦게|늦은|늦어", text):
        duration = re.search(r"(?:\d+\s*시간\s*)?\d+\s*분|\d+\s*시간|한 시간|두 시간", text)
        delay = duration.group().replace(" ", "") + " " if duration else ""
        event = next((word for word in ("회의", "수업", "출근", "약속") if word in text), "")
        return f"{event} {delay}지각 논란".strip()
    if "마지막" in text or re.search(r"혼자|몰래|독차지", text):
        for food in ("피자", "닭다리", "치킨", "케이크", "만두", "과자", "떡볶이"):
            if food in text:
                return f"마지막 {food}의 행방" if "마지막" in text else f"{food} 독식 논란"
    if "codex" in text.lower() and "claude" in text.lower():
        return "코드 리뷰 도구 변경 논란"
    excerpt = re.split(r"[.!?。]", text, maxsplit=1)[0] or text
    return excerpt if len(excerpt) <= 28 else excerpt[:27].rstrip() + "…"


def run_action() -> None:
    """명시적으로 요청된 동작만 한 번 실행하고 결과를 세션에 보관합니다."""
    session = st.session_state
    pending = session.pop("pending", None)
    if not pending:
        return
    action, number = pending
    state = session.case.copy()
    state["action"] = action
    if action == "submit_incident":
        state["incident"] = session.incident.strip()
        if not state["incident"]:
            st.warning("사건을 입력하거나 예시를 선택해 주세요.")
            return
    if action in ("request_advice", "submit_answer"):
        if number != len(state["interview_history"]) + 1:
            return
        answer = session[f"answer_{number}"]
        if action == "request_advice":
            session.advised_text = answer
            state["answer_draft"] = answer
        else:
            if not answer.strip():
                st.warning("공식 답변을 입력해 주세요.")
                return
            state.update(final_answer=answer, submitted_round=number)
    phase = action
    if action == "submit_answer" and number == MAX_ROUNDS:
        phase = "grading"
    elif action == "retry":
        failed = state["node_history"][-1]
        if failed in ("evaluate", "score"):
            phase = "grading"
        elif failed == "ask":
            phase = "submit_answer" if state["interview_history"] else "publish"
        elif failed in ("analyze", "search", "check", "write"):
            phase = "submit_incident"
    label, message, minimum = LOADING[phase]
    overlay = st.empty()
    overlay.html(f"""<div class="broadcast-wait" role="status">
        <div class="wait-card"><strong>{label}</strong>{message}
        <div class="wait-track"></div></div></div>""")
    started = time.monotonic()
    try:
        session.case = get_graph().invoke(state)
        # 실제 호출 시간도 포함하고 오류나 근거 부족 안내는 지연하지 않습니다.
        if minimum and not session.case["error"] and not session.case["message"]:
            time.sleep(max(0, minimum - (time.monotonic() - started)))
    finally:
        overlay.empty()
    if action == "submit_answer":
        session.pop("advised_text", None)


def apply_answer(number: int) -> None:
    """첨삭 이후 원문이 달라지지 않았을 때만 추천 답변을 복사합니다."""
    session = st.session_state
    key = f"answer_{number}"
    if session.get(key) == session.get("advised_text") and session.case["recommended_answer"]:
        session[key] = session.case["recommended_answer"]
        session.pop("advised_text", None)


def header(step: int) -> None:
    """현재 단계를 강조한 방송국 상단 표시줄을 그립니다."""
    tabs = "".join(
        f'<span class="{"active" if n == step else ""}"><b>0{n}</b>{name}</span>'
        for n, name in enumerate(STEPS, 1)
    )
    st.html(f"""<div class="mast"><div class="mast-inner">
        <div class="brand"><strong>APN</strong> AI 대국민 사과문 생성기</div>
        <nav aria-label="진행 단계">{tabs}</nav><div class="air">ON AIR</div>
        </div></div>""")


def intake() -> None:
    """사건 설명과 지원 사례를 입력받습니다."""
    items = "".join(f"<li>{escape(item)}</li>" for item in HEADLINES)
    st.html(f"""<div class="breaking"><div class="wire">
        <b>속보</b><div class="wire-window"><ul style="--count:{len(HEADLINES)}">{items}</ul></div>
        </div></div><div class="scene"><div class="splash">
        <div class="kicker"><b>가상 기자회견</b> APN SPECIAL REPORT</div>
        <div class="headline">오늘의 속보는<br>당신입니다<i></i></div>
        <div class="slogan">사고는 당신이 치고, 수습은 AI가 합니다.</div>
        </div></div>""")
    with st.container(key="entry"):
        st.html('<div class="section-title">무슨 일이 있었나요?</div>')
        field, submit = st.columns([3.5, 1], vertical_alignment="center")
        field.text_area("사건 설명", key="incident", height=76, max_chars=300,
                        placeholder="사과하고 싶은 상황을 한두 문장으로 들려주세요.",
                        label_visibility="collapsed")
        submit.button("사과문 작성하기  →", type="primary", width="stretch",
                      on_click=queue, args=("submit_incident",))
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.html('<span class="muted">예시로 시작하기</span>', width="content")
            for label, text in EXAMPLES.items():
                st.button(label, on_click=reset, args=(text,))
    st.html('<div class="flow">AI 사과문 작성　 →　 3라운드 기자회견　 →　 가상 여론 평가</div>')


def paragraphs(text: str, *, statement: bool = False) -> str:
    """기존 줄바꿈을 존중하고 화면에 표시할 문장만 짧은 단락으로 묶습니다."""
    blocks: list[str] = []
    for line in text.strip().splitlines():
        group: list[str] = []
        for sentence in re.split(r"(?<=[.!?。！？])\s+", line.strip()):
            if not sentence:
                continue
            transition = sentence.startswith(("앞으로", "다음부터", "지금부터", "우선", "다시 한번", "다시 한 번"))
            if group and (not statement or transition or len(group) >= 2 or len(group[0]) > 75):
                blocks.append(" ".join(group))
                group = []
            group.append(sentence)
        if group:
            blocks.append(" ".join(group))
    return "".join(f'<div class="passage">{escape(block)}</div>' for block in blocks)


def cited_text(text: str) -> str:
    """AI가 인용한 문서와 문단 번호를 본문 아래에 따로 표시합니다."""
    citation = re.search(r"\s*((?:(?:사례집|사과 전략)\s*)?\[문단 \d+\])\s*$", text)
    if not citation:
        return paragraphs(text)
    return paragraphs(text[:citation.start()]) + f'<div class="citation">{escape(citation[1])}</div>'


def document(name: str, paragraph: int, text: str) -> None:
    """항목형 문서는 이름과 내용을 분리하고 일반 문서는 원문 그대로 보여 줍니다."""
    rows = []
    for part in text.split(" | "):
        label, separator, body = part.partition(": ")
        if not separator or len(label) > 24:
            rows = []
            break
        rows.append(f"<dt>{escape(label)}</dt><dd>{escape(body)}</dd>")
    content = (f'<dl class="fields">{"".join(rows)}</dl>' if len(rows) > 1
               else f'<div class="verbatim">{escape(text)}</div>')
    st.html(f'<div class="reading"><b>{escape(name)} [문단 {paragraph}]</b>{content}</div>')


def sources(state: State) -> None:
    """선택한 문서별 문단 번호와 원문을 펼쳐 볼 수 있게 합니다."""
    with st.expander("참고 근거와 원문"):
        match = state.get("case_match")
        if match and match["match_type"] == "principle":
            for label, value in (
                ("사례집 원문 발췌", match["quote"]),
                ("참고한 원칙", match["principle"]),
                ("이번 사건에 맞춘 제안", match["application"]),
            ):
                st.html(f'<div class="reading note"><b>{label}</b>{paragraphs(value)}</div>')
        if state["reference_note"]:
            st.html(f'<div class="reading note"><b>사과문에 반영한 내용</b>{cited_text(state["reference_note"])}</div>')
        case = state["selected_evidence"]
        if case:
            document("사례집", case["paragraph"], case["text"])
        for item in state.get("selected_strategies", []):
            document("사과 전략", item["paragraph"], item["text"])


def transcript(state: State) -> None:
    """발표문과 제출이 끝난 공개 문답만 보여 줍니다."""
    with st.expander("발표문과 공개 문답 보기"):
        st.html(f'<div class="reading"><b>발표문</b>{paragraphs(state["published_statement"], statement=True)}</div>')
        for turn in state["interview_history"]:
            st.html(f"""<div class="reading exchange">
                <b>{turn['round_number']}차 기자 질문</b>{cited_text(turn['question'])}
                <div class="reply"><b>공식 답변</b><div class="verbatim">{escape(turn['answer'])}</div></div>
                </div>""")


def briefing(state: State) -> None:
    """비공개 초안과 발표 여부를 선택하는 화면을 표시합니다."""
    st.html('<div class="banner"><small>PRIVATE BRIEFING</small>발표 전 최종 점검</div>')
    with st.container(key="brief"):
        st.html('<div class="paper-title">대국민 사과문</div>')
        st.html(f'<div class="reading statement">{paragraphs(state["draft"], statement=True)}</div>')
        sources(state)
        st.html('<div class="muted">아직 비공개입니다. 발표하면 이 사과문을 바탕으로 기자의 질문이 시작됩니다.</div>')
        left, right = st.columns(2)
        left.button("사건 다시 입력", on_click=reset, args=(state["incident"],), width="stretch")
        right.button("기자회견 시작", type="primary", on_click=queue, args=("publish",), width="stretch")


def conference(state: State) -> None:
    """공식 답변과 선택적인 비공개 보좌관 도움을 구분합니다."""
    number = len(state["interview_history"]) + 1
    st.html(f'<div class="banner"><small>LIVE　 /　 ROUND {min(number, MAX_ROUNDS)} OF {MAX_ROUNDS}</small>'
            f'‘{escape(press_topic(state["incident"]))}’ 긴급 기자회견</div>')
    if state["reporter_question"]:
        public, private = st.columns([1.7, 1])
        with public.container(key="public"):
            st.html('<div class="person reporter">한서진 기자<small>APN 사회부</small></div>')
            st.html(f'<div class="question">{cited_text(state["reporter_question"])}</div>')
            answer = st.text_area("나의 답변", key=f"answer_{number}", height=130,
                                  placeholder="기자에게 전할 답변을 작성하세요.")
            with st.container(horizontal=True, horizontal_alignment="distribute"):
                st.button("보좌관 도움 요청", key=f"help_{number}", on_click=queue,
                          args=("request_advice", number))
                st.button("공식 답변 제출", key=f"send_{number}", type="primary",
                          on_click=queue, args=("submit_answer", number))
        with private.container(key="private"):
            st.html('<div class="person advisor">강도윤 보좌관<small>위기대응실 · 비공개</small></div>')
            if state["advice"] and answer == st.session_state.get("advised_text"):
                st.html(f'<div class="reading">{cited_text(state["advice"])}</div>')
                st.html(f'<div class="reading recommendation"><b>추천 답변</b>{paragraphs(state["recommended_answer"])}</div>')
                st.button("추천 답변 적용하기", key=f"apply_{number}", on_click=apply_answer,
                          args=(number,), width="stretch")
            else:
                st.html('<div class="reading"><b>답변이 막히셨나요?</b>빈칸에서 요청하면 답변을 추천합니다.<br>작성 중인 글이 있으면 첨삭해 드립니다.</div>')
            st.html('<div class="muted">조언은 공개되지 않습니다. 추천을 적용해도 직접 제출하기 전까지 수정할 수 있습니다.</div>')
    transcript(state)
    sources(state)


def result(state: State) -> None:
    """계산 도구가 확정한 점수와 항목별 판정 근거를 표시합니다."""
    st.html('<div class="banner"><small>APN　 /　 REPORT</small>기자회견 종료</div>')
    left, right = st.columns(2)
    with left.container(key="summary"):
        st.html(f"""<div class="score">가상 여론 [도구]<strong>{state['score']}점</strong>
                시작 50점 · 최대 90점<div>{escape(state['ending'])}</div></div>""")
        comment = next(line for threshold, line in COMMENTS if state["score"] >= threshold)
        st.html(f'<div class="comment"><b>APN 한줄평</b>{comment}</div>')
        st.button("새 사건 시작하기", type="primary", on_click=reset, width="stretch")
    with right.container(key="grades"):
        st.html('<div class="section-title">항목별 여론 변화</div>')
        for key, label in LABELS.items():
            judgment = state["evaluation"][key]
            delta = f"{SCORES[key]:+d}" if judgment["value"] else "0"
            with st.expander(f"{label}　{delta}점"):
                reason = judgment["reason"]
                quote, separator, explanation = reason.partition("” — ")
                if separator:
                    st.html(f'<div class="reading"><div class="quote">{escape(quote)}”</div>'
                            f'<b>판정 이유</b>{paragraphs(explanation)}</div>')
                else:
                    st.text(reason or "해당 항목이 확인되지 않았습니다.")
        st.html('<div class="muted">각 항목은 한 번만 반영하며 최종 점수는 0점 아래로 내려가지 않습니다.</div>')
    transcript(state)
    sources(state)


def main() -> None:
    """세션 상태에 맞는 화면과 실제 노드 및 도구 기록을 표시합니다."""
    st.set_page_config(page_title="APN | AI 대국민 사과문 생성기", page_icon="🎙️", layout="wide")
    st.html(stylesheet((ASSETS / "app.css").read_text(encoding="utf-8")))
    if "case" not in st.session_state:
        reset()
    run_action()
    state = st.session_state.case
    if state["score"] is not None:
        header(4)
        result(state)
    elif state["published_statement"]:
        header(3)
        conference(state)
    elif state["draft"]:
        header(2)
        briefing(state)
    else:
        header(1)
        intake()
    edited = not state["draft"] and state["incident"] != st.session_state.get("incident", "").strip()
    if state["message"] and not edited:
        failed = state["node_history"][-1]
        if state["error"] and failed == "ask":
            saved = len(state["interview_history"])
            note = f"{saved}차 답변은 저장됐습니다." if saved else "발표문은 저장됐습니다."
            st.warning(f"{note} {saved + 1}차 질문 생성에 실패했습니다. 질문만 다시 요청해 주세요.")
        elif state["error"] and failed == "evaluate":
            st.warning(f"세 답변은 저장됐습니다. 여론 평가 단계에서 문제가 발생했습니다. {state['message']}")
        else:
            st.warning(state["message"])
        if state["node_history"][-1] == "fallback":
            with st.expander("지원 사례 보기"):
                for label, text in EXAMPLES.items():
                    st.text(f"{label}　{text}")
        if state["error"] and state["node_history"][-1] != "advise":
            st.button("실패한 단계 다시 시도", on_click=queue, args=("retry",))
        if state["published_statement"]:
            st.button("새 사건 시작하기", on_click=reset)
    if state["node_history"]:
        with st.expander("실행 노드와 호출 도구"):
            for label, items in (("지난 노드", state["node_history"]), ("호출 도구", state["tool_history"])):
                path = " → ".join(escape(item) for item in items) or "없음"
                st.html(f'<div class="reading"><b>{label}</b>{path}</div>')
    st.html('<div class="footer">APN　 /　 가상 기자회견 시뮬레이션</div>')


if __name__ == "__main__":
    main()
