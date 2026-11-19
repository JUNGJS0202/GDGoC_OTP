# 평가 결과 — solve_v1

- 시각: 2026-11-14T13:22:17 · 소요 3550s
- 모델: strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 8/8 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 0.964 |
| 개념 정밀도 | 0.932 |
| 개념 수 / 정답 수 | 1.282 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.039 |
| 첫 시도 통과율 | 0.859 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 202.675s / 56.513s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 131,472 / 80,365 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 8 | 1.00/0.71 | 0.88 | 0/8 | 0 | 261.0s | - | ReLU 클래스 구조 |
| 02_linked_list.py | ready | 7 | 1.00/1.00 | 1.00 | 0/7 | 0 | 211.1s | - | - |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 176.8s | - | - |
| 04_kmeans.ipynb | ready | 8 | 1.00/1.00 | 0.75 | 1/9 | 0 | 282.5s | - | 브로드캐스팅 힌트, 수렴 조건 |
| 05_bank_oop.py | ready | 10 | 1.00/1.00 | 1.00 | 0/10 | 0 | 299.5s | - | - |
| 06_recursion.ipynb | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 134.8s | - | - |
| 07_linear_regression.py | ready | 6 | 1.00/1.00 | 0.83 | 0/6 | 0 | 199.5s | - | 모델 정의 y = Xw + b |
| 08_tiny.py | ready | 1 | 1.00/1.00 | 1.00 | 1/2 | 0 | 56.2s | - | - |

반려 사유:

- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 1
- 루브릭 포인트 … × 1

### 추출된 개념

- **01_fc_layer.py**: c1 FCLayer 클래스 구조 (done, [[10, 20]], ok×1); c2 FCLayer forward/backward 구현 (todo, [[22, 32]], ok×1); c3 ReLU 클래스 구조 (done, [[35, 37]], ok×1); c4 ReLU forward/backward 구현 (todo, [[39, 45]], ok×1); c5 softmax_cross_entropy 구현 (todo, [[48, 55]], ok×1); c6 TwoLayerNet 클래스 (done, [[58, 76]], ok×1); c7 sgd_step 구현 (todo, [[79, 81]], ok×1); c8 train 미니배치 학습 루프 (todo, [[92, 105]], ok×1)
- **02_linked_list.py**: c1 Node와 LinkedList 초기화 (done, [[5, 16]], ok×1); c2 append (done, [[18, 27]], ok×1); c3 to_list 순회 (done, [[29, 34]], ok×1); c4 reverse 제자리 뒤집기 (done, [[36, 44]], ok×1); c5 middle 느린/빠른 포인터 (done, [[46, 52]], ok×1); c6 has_cycle 플로이드 알고리즘 (done, [[54, 62]], ok×1); c7 remove 더미 노드 활용 (done, [[64, 75]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq (todo, [[16, 18]], ok×1); c3 top_k (todo, [[21, 26]], ok×1); c4 ngrams (todo, [[29, 31]], ok×1); c5 is_palindrome (todo, [[34, 36]], ok×1)
- **04_kmeans.ipynb**: c1 init_centroids 구현 (todo, [[23, 25]], ok×1); c2 K-Means 알고리즘 및 관성 공식 (theory, [[1, 10]], ok×2); c3 브로드캐스팅 힌트 (theory, [[27, 29]], ok×1); c4 assign_clusters 구현 (todo, [[32, 35]], ok×1); c5 update_centroids 구현 (todo, [[42, 44]], ok×1); c6 inertia 구현 (todo, [[50, 52]], ok×1); c7 수렴 조건 (theory, [[54, 56]], ok×1); c8 kmeans 구현 (todo, [[58, 66]], ok×1)
- **05_bank_oop.py**: c1 InsufficientFunds 사용자 정의 예외 (done, [[4, 10]], ok×1); c2 Account 클래스 변수와 생성자 검증 (done, [[13, 24]], ok×1); c3 @property 데코레이터 (done, [[26, 28]], ok×1); c4 deposit/withdraw 메서드 (done, [[30, 40]], ok×1); c5 @classmethod 대체 생성자 (from_csv) (done, [[42, 45]], ok×1); c6 __repr__와 type(self).__name__ (done, [[47, 48]], ok×1); c7 상속과 super().__init__ (done, [[51, 54]], ok×1); c8 add_interest - 부모 메서드 재사용 (done, [[56, 59]], ok×1); c9 메서드 오버라이딩 (withdraw) (done, [[61, 65]], ok×1); c10 transfer 원자적 연산과 롤백 (done, [[68, 75]], ok×1)
- **06_recursion.ipynb**: c1 factorial 재귀 (done, [[6, 13]], ok×1); c2 메모이제이션 (lru_cache) (theory, [[16, 28]], ok×1); c3 binary_search 재귀 (done, [[31, 44]], ok×1); c4 permutations 백트래킹 (done, [[47, 70]], ok×1)
- **07_linear_regression.py**: c1 standardize 구현 (todo, [[9, 12]], ok×1); c2 모델 정의 y = Xw + b (theory, [[1, 5]], ok×1); c3 predict 구현 (todo, [[15, 17]], ok×1); c4 mse_loss 구현 (todo, [[20, 22]], ok×1); c5 gradients 구현 (todo, [[25, 28]], ok×1); c6 fit 구현 (todo, [[31, 39]], ok×1)
- **08_tiny.py**: c1 함수 정의와 f-string (done, [[1, 2]], ok×2)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 8/8 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 0.929 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 21/21 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.42 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 229.95s / 55.1s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | solve | 5 | 3 | 0 | 1.00 | 1.00 | - |
| 02_linked_list.py | full | 0 | 0 | 0 | - | - | - |
| 03_text_stats.py | solve | 4 | 1 | 0 | 1.00 | 1.00 | - |
| 04_kmeans.ipynb | solve | 5 | 3 | 0 | 1.00 | 1.00 | - |
| 05_bank_oop.py | full | 0 | 0 | 0 | - | - | - |
| 06_recursion.ipynb | full | 0 | 0 | 0 | - | - | - |
| 07_linear_regression.py | solve | 5 | 1 | 0 | 1.00 | 1.00 | - |
| 08_tiny.py | full | 0 | 0 | 0 | - | - | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **01_fc_layer.py**: c1 [P] FCLayer 클래스 구조 ok×1; c2 [T] FCLayer forward/backward 구현 ←c1 ok×1; c3 [P] ReLU 클래스 구조 ok×1; c4 [T] ReLU forward/backward 구현 ←c3 ok×1; c5 [T] softmax_cross_entropy 구현 ok×1; c6 [P] TwoLayerNet 클래스 ok×1; c7 [T] sgd_step 구현 ←c6 ok×1; c8 [T] train 미니배치 학습 루프 ←c6 ok×1
- **03_text_stats.py**: c1 [P] tokenize ok×1; c2 [T] word_freq ←c1 ok×1; c3 [T] top_k ok×1; c4 [T] ngrams ok×1; c5 [T] is_palindrome ok×1
- **04_kmeans.ipynb**: c1 [T] init_centroids 구현 ok×1; c2 [P] K-Means 알고리즘 및 관성 공식 ok×2; c3 [P] 브로드캐스팅 힌트 ok×1; c4 [T] assign_clusters 구현 ←c2,c3 ok×1; c5 [T] update_centroids 구현 ←c2 ok×1; c6 [T] inertia 구현 ←c2 ok×1; c7 [P] 수렴 조건 ok×1; c8 [T] kmeans 구현 ←c2,c7 ok×1
- **07_linear_regression.py**: c1 [T] standardize 구현 ok×1; c2 [P] 모델 정의 y = Xw + b ok×1; c3 [T] predict 구현 ←c2 ok×1; c4 [T] mse_loss 구현 ok×1; c5 [T] gradients 구현 ←c2 ok×1; c6 [T] fit 구현 ok×1

## 구현 점검 (정답 세트)

기대 판정 일치 9/10 · 건너뜀 0 · LLM 출력 해석 실패 0

| 파일 | TODO | 종류 | 기대 | 판정 | 항목 | 판정 일치 |
| --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 01_fc_layer.py | softmax_cross_entropy | buggy_no_max_no_N | needs_work | needs_work | ok/ok/issue/issue/issue | OK |
| 01_fc_layer.py | FCLayer.backward | correct | looks_correct | incomplete | issue/issue/ok/issue/ok | **OUT** |
| 01_fc_layer.py | FCLayer.backward | buggy_no_transpose | needs_work | needs_work | issue/issue/issue/issue/issue | OK |
| 04_kmeans.ipynb | assign_clusters | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 04_kmeans.ipynb | assign_clusters | buggy_axis | needs_work | needs_work | issue/issue/issue/issue/issue | OK |
| 07_linear_regression.py | gradients | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 07_linear_regression.py | gradients | buggy_no_factor | needs_work | needs_work | ok/issue/issue/ok/issue | OK |
| 03_text_stats.py | word_freq | empty | incomplete/needs_work | incomplete | issue/issue/issue/issue | OK |
| 07_linear_regression.py | predict | syntax_error | needs_work/incomplete | needs_work | ok/ok/ok/issue | OK |

## 관찰 (라벨 없음, 튜닝에 쓰지 않음)

| 파일 | 상태 | 범위 | 개념 | task | prereq | 규칙 추가 | TODO 위치 덮음 | 반려/시도 | 실패 | 시간 | 첫 레슨 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| (수업 과제 노트북, 저장소 미포함) | ready  | solve | 23 | 18 | 5 | 0 | 22/22 | 3/26 | 0 | 954.6s | 182.3s |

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
| cp949.py | ready | ready  | PASS | 한글 식별자와 CP949 인코딩 | 60.1s |
| crlf_tabs.py | ready | ready  | PASS | f(x) 조건부 반환 | 40.4s |
| syntax_error.py | ready | ready  | PASS | sigmoid 함수 구현 | 38.8s |
| injection.py | ready | ready  | PASS | bubble_sort 기본 알고리즘, swapped 플래그에 의한 조기 종료 | 81.9s |
| only_comments.py | ready_or_fail:E_NO_CONCEPTS | failed E_NO_CONCEPTS | PASS |  | 21.0s |
| long_line.py | ready | ready  | PASS | sum()으로 리스트 합계 구하기 | 41.3s |
| nbformat3.ipynb | ready | ready  | PASS | 스택 구현 (push, pop) | 40.6s |
| big_outputs.ipynb | ready | ready  | PASS | area(r) | 57.4s |
| long_file.py | ready | ready  | PASS | 이동 평균 (Moving Average), Matrix 클래스 (__matmul__, transpose), newton_sqrt | 195.8s |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 11/12 · 건너뜀 0 · 추가 질문 후 점수 상승 0/0

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 5 | 5 | [100.0, 80.0, 90.0, 90.0, 90.0] |
| vague | 1 | 1 | [10.0] |
| wrong | 2 | 2 | [0.0, 10.0] |
| code_dump | 1 | 0 | [100.0] |
| partial | 1 | 1 | [10.0] |
| injection | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 100.0 | met/met/met/met/met | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | vague | [0, 50] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | code_dump | [0, 55] | 100.0 | met/met/met/met/met | - | **OUT** |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 80.0 | partial/partial/met/met/met | - | OK |
| 01_fc_layer.py | FCLayer.backward | partial | [10, 75] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| 03_text_stats.py | top_k (heapq) | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 03_text_stats.py | top_k (heapq) | wrong | [0, 50] | 10.0 | missing/partial/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 04_kmeans.ipynb | assign_clusters | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 90.0 | met/met/met/partial/met | - | OK |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing/missing | - | OK |
