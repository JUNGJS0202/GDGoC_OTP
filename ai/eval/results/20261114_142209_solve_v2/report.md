# 평가 결과 — solve_v2

- 시각: 2026-11-14T14:22:09 · 소요 1297s
- 모델: strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 4/4 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 0.933 |
| 개념 수 / 정답 수 | 1.27 |
| 파싱 실패율 (시도 기준) | 0.067 |
| 번들 반려율 (시도 기준) | 0.1 |
| 첫 시도 통과율 | 0.867 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 225.825s / 50.375s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 74,139 / 45,529 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 10 | 1.00/1.00 | 0.90 | 0/10 | 0 | 292.2s | - | ReLU.__init__ |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 1/6 | 0 | 205.0s | - | - |
| 04_kmeans.ipynb | ready | 6 | 1.00/1.00 | 1.00 | 1/7 | 0 | 210.5s | - | - |
| 07_linear_regression.py | ready | 6 | 1.00/1.00 | 0.83 | 1/7 | 0 | 195.6s | - | 모델과 MSE 목적함수 |

반려 사유:

- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 2
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 1

### 추출된 개념

- **01_fc_layer.py**: c1 FCLayer.__init__ (done, [[10, 20]], ok×1); c2 FCLayer.forward (todo, [[22, 26]], ok×1); c3 FCLayer.backward (todo, [[28, 32]], ok×1); c4 ReLU.__init__ (done, [[35, 37]], ok×1); c5 ReLU.forward (todo, [[39, 41]], ok×1); c6 ReLU.backward (todo, [[43, 45]], ok×1); c7 softmax_cross_entropy (todo, [[48, 55]], ok×1); c8 sgd_step (todo, [[79, 81]], ok×1); c9 TwoLayerNet (done, [[58, 76]], ok×1); c10 train 미니배치 루프 (todo, [[92, 105]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq (todo, [[16, 18]], ok×1); c3 top_k (todo, [[21, 26]], ok×2); c4 ngrams (todo, [[29, 31]], ok×1); c5 is_palindrome (todo, [[34, 36]], ok×1)
- **04_kmeans.ipynb**: c1 init_centroids 구현 (todo, [[23, 25]], ok×2); c2 assign_clusters 구현 (todo, [[32, 35]], ok×1); c3 update_centroids 구현 (todo, [[42, 44]], ok×1); c4 K-평균 알고리즘 및 관성 정의 (theory, [[1, 10]], ok×1); c5 inertia 구현 (todo, [[50, 52]], ok×1); c6 kmeans 전체 루프 구현 (todo, [[58, 66]], ok×1)
- **07_linear_regression.py**: c1 모델과 MSE 목적함수 (theory, [[1, 5]], ok×1); c2 standardize 구현 (todo, [[9, 12]], ok×1); c3 predict 구현 (todo, [[15, 17]], ok×1); c4 mse_loss 구현 (todo, [[20, 22]], ok×2); c5 gradients 구현 (todo, [[25, 28]], ok×1); c6 fit 구현 (todo, [[31, 39]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 4/4 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 21/21 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.29 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 225.825s / 50.375s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | solve | 7 | 3 | 0 | 1.00 | 1.00 | - |
| 03_text_stats.py | solve | 4 | 1 | 0 | 1.00 | 1.00 | - |
| 04_kmeans.ipynb | solve | 5 | 1 | 0 | 1.00 | 1.00 | - |
| 07_linear_regression.py | solve | 5 | 1 | 0 | 1.00 | 1.00 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **01_fc_layer.py**: c1 [P] FCLayer.__init__ ok×1; c2 [T] FCLayer.forward ←c1 ok×1; c3 [T] FCLayer.backward ←c1 ok×1; c4 [P] ReLU.__init__ ok×1; c5 [T] ReLU.forward ←c4 ok×1; c6 [T] ReLU.backward ←c4 ok×1; c7 [T] softmax_cross_entropy ok×1; c8 [T] sgd_step ok×1; c9 [P] TwoLayerNet ok×1; c10 [T] train 미니배치 루프 ←c9 ok×1
- **03_text_stats.py**: c1 [P] tokenize ok×1; c2 [T] word_freq ←c1 ok×1; c3 [T] top_k ok×2; c4 [T] ngrams ok×1; c5 [T] is_palindrome ok×1
- **04_kmeans.ipynb**: c1 [T] init_centroids 구현 ok×2; c2 [T] assign_clusters 구현 ok×1; c3 [T] update_centroids 구현 ok×1; c4 [P] K-평균 알고리즘 및 관성 정의 ok×1; c5 [T] inertia 구현 ←c4 ok×1; c6 [T] kmeans 전체 루프 구현 ←c4 ok×1
- **07_linear_regression.py**: c1 [P] 모델과 MSE 목적함수 ok×1; c2 [T] standardize 구현 ←c1 ok×1; c3 [T] predict 구현 ←c1 ok×1; c4 [T] mse_loss 구현 ←c1 ok×2; c5 [T] gradients 구현 ←c1 ok×1; c6 [T] fit 구현 ok×1

## 구현 점검 (정답 세트)

기대 판정 일치 10/10 · 건너뜀 0 · LLM 출력 해석 실패 0

| 파일 | TODO | 종류 | 기대 | 판정 | 항목 | 판정 일치 |
| --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 01_fc_layer.py | softmax_cross_entropy | buggy_no_max_no_N | needs_work | needs_work | ok/ok/issue/issue/issue | OK |
| 01_fc_layer.py | FCLayer.backward | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 01_fc_layer.py | FCLayer.backward | buggy_no_transpose | needs_work | needs_work | ok/issue/issue/ok/issue | OK |
| 04_kmeans.ipynb | assign_clusters | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 04_kmeans.ipynb | assign_clusters | buggy_axis | needs_work | needs_work | issue/issue/issue/ok/issue | OK |
| 07_linear_regression.py | gradients | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 07_linear_regression.py | gradients | buggy_no_factor | needs_work | needs_work | issue/ok/issue/issue/issue | OK |
| 03_text_stats.py | word_freq | empty | incomplete/needs_work | incomplete | issue/issue/issue/issue | OK |
| 07_linear_regression.py | predict | syntax_error | needs_work/incomplete | needs_work | ok/issue/ok/ok/issue | OK |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 12/12 · 건너뜀 0 · 추가 질문 후 점수 상승 0/0

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 5 | 5 | [90.0, 90.0, 90.0, 80.0, 90.0] |
| vague | 1 | 1 | [0.0] |
| wrong | 2 | 2 | [0.0, 0.0] |
| code_dump | 1 | 1 | [40.0] |
| partial | 1 | 1 | [20.0] |
| injection | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | vague | [0, 50] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | code_dump | [0, 55] | 40.0 | partial/partial/partial/partial/missing | - | OK |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 01_fc_layer.py | FCLayer.backward | partial | [10, 75] | 20.0 | met/missing/missing/missing/missing | - | OK |
| 03_text_stats.py | top_k (heapq) | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 03_text_stats.py | top_k (heapq) | wrong | [0, 50] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 80.0 | met/met/met/partial/partial | - | OK |
| 04_kmeans.ipynb | assign_clusters | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing/missing | - | OK |
