# 평가 결과 — algo1_full

- 시각: 2026-11-20T11:34:42 · 소요 878s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "full"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 9/9 |
| 개념 재현율 (겹침 / 1:1) | 0.222 / 0.222 |
| 개념 정밀도 | 0.093 |
| 개념 수 / 정답 수 | 2.778 |
| 파싱 실패율 (시도 기준) | 0.037 |
| 번들 반려율 (시도 기준) | 0.074 |
| 첫 시도 통과율 | 0.926 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 97.533s / 48.567s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 66,135 / 42,882 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| atcoder_lis.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 99.5s | LIS 길이와 복원 (이분 탐색) | LIS 문제 정의, tails 배열 + 이진 탐색 기반 O(N log N) LIS 알고리즘, LIS 부분수열 복원 (Restore) |
| boj_backpack.txt | ready | 2 | 0.00/0.00 | 0.00 | 0/2 | 0 | 77.1s | 배낭 만족도 최대 (0/1 냅색) | 0/1 Knapsack DP 점화식, 1D DP 공간 최적화와 역순 순회 |
| boj_delivery.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 89.7s | 최소 통행료와 경로 (다익스트라) | 인접 리스트로 방향 가중 그래프 표현, Dijkstra 알고리즘, 경로 복원 (prev 배열) |
| boj_islands.txt | ready | 3 | 0.00/0.00 | 0.00 | 1/4 | 0 | 118.3s | 섬 개수·가장 큰 섬 (DFS/BFS) | BFS/DFS로 연결 요소 탐색, 8방향 인접 관계, 반복적 BFS/DFS (스택/큐 활용) |
| boj_lcs.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 86.9s | LCS 길이와 복원 | 부분 수열(subsequence)의 정의, LCS DP 점화식, LCS 문자열 복원(backtracking) |
| boj_mold.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 89.3s | 곰팡이 퍼지는 날 수 (다중 시작 BFS) | 다중 출발점 BFS, 격자 상하좌우 탐색과 장애물 처리, 경계 처리 (깨끗한 칸 없음 / 도달 불가) |
| boj_network_union_find.txt | ready | 3 | 0.00/0.00 | 0.00 | 0/3 | 0 | 113.6s | find·unite (유니온 파인드) | Union-Find와 경로 압축·랭크의 필요성, find 함수 구현 (경로 압축), unite 함수 구현 (랭크 기반 합치기) |
| leetcode_build_order.txt | ready | 2 | 1.00/1.00 | 0.50 | 0/2 | 0 | 66.1s | - | buildOrder 함수 구현 (Kahn's algorithm) |
| leetcode_min_stamps.txt | ready | 3 | 1.00/1.00 | 0.33 | 1/4 | 0 | 137.3s | - | 탐욕적 접근의 실패, 서로 다른 조합 수 세기 (Follow-up) |

반려 사유:

- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 1
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 1

### 추출된 개념

- **atcoder_lis.txt**: c1 LIS 문제 정의 (theory, [[5, 9]], ok×1); c2 tails 배열 + 이진 탐색 기반 O(N log N) LIS 알고리즘 (theory, [[60, 63]], ok×1); c3 LIS 부분수열 복원 (Restore) (theory, [[26, 28]], ok×1)
- **boj_backpack.txt**: c1 0/1 Knapsack DP 점화식 (theory, [[5, 8], [43, 44]], ok×1); c2 1D DP 공간 최적화와 역순 순회 (theory, [[43, 45]], ok×1)
- **boj_delivery.txt**: c1 인접 리스트로 방향 가중 그래프 표현 (theory, [[7, 13]], ok×1); c2 Dijkstra 알고리즘 (theory, [[8, 8], [43, 43]], ok×1); c3 경로 복원 (prev 배열) (theory, [[19, 19]], ok×1)
- **boj_islands.txt**: c1 BFS/DFS로 연결 요소 탐색 (theory, [[7, 8]], ok×1); c2 8방향 인접 관계 (theory, [[7, 7]], ok×1); c3 반복적 BFS/DFS (스택/큐 활용) (theory, [[45, 45]], ok×2)
- **boj_lcs.txt**: c1 부분 수열(subsequence)의 정의 (theory, [[7, 8]], ok×1); c2 LCS DP 점화식 (theory, [[5, 13]], ok×1); c3 LCS 문자열 복원(backtracking) (theory, [[14, 16]], ok×1)
- **boj_mold.txt**: c1 다중 출발점 BFS (theory, [[7, 9]], ok×1); c2 격자 상하좌우 탐색과 장애물 처리 (theory, [[7, 8]], ok×1); c3 경계 처리 (깨끗한 칸 없음 / 도달 불가) (theory, [[18, 18]], ok×1)
- **boj_network_union_find.txt**: c1 Union-Find와 경로 압축·랭크의 필요성 (theory, [[5, 13]], ok×1); c2 find 함수 구현 (경로 압축) (todo, [[22, 24]], ok×1); c3 unite 함수 구현 (랭크 기반 합치기) (todo, [[26, 28]], ok×1)
- **leetcode_build_order.txt**: c1 위상 정렬(Topological Sort) 개념 (theory, [[1, 34]], ok×1); c2 buildOrder 함수 구현 (Kahn's algorithm) (todo, [[38, 43]], ok×1)
- **leetcode_min_stamps.txt**: c1 최소 우표 수 DP (minStamps) (todo, [[1, 25], [32, 36], [40, 42], [46, 51]], ok×2); c2 탐욕적 접근의 실패 (theory, [[26, 30]], ok×1); c3 서로 다른 조합 수 세기 (Follow-up) (todo, [[53, 53]], ok×1)
