# APN · AI 대국민 사과문 생성기

일상 속 실수를 입력하면 가상 사례집에서 근거를 찾아 사과문을 작성합니다. 발표 후 기자와 세 차례 문답을 진행하고, 제출한 답변을 바탕으로 가상 여론 점수와 엔딩을 확인합니다. 보좌관의 비공개 조언과 미제출 답변은 평가에서 제외합니다.

## 실행 방법

Python 3.12와 uv를 준비하고 아래 명령으로 환경을 구성합니다.

```powershell
git clone https://github.com/jungho-personal/sesac-workflow-team1.git
cd sesac-workflow-team1
uv sync --frozen
```

저장소 최상위의 로컬 `.env`에 `UPSTAGE_API_KEY`와 `SUPABASE_DB_URL`을 설정합니다. 팀 공유 DB에는 사례집 60건이 이미 적재되어 있습니다. 별도의 빈 DB에서 처음 테이블을 만들 때만 `uv run python ingest.py`를 실행합니다.

```powershell
uv run streamlit run app.py
```

Streamlit Community Cloud에서는 배포할 브랜치와 `app.py`, Python 3.12를 선택하고 같은 변수 이름으로 Secrets를 설정합니다. 배포 주소는 배포 후 기록합니다.

## 역할과 변경 기록

- h2rwt5dwrb-max는 데이터 적재·검색, 근거 선택, 사과문 작성과 점수 도구를 담당했습니다. [PR #10](https://github.com/jungho-personal/sesac-workflow-team1/pull/10)에서 사례와 임베딩을 갱신했습니다.
- jungho-personal은 상태와 그래프, 기자·보좌관·평가 AI와 화면을 담당했습니다. [PR #11](https://github.com/jungho-personal/sesac-workflow-team1/pull/11)에서 APN 화면을 연결했습니다.
- 시연 점검 중 확인한 연락 누락 추정과 발언 모순 오판에 대응해 발표문 검수와 인용 대조를 추가했습니다. PR별 AI 리뷰 반영 내역은 별도 확인이 필요합니다.

## 실행 흐름

1. 사건 접수 시 `search → check`에서 사건과 가까운 문단을 최대 3개 찾고 행동과 쟁점이 맞는 사례를 하나 고릅니다. 근거가 있으면 `write`에서 초안을 작성하고 검수해 사례집 문단 번호와 함께 표시합니다.
2. 날씨·매출처럼 문서 밖 질문도 유사도 검색 결과는 나올 수 있습니다. 적합한 사례가 없으면 `fallback`에서 지원 사례를 안내하고 발표를 막습니다. 검색이나 모델 호출 오류는 재시도할 수 있습니다.
3. 발표하면 `ask`에서 질문합니다. 요청할 때만 `advise`에서 추천 또는 첨삭합니다. `save_answer`에 저장한 문답이 세 쌍 미만이면 다시 질문하고, 세 쌍이면 `evaluate → score`에서 여섯 항목을 한 번씩 반영합니다. 시작 점수는 50점, 가능한 최고점은 90점입니다.

로컬 검증에서 6건 중 5건은 예상 경로와 일치했고 우산 반납은 작성 재시도 후 완료했습니다. 지각 80점과 피자 90점은 직접 계산한 값과 일치했고, 날씨와 매출 질문은 모두 근거 없음으로 안내했습니다.

[설계와 채점 기준](design.md) · [질문 6개 검증 기록](check_log.md) · [보류한 확장안](TODO.md)

## 제출 전 확인

마친 항목은 `[ ]` 안에 알파벳 `v`를 적어 `[v]`로 바꿉니다.

- [ ] 배포 주소에서 문서 질문에 근거가 붙은 답이 나오고, 문서에 없는 질문에 찾지 못했다고 안내합니다
- [v] check_log.md 에 질문 6개의 표와 답을 대조한 결과가 있습니다
- [ ] 팀원마다 PR 을 하나 이상 열어 AI 코드 리뷰 지적을 확인하고, 맞는 지적은 고쳤습니다
- [ ] base 를 starter 로 둔 리뷰용 PR 을 열었습니다
- [ ] 저장소에 API 키가 없습니다
