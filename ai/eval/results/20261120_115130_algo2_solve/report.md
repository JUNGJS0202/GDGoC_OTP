# 평가 결과 — algo2_solve

- 시각: 2026-11-20T11:51:30 · 소요 863s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 9/9 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 0.611 |
| 개념 수 / 정답 수 | 1.833 |
| 파싱 실패율 (시도 기준) | 0.05 |
| 번들 반려율 (시도 기준) | 0.1 |
| 첫 시도 통과율 | 0.907 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 79.556s / 45.089s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 53,509 / 34,198 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| atcoder_lis.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 71.4s | - | 이진 탐색 기반 LIS 알고리즘 |
| boj_backpack.txt | ready | 2 | 1.00/1.00 | 0.50 | 1/3 | 0 | 101.9s | - | 1차원 DP와 역방향 순회 |
| boj_delivery.txt | ready | 1 | 1.00/1.00 | 1.00 | 0/1 | 0 | 46.8s | - | - |
| boj_islands.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 77.7s | - | BFS/DFS 반복적 구현 |
| boj_lcs.txt | ready | 1 | 1.00/1.00 | 1.00 | 0/1 | 0 | 35.9s | - | - |
| boj_mold.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 68.7s | - | 곰팡이 확산 규칙 |
| boj_network_union_find.txt | ready | 3 | 1.00/1.00 | 0.67 | 1/4 | 0 | 128.1s | - | Union-Find 자료구조 (경로 압축·랭크 합치기) |
| leetcode_build_order.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 73.9s | - | 위상 정렬 문제 정의 |
| leetcode_min_stamps.txt | ready | 3 | 1.00/1.00 | 0.33 | 0/3 | 0 | 111.6s | - | 탐욕이 실패하는 문제 구조 이해, Follow-up: 서로 다른 multiset 수 세기 |

반려 사유:

- 레슨이나 힌트에 채점 포인트와 거의 같은 문장이 있습니다 ("무게 w를 … × 1
- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 1

### 추출된 개념

- **atcoder_lis.txt**: c1 이진 탐색 기반 LIS 알고리즘 (theory, [[60, 63]], ok×1); c2 LIS 길이 및 부분수열 복원 (question, [[5, 28], [60, 63]], ok×1)
- **boj_backpack.txt**: c1 1차원 DP와 역방향 순회 (theory, [[43, 45]], ok×1); c2 등산 배낭 꾸리기 풀기 (question, [[1, 17]], ok×2)
- **boj_delivery.txt**: c1 최단 경로 및 경로 복원 구현 (question, [[5, 19]], ok×1)
- **boj_islands.txt**: c1 BFS/DFS 반복적 구현 (theory, [[43, 45]], ok×1); c2 섬의 개수와 가장 큰 섬의 넓이 구하기 (question, [[5, 17]], ok×1)
- **boj_lcs.txt**: c1 LCS 길이 및 문자열 구하기 (question, [[1, 35]], ok×1)
- **boj_mold.txt**: c1 곰팡이 확산 규칙 (theory, [[7, 9]], ok×1); c2 곰팡이 퍼지기 구현 (question, [[5, 18]], ok×1)
- **boj_network_union_find.txt**: c1 Union-Find 자료구조 (경로 압축·랭크 합치기) (theory, [[13, 13]], ok×2); c2 find 함수 구현 (경로 압축) (todo, [[22, 24]], ok×1); c3 unite 함수 구현 (랭크 기반 합치기) (todo, [[26, 28]], ok×1)
- **leetcode_build_order.txt**: c1 위상 정렬 문제 정의 (theory, [[5, 8]], ok×1); c2 buildOrder 구현 (todo, [[38, 43]], ok×1)
- **leetcode_min_stamps.txt**: c1 탐욕이 실패하는 문제 구조 이해 (theory, [[26, 30], [32, 36]], ok×1); c2 minStamps 구현 (todo, [[5, 7], [40, 51]], ok×1); c3 Follow-up: 서로 다른 multiset 수 세기 (todo, [[53, 53]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 9/9 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 0.944 |
| 규칙 탐지 TODO 위치 덮음 | 0/0 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.64 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 79.556s / 45.089s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| atcoder_lis.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| boj_backpack.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| boj_delivery.txt | solve | 1 | 0 | 0 | 1.00 | 1.00 | - |
| boj_islands.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| boj_lcs.txt | solve | 1 | 0 | 0 | 1.00 | 1.00 | - |
| boj_mold.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| boj_network_union_find.txt | solve | 2 | 1 | 0 | 1.00 | 1.00 | - |
| leetcode_build_order.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| leetcode_min_stamps.txt | solve | 2 | 1 | 0 | 1.00 | 0.50 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **atcoder_lis.txt**: c1 [P] 이진 탐색 기반 LIS 알고리즘 ok×1; c2 [T] LIS 길이 및 부분수열 복원 ←c1 ok×1
- **boj_backpack.txt**: c1 [P] 1차원 DP와 역방향 순회 ok×1; c2 [T] 등산 배낭 꾸리기 풀기 ←c1 ok×2
- **boj_delivery.txt**: c1 [T] 최단 경로 및 경로 복원 구현 ok×1
- **boj_islands.txt**: c1 [P] BFS/DFS 반복적 구현 ok×1; c2 [T] 섬의 개수와 가장 큰 섬의 넓이 구하기 ←c1 ok×1
- **boj_lcs.txt**: c1 [T] LCS 길이 및 문자열 구하기 ok×1
- **boj_mold.txt**: c1 [P] 곰팡이 확산 규칙 ok×1; c2 [T] 곰팡이 퍼지기 구현 ←c1 ok×1
- **boj_network_union_find.txt**: c1 [P] Union-Find 자료구조 (경로 압축·랭크 합치기) ok×2; c2 [T] find 함수 구현 (경로 압축) ←c1 ok×1; c3 [T] unite 함수 구현 (랭크 기반 합치기) ←c1 ok×1
- **leetcode_build_order.txt**: c1 [P] 위상 정렬 문제 정의 ok×1; c2 [T] buildOrder 구현 ←c1 ok×1
- **leetcode_min_stamps.txt**: c1 [P] 탐욕이 실패하는 문제 구조 이해 ok×1; c2 [T] minStamps 구현 ←c1 ok×1; c3 [T] Follow-up: 서로 다른 multiset 수 세기 ok×1

## 채점 신뢰도 (정답 세트)

기대 구간 안: 4/5 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 2 | 2 | [90.0, 80.0] |
| wrong | 1 | 1 | [0.0] |
| vague | 1 | 1 | [10.0] |
| partial | 1 | 0 | [10.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| boj_backpack.txt | 배낭 만족도 최대 (0/1 냅색) | good | [70, 100] | 90.0 | met/met/partial/met/met | - | OK |
| boj_backpack.txt | 배낭 만족도 최대 (0/1 냅색) | wrong | [0, 40] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| boj_mold.txt | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | good | [70, 100] | 80.0 | met/met/met/met/missing | - | OK |
| boj_mold.txt | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | vague | [0, 50] | 10.0 | missing/missing/partial/missing/missing | - | OK |
| atcoder_lis.txt | LIS 길이와 복원 (이분 탐색) | partial | [20, 75] | 10.0 | partial/missing/missing/missing/missing | 80.0 | **OUT** |
