# APN · AI 대국민 사과문 생성기

일상 속 실수를 입력하면 가상 사례집에서 근거를 찾아 사과문을 작성합니다. 발표 후 기자와 세 차례 문답을 진행하고, 제출한 답변을 바탕으로 가상 여론 점수와 엔딩을 확인합니다. 보좌관의 비공개 조언과 미제출 답변은 평가에서 제외합니다.

APP URL: https://apn-press-production.up.railway.app/

## 실행 방법

Python 3.12와 uv를 준비하고 아래 명령으로 환경을 구성합니다.

```powershell
git clone https://github.com/jungho-personal/sesac-workflow-team1.git
cd sesac-workflow-team1
uv sync --frozen
```

로컬에서는 저장소 최상위 `.env`에 `UPSTAGE_API_KEY`와 `SUPABASE_DB_URL`을 설정합니다. Claude를 사용할 때도 분석과 임베딩에 Upstage 키가 필요합니다. 팀 공유 DB에 사례 60건이 이미 적재되어 있습니다. 별도의 빈 DB에서 처음 테이블을 만들 때만 `uv run python ingest.py`를 실행합니다.

### 사과문 모델 선택

아래 명령은 PowerShell 기준입니다. 실행 중인 앱을 종료한 뒤 원하는 모드의 명령을 실행합니다.

| 모드 | `APN_WRITER` | 실행 방법 |
|---|---|---|
| 기본 Solar | 미설정 | `uv run --frozen streamlit run app.py` |
| 기업 공식 입장문 · Solar | `solar-corporate` | `$env:APN_WRITER = 'solar-corporate'` 설정 후 기본 실행 명령 사용 |
| 기업 공식 입장문 · Claude Haiku 5.5 | `haiku` | 아래 명령 사용 |

Claude 모드는 `ANTHROPIC_API_KEY`가 추가로 필요합니다. `--extra haiku`로 선택 의존성인 `langchain-anthropic`을 포함합니다.

```powershell
$env:APN_WRITER = 'haiku'
uv run --frozen --extra haiku streamlit run app.py
```

두 기업 모드는 같은 사과문 지침과 분량·사실관계 검사를 사용합니다. 사과문 작성 모델만 바뀌며 사건 분석, 근거 선택, 기자, 보좌관, 여론 평가는 Solar가 맡습니다. 기본 모드로 돌아갈 때는 현재 세션에서 `Remove-Item Env:APN_WRITER -ErrorAction SilentlyContinue`를 실행하고 로컬 설정에도 해당 값이 없는지 확인합니다.

### 배포 환경

Streamlit Community Cloud에서는 배포할 브랜치와 `app.py`, Python 3.12를 선택하고 같은 이름으로 Secrets를 설정합니다. Vercel에서는 프로젝트 환경 변수에 등록합니다. 배포 환경에서 Claude를 쓰려면 `ANTHROPIC_API_KEY`와 `APN_WRITER=haiku`를 설정하고 빌드에 `haiku` 의존성을 포함한 뒤 새 버전을 배포해야 합니다. 키만 추가하면 기존 작성 모드가 유지됩니다.

## 역할과 변경 기록

- h2rwt5dwrb-max는 데이터 적재·검색, 근거 선택, 사과문 작성과 점수 도구를 담당했습니다. [PR #10](https://github.com/jungho-personal/sesac-workflow-team1/pull/10)에서 사례와 임베딩을 갱신했습니다.
- jungho-personal은 상태와 그래프, 기자·보좌관·평가 AI와 화면을 담당했습니다. [PR #11](https://github.com/jungho-personal/sesac-workflow-team1/pull/11)에서 APN 화면을 연결했습니다.
- 시연 점검 중 확인한 연락 누락 추정과 발언 모순 오판에 대응해 발표문 검수와 인용 대조를 추가했습니다. PR별 AI 리뷰 반영 내역은 별도 확인이 필요합니다.

## 실행 흐름

1. **사건 분석** — `analyze`에서 사용자의 행동과 쟁점을 분류합니다. 날씨·매출 같은 일반 요청은 검색 전에 `fallback`으로 보냅니다.
2. **사례 검색** — `search`에서 같은 사례집을 원문과 유형 기반 검색어로 각각 최대 3건씩 검색합니다. 문단 번호가 같은 결과를 합쳐 최대 6건을 검토합니다.
3. **근거 선택** — `check`에서 직접 일치하는 사례 또는 수습 원칙을 응용할 수 있는 사례 한 건을 선택하고 인용 구절을 원문과 대조합니다. 적합한 근거가 없으면 지원 사례를 안내합니다.
4. **발표 준비** — `write`에서 250~500자의 초안을 만듭니다. 원칙을 응용한 경우 ‘참고 근거와 원문’에서 사례집 발췌, 참고한 원칙, 이번 사건을 위한 제안을 구분해 볼 수 있습니다.
5. **기자회견과 결과** — 발표 후 `ask`에서 질문하고 요청할 때만 `advise`에서 추천하거나 첨삭합니다. `save_answer`로 세 문답을 저장하면 `evaluate → score`에서 여섯 항목을 한 번씩 반영합니다. 시작 점수는 50점, 최고점은 90점입니다.

### 로컬 검증 예시

동료가 점심 메뉴를 골라 달라고 했을 때 “아무거나”라고 대답한 사건으로 두 기업 모드에서 사과문을 생성했습니다. 유형 검색으로 찾은 사례집 [문단 45]에서 맡은 역할을 직접 수행한다는 원칙을 가져와 메뉴 후보를 먼저 제시하는 대책으로 응용했습니다. Claude 모드에서는 보좌관 요청과 세 차례 문답을 거쳐 테스트 답변으로 90점을 받았습니다. 날씨와 매출 질문은 검색 없이 안내 화면으로 이동했습니다. 실제 선택 문단과 생성 결과는 입력과 모델 응답에 따라 달라질 수 있습니다.

[설계와 채점 기준](design.md) · [이전 단일 검색 버전의 검증 기록](check_log.md) · [별도 전략 문서 확장안](TODO.md)

## 제출 전 확인

마친 항목은 `[ ]` 안에 알파벳 `v`를 적어 `[v]`로 바꿉니다.

- [ ] 배포 주소에서 문서 질문에 근거가 붙은 답이 나오고, 문서에 없는 질문에 찾지 못했다고 안내합니다
- [v] check_log.md 에 질문 6개의 표와 답을 대조한 결과가 있습니다
- [ ] 팀원마다 PR 을 하나 이상 열어 AI 코드 리뷰 지적을 확인하고, 맞는 지적은 고쳤습니다
- [ ] base 를 starter 로 둔 리뷰용 PR 을 열었습니다
- [ ] 저장소에 API 키가 없습니다
