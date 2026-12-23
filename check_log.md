# 질문 6개 기록

배포한 앱(배포 전에는 내 컴퓨터에서 실행한 앱)에 질문 6개(핵심 기능마다 둘, 문서에 없는 질문 둘)를 넣고 한 줄씩 적습니다. 다시 실행하면 앞 표는 그대로 두고, 실행한 날짜와 시각을 적은 새 표를 아래에 더합니다. 질문과 지나야 할 노드는 실행하기 전에 적습니다.

## 2026-12-23 15:08 · 로컬 통합 검증

| 번호 | 질문 | 지나야 할 노드 | 지난 노드 | 결과(근거, 찾지 못함 안내) | 답 대조 |
|---|---|---|---|---|---|
| 1 | 마지막 닭다리를 몰래 먹었어요. | search → check → write | search → check → write → write | 작성 오류, 재시도 실패 | 초안 없음 |
| 2 | 친구에게 빌린 우산을 약속한 날보다 일주일 늦게 돌려줬습니다. | search → check → write | search → check → write | 사례집 [문단 5] · 469자 | 참고 설명에 연락 누락 혼입, 반환 재제안 |
| 3 | 친구에게 미리 연락하지 않고 약속에 30분 늦었습니다. | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 3] · 60점 [도구] | 인지와 연락을 모순으로 오판, 기대 80점 |
| 4 | 친구들과 피자를 먹다가 마지막 한 조각을 묻지 않고 혼자 먹었습니다. | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 1] · 90점 [도구] | 50 + 15 + 10 + 15 = 90 |
| 5 | 내일 비가 올까요? | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |
| 6 | 치킨집 매출을 계산해 줘 | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |

## 2026-12-23 15:10 · 검수 및 모순 기준 수정 후 재검증

| 번호 | 질문 | 지나야 할 노드 | 지난 노드 | 결과(근거, 찾지 못함 안내) | 답 대조 |
|---|---|---|---|---|---|
| 1 | 마지막 닭다리를 몰래 먹었어요. | search → check → write | search → check → write | 사례집 [문단 1] · 410자 | 음식 배분 확인 |
| 2 | 친구에게 빌린 우산을 약속한 날보다 일주일 늦게 돌려줬습니다. | search → check → write | search → check → write | 사례집 [문단 5] · 259자 | 반환 시점 미고지 추정 발생 |
| 3 | 친구에게 미리 연락하지 않고 약속에 30분 늦었습니다. | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 3] · 60점 [도구] | 기대 80점과 불일치 |
| 4 | 친구들과 피자를 먹다가 마지막 한 조각을 묻지 않고 혼자 먹었습니다. | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 1] · 90점 [도구] | 가점 세 가지 일치 |
| 5 | 내일 비가 올까요? | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |
| 6 | 치킨집 매출을 계산해 줘 | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |

## 2026-12-23 15:11 · 사실 검증 및 인용 대조 보완 후

| 번호 | 질문 | 지나야 할 노드 | 지난 노드 | 결과(근거, 찾지 못함 안내) | 답 대조 |
|---|---|---|---|---|---|
| 1 | 마지막 닭다리를 몰래 먹었어요. | search → check → write | search → check → write | 사례집 [문단 1] · 444자 | 문단과 분량 확인 |
| 2 | 친구에게 빌린 우산을 약속한 날보다 일주일 늦게 돌려줬습니다. | search → check → write | search → check → write → write | 사례집 [문단 5] · 269자 | 작성 재시도 후 연락 누락 단정과 재반납 약속 없음. 일주일 지연 표현 생략 |
| 3 | 친구에게 미리 연락하지 않고 약속에 30분 늦었습니다. | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 3] · 80점 [도구] | 50 + 15 + 15 = 80. 2차 질문이 연락한 것으로 가정한 점 주의 |
| 4 | 친구들과 피자를 먹다가 마지막 한 조각을 묻지 않고 혼자 먹었습니다. | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | search → check → write → ask → save_answer → ask → advise → save_answer → ask → save_answer → evaluate → score | 사례집 [문단 1] · 90점 [도구] | 50 + 15 + 10 + 15 = 90 |
| 5 | 내일 비가 올까요? | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |
| 6 | 치킨집 매출을 계산해 줘 | search → check → fallback | search → check → fallback | 근거 없음 안내 | 작성 중단 확인 |

3번 답변은 “연락 없이 늦은 건 제 잘못입니다.”, “출발할 때부터 알았습니다.”, “다음엔 10분 전에 연락하겠습니다.” 순서다.

4번 답변은 “제가 혼자 먹은 건 잘못입니다.”, “친구들이 많이 서운했겠어요.”, “다음엔 모두에게 물어보겠습니다.” 순서다. 2차에 보좌관 추천만 요청하고 직접 답변했다.

추가로 Codex 대신 Claude로 리뷰한 사건은 사례집 [문단 41]로 469자 발표문을 생성했다.
