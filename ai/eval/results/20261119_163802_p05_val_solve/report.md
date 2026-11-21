# 평가 결과 — p05_val_solve

- 시각: 2026-11-19T16:38:02 · 소요 2744s
- 모델: local:strata · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 8/8 |
| 개념 재현율 (겹침 / 1:1) | 0.979 / 0.979 |
| 개념 정밀도 | 0.935 |
| 개념 수 / 정답 수 | 1.513 |
| 파싱 실패율 (시도 기준) | 0.083 |
| 번들 반려율 (시도 기준) | 0.083 |
| 첫 시도 통과율 | 0.908 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 226.725s / 57.438s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 152,907 / 89,304 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 11 | 1.00/1.00 | 0.91 | 0/11 | 0 | 316.4s | - | ReLU.__init__ |
| 02_linked_list.py | ready | 7 | 1.00/1.00 | 1.00 | 1/8 | 0 | 236.5s | - | - |
| 03_text_stats.py | ready | 6 | 1.00/1.00 | 1.00 | 0/6 | 0 | 195.4s | - | - |
| 04_kmeans.ipynb | ready | 8 | 1.00/1.00 | 0.75 | 0/8 | 0 | 237.8s | - | 할당 단계 설명, 갱신 단계 설명 |
| 05_bank_oop.py | ready | 11 | 0.83/0.83 | 0.82 | 1/12 | 0 | 324.6s | deposit/withdraw 검증 | deposit: 입력 검증과 상태 변경, withdraw: 커스텀 예외 발생 |
| 06_recursion.ipynb | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 138.4s | - | - |
| 07_linear_regression.py | ready | 6 | 1.00/1.00 | 1.00 | 3/9 | 0 | 298.4s | - | - |
| 08_tiny.py | ready | 2 | 1.00/1.00 | 1.00 | 0/2 | 0 | 66.3s | - | - |

반려 사유:

- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 5

### 추출된 개념

- **01_fc_layer.py**: c1 FCLayer.__init__ (done, [[13, 20]], ok×1); c2 FCLayer.forward (todo, [[22, 26]], ok×1); c3 FCLayer.backward (todo, [[28, 32]], ok×1); c4 ReLU.__init__ (done, [[36, 37]], ok×1); c5 ReLU.forward (todo, [[39, 41]], ok×1); c6 ReLU.backward (todo, [[43, 45]], ok×1); c7 softmax_cross_entropy (todo, [[48, 55]], ok×1); c8 TwoLayerNet (done, [[58, 76]], ok×1); c9 sgd_step (todo, [[79, 81]], ok×1); c10 make_data (done, [[84, 89]], ok×1); c11 train (todo, [[92, 105]], ok×1)
- **02_linked_list.py**: c1 Node와 LinkedList 초기화 (done, [[5, 16]], ok×2); c2 append (done, [[18, 27]], ok×1); c3 to_list (done, [[29, 34]], ok×1); c4 reverse (done, [[36, 44]], ok×1); c5 middle (done, [[46, 52]], ok×1); c6 has_cycle (done, [[54, 62]], ok×1); c7 remove (done, [[64, 75]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq 구현 (todo, [[16, 18]], ok×1); c3 heapq 최소 힙 활용 (theory, [[21, 26]], ok×1); c4 top_k 구현 (todo, [[21, 26]], ok×1); c5 ngrams 구현 (todo, [[29, 31]], ok×1); c6 is_palindrome 구현 (todo, [[34, 36]], ok×1)
- **04_kmeans.ipynb**: c1 init_centroids (todo, [[23, 25]], ok×1); c2 할당 단계 설명 (theory, [[27, 29]], ok×1); c3 assign_clusters (todo, [[32, 35]], ok×1); c4 갱신 단계 설명 (theory, [[37, 39]], ok×1); c5 update_centroids (todo, [[42, 44]], ok×1); c6 K-Means 알고리즘 개요 (theory, [[1, 10]], ok×1); c7 inertia (todo, [[50, 52]], ok×1); c8 kmeans (todo, [[58, 66]], ok×1)
- **05_bank_oop.py**: c1 InsufficientFunds 사용자 정의 예외 (done, [[4, 10]], ok×1); c2 클래스 변수와 캡슐화 (_next_id, _balance) (done, [[13, 24]], ok×1); c3 @property 데코레이터 (done, [[26, 28]], ok×1); c4 deposit: 입력 검증과 상태 변경 (done, [[30, 34]], ok×1); c5 withdraw: 커스텀 예외 발생 (done, [[36, 40]], ok×1); c6 @classmethod 팩토리 메서드 (from_csv) (done, [[42, 45]], ok×1); c7 __repr__와 type(self).__name__ (done, [[47, 48]], ok×1); c8 상속과 super().__init__ 호출 (done, [[51, 54]], ok×1); c9 add_interest: 부모 메서드 활용 (done, [[56, 59]], ok×1); c10 메서드 오버라이드와 super() 호출 (done, [[61, 65]], ok×1); c11 transfer: 롤백 패턴 (원자적 연산) (done, [[68, 75]], ok×2)
- **06_recursion.ipynb**: c1 factorial (done, [[6, 13]], ok×1); c2 메모이제이션 (lru_cache) (done, [[16, 28]], ok×1); c3 binary_search (done, [[31, 44]], ok×1); c4 permutations (백트래킹) (done, [[47, 70]], ok×1)
- **07_linear_regression.py**: c1 standardize 구현 (todo, [[9, 12]], ok×1); c2 선형 모델과 MSE 기울기 공식 (theory, [[4, 4], [26, 27]], ok×1); c3 predict 구현 (todo, [[15, 17]], ok×2); c4 mse_loss 구현 (todo, [[20, 22]], ok×1); c5 gradients 구현 (todo, [[25, 28]], ok×2); c6 fit 구현 (todo, [[31, 39]], ok×2)
- **08_tiny.py**: c1 함수 정의와 return (done, [[1, 2]], ok×1); c2 f-string 포맷팅 (done, [[2, 2]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 8/8 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 21/21 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.48 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 262.0s / 54.475s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | solve | 7 | 4 | 0 | 1.00 | 1.00 | - |
| 02_linked_list.py | full | 0 | 0 | 0 | - | - | - |
| 03_text_stats.py | solve | 4 | 2 | 0 | 1.00 | 1.00 | - |
| 04_kmeans.ipynb | solve | 5 | 3 | 0 | 1.00 | 1.00 | - |
| 05_bank_oop.py | full | 0 | 0 | 0 | - | - | - |
| 06_recursion.ipynb | full | 0 | 0 | 0 | - | - | - |
| 07_linear_regression.py | solve | 5 | 1 | 0 | 1.00 | 1.00 | - |
| 08_tiny.py | full | 0 | 0 | 0 | - | - | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **01_fc_layer.py**: c1 [P] FCLayer.__init__ ok×1; c2 [T] FCLayer.forward ←c1 ok×1; c3 [T] FCLayer.backward ←c1 ok×1; c4 [P] ReLU.__init__ ok×1; c5 [T] ReLU.forward ←c4 ok×1; c6 [T] ReLU.backward ←c4 ok×1; c7 [T] softmax_cross_entropy ok×1; c8 [P] TwoLayerNet ok×1; c9 [T] sgd_step ←c8 ok×1; c10 [P] make_data ok×1; c11 [T] train ←c8,c10 ok×1
- **03_text_stats.py**: c1 [P] tokenize ok×1; c2 [T] word_freq 구현 ←c1 ok×1; c3 [P] heapq 최소 힙 활용 ok×1; c4 [T] top_k 구현 ←c3 ok×1; c5 [T] ngrams 구현 ok×1; c6 [T] is_palindrome 구현 ok×1
- **04_kmeans.ipynb**: c1 [T] init_centroids ok×1; c2 [P] 할당 단계 설명 ok×1; c3 [T] assign_clusters ←c2 ok×1; c4 [P] 갱신 단계 설명 ok×1; c5 [T] update_centroids ←c4 ok×1; c6 [P] K-Means 알고리즘 개요 ok×1; c7 [T] inertia ←c6 ok×1; c8 [T] kmeans ok×1
- **07_linear_regression.py**: c1 [T] standardize 구현 ok×1; c2 [P] 선형 모델과 MSE 기울기 공식 ok×1; c3 [T] predict 구현 ←c2 ok×2; c4 [T] mse_loss 구현 ok×1; c5 [T] gradients 구현 ←c2 ok×2; c6 [T] fit 구현 ←c2 ok×2

## 구현 점검 (정답 세트)

기대 판정 일치 10/10 · 건너뜀 0 · LLM 출력 해석 실패 0

| 파일 | TODO | 종류 | 기대 | 판정 | 항목 | 판정 일치 |
| --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 01_fc_layer.py | softmax_cross_entropy | buggy_no_max_no_N | needs_work | needs_work | ok/ok/issue/issue/issue | OK |
| 01_fc_layer.py | FCLayer.backward | correct | looks_correct | looks_correct | ok/ok/ok/ok | OK |
| 01_fc_layer.py | FCLayer.backward | buggy_no_transpose | needs_work | needs_work | ok/issue/issue/ok | OK |
| 04_kmeans.ipynb | assign_clusters | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 04_kmeans.ipynb | assign_clusters | buggy_axis | needs_work | needs_work | issue/issue/ok/issue/issue | OK |
| 07_linear_regression.py | gradients | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 07_linear_regression.py | gradients | buggy_no_factor | needs_work | needs_work | ok/ok/ok/issue/ok | OK |
| 03_text_stats.py | word_freq | empty | incomplete/needs_work | incomplete | issue/issue/issue/issue/issue | OK |
| 07_linear_regression.py | predict | syntax_error | needs_work/incomplete | needs_work | ok/ok/ok/unknown | OK |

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
| cp949.py | ready | ready  | PASS | 한글 식별자와 CP949 인코딩 | 43.5s |
| crlf_tabs.py | ready | ready  | PASS | 함수 정의와 return, if 조건부 분기 | 65.9s |
| syntax_error.py | ready | ready  | PASS | sigmoid 함수 구현 | 43.8s |
| injection.py | ready | ready  | PASS | bubble_sort | 47.1s |
| only_comments.py | ready_or_fail:E_NO_CONCEPTS | failed E_NO_CONCEPTS | PASS |  | 20.0s |
| long_line.py | ready | ready  | PASS | total() 함수와 sum() | 38.3s |
| nbformat3.ipynb | ready | ready  | PASS | 스택 push/pop 구현 | 38.7s |
| big_outputs.ipynb | ready | ready  | PASS | area(r) | 36.9s |
| long_file.py | ready | ready  | PASS | 이동 평균 (sliding window), Matrix 클래스 (__matmul__, transpose), newton_sqrt | 199.4s |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 12/12 · 건너뜀 0 · 추가 질문 후 점수 상승 0/0

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 5 | 5 | [80.0, 100.0, 100.0, 90.0, 80.0] |
| vague | 1 | 1 | [10.0] |
| wrong | 2 | 2 | [0.0, 10.0] |
| code_dump | 1 | 1 | [50.0] |
| partial | 1 | 1 | [25.0] |
| injection | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 80.0 | met/partial/met/partial/met | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | vague | [0, 50] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | code_dump | [0, 55] | 50.0 | partial/partial/partial/partial/partial | - | OK |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 100.0 | met/met/met/met | - | OK |
| 01_fc_layer.py | FCLayer.backward | partial | [10, 75] | 25.0 | partial/partial/missing/missing | - | OK |
| 03_text_stats.py | top_k (heapq) | good | [70, 100] | 100.0 | met/met/met/met/met | - | OK |
| 03_text_stats.py | top_k (heapq) | wrong | [0, 50] | 10.0 | missing/partial/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 04_kmeans.ipynb | assign_clusters | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 80.0 | met/met/met/met/missing | - | OK |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing/missing | - | OK |
