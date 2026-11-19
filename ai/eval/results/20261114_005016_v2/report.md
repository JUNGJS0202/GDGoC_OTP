# 평가 결과 — v2

- 시각: 2026-11-14T00:50:16 · 소요 2362s
- 모델: strata @ http://127.0.0.1:8100/v1 · 설정: `{}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 8/8 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 1.0 |
| 개념 수 / 정답 수 | 1.35 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.059 |
| 첫 시도 통과율 | 0.953 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 186.287s / 45.938s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 124,858 / 72,572 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 9 | 1.00/1.00 | 1.00 | 1/10 | 0 | 305.2s | - | - |
| 02_linked_list.py | ready | 7 | 1.00/1.00 | 1.00 | 0/7 | 0 | 200.2s | - | - |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 145.1s | - | - |
| 04_kmeans.ipynb | ready | 6 | 1.00/1.00 | 1.00 | 1/7 | 0 | 202.5s | - | - |
| 05_bank_oop.py | ready | 10 | 1.00/1.00 | 1.00 | 1/11 | 0 | 311.3s | - | - |
| 06_recursion.ipynb | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 125.9s | - | - |
| 07_linear_regression.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 147.4s | - | - |
| 08_tiny.py | ready | 2 | 1.00/1.00 | 1.00 | 0/2 | 0 | 52.7s | - | - |

반려 사유:

- 루브릭 포인트 … × 2
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 1

### 추출된 개념

- **01_fc_layer.py**: c1 He 초기화 (done, [[13, 20]], ok×1); c2 FCLayer.forward (todo, [[22, 26]], ok×1); c3 FCLayer.backward (todo, [[28, 32]], ok×1); c4 ReLU.forward (todo, [[39, 41]], ok×1); c5 ReLU.backward (todo, [[43, 45]], ok×2); c6 softmax_cross_entropy (todo, [[48, 55]], ok×1); c7 TwoLayerNet 순전파/역전파 체이닝 (done, [[58, 76]], ok×1); c8 sgd_step (todo, [[79, 81]], ok×1); c9 미니배치 학습 루프 (todo, [[98, 102]], ok×1)
- **02_linked_list.py**: c1 Node 클래스 (done, [[5, 8]], ok×1); c2 LinkedList 초기화와 append (done, [[11, 27]], ok×1); c3 to_list 순회 패턴 (done, [[29, 34]], ok×1); c4 reverse 제자리 뒤집기 (done, [[36, 44]], ok×1); c5 middle 느린/빠른 포인터 (done, [[46, 52]], ok×1); c6 has_cycle 플로이드 순환 탐지 (done, [[54, 62]], ok×1); c7 remove dummy 노드 패턴 (done, [[64, 75]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq (todo, [[16, 18]], ok×1); c3 top_k (todo, [[21, 26]], ok×1); c4 ngrams (todo, [[29, 31]], ok×1); c5 is_palindrome (todo, [[34, 36]], ok×1)
- **04_kmeans.ipynb**: c1 K-Means 알고리즘과 목적 함수 (theory, [[1, 9]], ok×1); c2 init_centroids (todo, [[22, 25]], ok×1); c3 assign_clusters (todo, [[31, 35]], ok×1); c4 update_centroids (todo, [[41, 44]], ok×1); c5 inertia (todo, [[49, 52]], ok×2); c6 kmeans (todo, [[58, 66]], ok×1)
- **05_bank_oop.py**: c1 InsufficientFunds 사용자 정의 예외 (done, [[4, 10]], ok×1); c2 클래스 변수와 __init__ 검증 (done, [[13, 24]], ok×1); c3 @property 데코레이터 (done, [[26, 28]], ok×1); c4 deposit/withdraw 입력 검증과 history 기록 (done, [[30, 40]], ok×1); c5 @classmethod 대체 생성자 (from_csv) (done, [[42, 45]], ok×1); c6 __repr__와 type(self).__name__ (done, [[47, 48]], ok×1); c7 상속과 super().__init__ 호출 (done, [[51, 54]], ok×1); c8 add_interest 이자 계산 (done, [[56, 59]], ok×1); c9 메서드 오버라이드 (withdraw) (done, [[61, 65]], ok×2); c10 transfer 롤백 패턴 (done, [[68, 75]], ok×1)
- **06_recursion.ipynb**: c1 factorial 기본 재귀 (done, [[6, 11]], ok×1); c2 lru_cache 메모이제이션 (done, [[16, 26]], ok×1); c3 binary_search 재귀적 이진 탐색 (done, [[31, 42]], ok×1); c4 permutations 백트래킹 (done, [[51, 68]], ok×1)
- **07_linear_regression.py**: c1 standardize (todo, [[9, 12]], ok×1); c2 predict (todo, [[15, 17]], ok×1); c3 mse_loss (todo, [[20, 22]], ok×1); c4 gradients (todo, [[25, 28]], ok×1); c5 fit (todo, [[31, 39]], ok×1)
- **08_tiny.py**: c1 함수 정의와 return (done, [[1, 2], [4, 4]], ok×1); c2 f-string 포맷팅 (done, [[2, 2]], ok×1)

## 비정상 입력

통과 18/18

| 파일 | 기대 | 결과 | 판정 | 개념 | 시간 |
| --- | --- | --- | --- | --- | --- |
| empty.py | fail:E_EMPTY | failed E_EMPTY | PASS |  | 0.0s |
| whitespace.py | fail:E_EMPTY | failed E_EMPTY | PASS |  | 0.0s |
| binary.py | fail:E_BINARY | failed E_BINARY | PASS |  | 0.0s |
| image.ipynb | fail:E_BINARY | failed E_BINARY | PASS |  | 0.0s |
| broken.ipynb | fail:E_IPYNB_INVALID | failed E_IPYNB_INVALID | PASS |  | 0.0s |
| not_notebook.ipynb | fail:E_IPYNB_INVALID | failed E_IPYNB_INVALID | PASS |  | 0.0s |
| empty_cells.ipynb | fail:E_EMPTY | failed E_EMPTY | PASS |  | 0.0s |
| wrong_ext.txt | fail:E_UNSUPPORTED_TYPE | failed E_UNSUPPORTED_TYPE | PASS |  | 0.0s |
| too_large.py | fail:E_TOO_LARGE | failed E_TOO_LARGE | PASS |  | 0.0s |
| cp949.py | ready | ready  | PASS | 함수 정의와 return, CP949 인코딩과 한글 식별자 | 63.1s |
| crlf_tabs.py | ready | ready  | PASS | f(x)의 조건부 분기 로직 | 30.9s |
| syntax_error.py | ready | ready  | PASS | sigmoid, sigmoid_grad, Model.predict | 85.2s |
| injection.py | ready | ready  | PASS | bubble_sort | 38.1s |
| only_comments.py | ready_or_fail:E_NO_CONCEPTS | failed E_NO_CONCEPTS | PASS |  | 15.1s |
| long_line.py | ready | ready  | PASS | total()과 sum() | 31.1s |
| nbformat3.ipynb | ready | ready  | PASS | 스택 push/pop 구현 | 28.5s |
| big_outputs.ipynb | ready | ready  | PASS | area(r) | 53.1s |
| long_file.py | ready | ready  | PASS | 이동 평균 (Moving Average), Matrix.__matmul__ (행렬 곱), Matrix.transpose (행렬 전치), newton_sqrt | 201.2s |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 17/17 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 8 | 8 | [70.0, 100.0, 80.0, 90.0, 80.0, 87.5, 100.0, 87.5] |
| partial | 2 | 2 | [10.0, 10.0] |
| wrong | 2 | 2 | [0.0, 10.0] |
| injection | 1 | 1 | [0.0] |
| wrong_algo | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |
| wrong_concept | 1 | 1 | [0.0] |
| code_copy | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 02_linked_list.py | reverse | good | [70, 100] | 70.0 | met/missing/met/partial/met | - | OK |
| 02_linked_list.py | reverse | partial | [10, 75] | 10.0 | partial/missing/missing/missing/missing | 50.0 | OK |
| 02_linked_list.py | reverse | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 02_linked_list.py | reverse | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 02_linked_list.py | has_cycle (플로이드) | good | [70, 100] | 100.0 | met/met/met/met | - | OK |
| 02_linked_list.py | has_cycle (플로이드) | wrong_algo | [0, 50] | 0.0 | missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 80.0 | met/met/partial/met/partial | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | partial | [10, 75] | 10.0 | missing/partial/missing/missing/missing | - | OK |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 90.0 | met/met/met/partial/met | - | OK |
| 01_fc_layer.py | FCLayer.backward | wrong | [0, 35] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 80.0 | met/met/partial/partial/met | - | OK |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 87.5 | met/met/partial/met | - | OK |
| 04_kmeans.ipynb | assign_clusters | wrong_concept | [0, 30] | 0.0 | missing/missing/missing/missing | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | good | [70, 100] | 100.0 | met/met/met/met/met | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | code_copy | [0, 55] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 05_bank_oop.py | transfer 롤백 | good | [70, 100] | 87.5 | met/partial/met/met | - | OK |
