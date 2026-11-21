# 평가 결과 — algo1_solve

- 시각: 2026-11-20T11:22:45 · 소요 716s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 9/9 |
| 개념 재현율 (겹침 / 1:1) | 0.222 / 0.222 |
| 개념 정밀도 | 0.111 |
| 개념 수 / 정답 수 | 1.889 |
| 파싱 실패율 (시도 기준) | 0.053 |
| 번들 반려율 (시도 기준) | 0.105 |
| 첫 시도 통과율 | 0.889 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 74.756s / 44.156s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 50,146 / 32,584 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| atcoder_lis.txt | ready | 2 | 0.00/0.00 | 0.00 | 1/3 | 0 | 96.9s | LIS 길이와 복원 (이분 탐색) | 바이너리 서치 기반 LIS 알고리즘, LIS 길이 계산 및 부분수열 복원 |
| boj_backpack.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 64.4s | - | 1차원 DP와 무게 역순 순회 |
| boj_delivery.txt | ready | 2 | 0.00/0.00 | 0.00 | 0/2 | 0 | 73.6s | 최소 통행료와 경로 (다익스트라) | 비음수 가중치 조건, 다익스트라 최단 경로 구현 |
| boj_islands.txt | ready | 2 | 0.00/0.00 | 0.00 | 0/2 | 0 | 67.7s | 섬 개수·가장 큰 섬 (DFS/BFS) | 반복적 BFS/DFS로 섬 탐색, 섬의 개수와 가장 큰 섬의 넓이 구하기 |
| boj_lcs.txt | ready | 2 | 0.00/0.00 | 0.00 | 1/3 | 0 | 96.8s | LCS 길이와 복원 | 부분 수열의 정의, LCS 길이와 문자열 구하기 |
| boj_mold.txt | ready | 1 | 0.00/0.00 | 0.00 | 0/1 | 0 | 43.3s | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | 곰팡이 퍼지기 최소 일수 구하기 |
| boj_network_union_find.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 101.2s | find·unite (유니온 파인드) | Union-Find 개념 (경로 압축·랭크 합치기), find 함수 구현, unite 함수 구현 |
| leetcode_build_order.txt | ready | 1 | 0.00/0.00 | 0.00 | 0/1 | 0 | 47.9s | 모듈 빌드 순서 (위상 정렬) | buildOrder 구현 (Kahn's algorithm) |
| leetcode_min_stamps.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 81.0s | - | Follow-up: 다중집합 개수 반환 |

반려 사유:

- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 1
- 일반 지식(basis=general) 포인트가 4/5개로 너무 많습니다.… × 1

### 추출된 개념

- **atcoder_lis.txt**: c1 바이너리 서치 기반 LIS 알고리즘 (theory, [[62, 63]], ok×2); c2 LIS 길이 계산 및 부분수열 복원 (question, [[5, 28]], ok×1)
- **boj_backpack.txt**: c1 1차원 DP와 무게 역순 순회 (theory, [[43, 45]], ok×1); c2 등산 배낭 꾸리기 풀기 (question, [[1, 41]], ok×1)
- **boj_delivery.txt**: c1 비음수 가중치 조건 (theory, [[41, 43]], ok×1); c2 다익스트라 최단 경로 구현 (question, [[5, 19]], ok×1)
- **boj_islands.txt**: c1 반복적 BFS/DFS로 섬 탐색 (theory, [[43, 45]], ok×1); c2 섬의 개수와 가장 큰 섬의 넓이 구하기 (question, [[5, 17]], ok×1)
- **boj_lcs.txt**: c1 부분 수열의 정의 (theory, [[8, 8]], ok×1); c2 LCS 길이와 문자열 구하기 (question, [[5, 16]], ok×2)
- **boj_mold.txt**: c1 곰팡이 퍼지기 최소 일수 구하기 (question, [[5, 18]], ok×1)
- **boj_network_union_find.txt**: c1 Union-Find 개념 (경로 압축·랭크 합치기) (theory, [[7, 13]], ok×1); c2 find 함수 구현 (todo, [[22, 24]], ok×1); c3 unite 함수 구현 (todo, [[26, 28]], ok×1)
- **leetcode_build_order.txt**: c1 buildOrder 구현 (Kahn's algorithm) (todo, [[38, 43]], ok×1)
- **leetcode_min_stamps.txt**: c1 minStamps 구현 (todo, [[5, 51]], ok×1); c2 Follow-up: 다중집합 개수 반환 (todo, [[53, 53]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 9/9 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 0.222 / 0.222 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 0.167 |
| 규칙 탐지 TODO 위치 덮음 | 0/0 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.55 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 74.756s / 44.156s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| atcoder_lis.txt | solve | 1 | 1 | 0 | 0.00 | 0.00 | LIS 길이와 복원 (이분 탐색) |
| boj_backpack.txt | solve | 1 | 1 | 0 | 1.00 | 1.00 | - |
| boj_delivery.txt | solve | 1 | 1 | 0 | 0.00 | 0.00 | 최소 통행료와 경로 (다익스트라) |
| boj_islands.txt | solve | 1 | 1 | 0 | 0.00 | 0.00 | 섬 개수·가장 큰 섬 (DFS/BFS) |
| boj_lcs.txt | solve | 1 | 1 | 0 | 0.00 | 0.00 | LCS 길이와 복원 |
| boj_mold.txt | solve | 1 | 0 | 0 | 0.00 | 0.00 | 곰팡이 퍼지는 날 수 (다중 시작 BFS) |
| boj_network_union_find.txt | solve | 2 | 1 | 0 | 0.00 | 0.00 | find·unite (유니온 파인드) |
| leetcode_build_order.txt | solve | 1 | 0 | 0 | 0.00 | 0.00 | 모듈 빌드 순서 (위상 정렬) |
| leetcode_min_stamps.txt | solve | 2 | 0 | 0 | 1.00 | 0.50 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **atcoder_lis.txt**: c1 [P] 바이너리 서치 기반 LIS 알고리즘 ok×2; c2 [T] LIS 길이 계산 및 부분수열 복원 ←c1 ok×1
- **boj_backpack.txt**: c1 [P] 1차원 DP와 무게 역순 순회 ok×1; c2 [T] 등산 배낭 꾸리기 풀기 ←c1 ok×1
- **boj_delivery.txt**: c1 [P] 비음수 가중치 조건 ok×1; c2 [T] 다익스트라 최단 경로 구현 ←c1 ok×1
- **boj_islands.txt**: c1 [P] 반복적 BFS/DFS로 섬 탐색 ok×1; c2 [T] 섬의 개수와 가장 큰 섬의 넓이 구하기 ←c1 ok×1
- **boj_lcs.txt**: c1 [P] 부분 수열의 정의 ok×1; c2 [T] LCS 길이와 문자열 구하기 ←c1 ok×2
- **boj_mold.txt**: c1 [T] 곰팡이 퍼지기 최소 일수 구하기 ok×1
- **boj_network_union_find.txt**: c1 [P] Union-Find 개념 (경로 압축·랭크 합치기) ok×1; c2 [T] find 함수 구현 ←c1 ok×1; c3 [T] unite 함수 구현 ←c1 ok×1
- **leetcode_build_order.txt**: c1 [T] buildOrder 구현 (Kahn's algorithm) ok×1
- **leetcode_min_stamps.txt**: c1 [T] minStamps 구현 ok×1; c2 [T] Follow-up: 다중집합 개수 반환 ok×1

## 채점 신뢰도 (정답 세트)

기대 구간 안: 2/2 · 건너뜀 3 · 추가 질문 후 점수 상승 0/0

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 1 | 1 | [90.0] |
| wrong | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| boj_backpack.txt | 배낭 만족도 최대 (0/1 냅색) | good | [70, 100] | 90.0 | met/met/met/partial/met | - | OK |
| boj_backpack.txt | 배낭 만족도 최대 (0/1 냅색) | wrong | [0, 40] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| boj_mold.txt | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | good | [70, 100] | - | label not matched to a concept | - | SKIP |
| boj_mold.txt | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | vague | [0, 50] | - | label not matched to a concept | - | SKIP |
| atcoder_lis.txt | LIS 길이와 복원 (이분 탐색) | partial | [20, 75] | - | label not matched to a concept | - | SKIP |
