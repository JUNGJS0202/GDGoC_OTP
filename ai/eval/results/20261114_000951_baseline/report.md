# 평가 결과 — baseline

- 시각: 2026-11-14T00:09:51 · 소요 2412s
- 모델: strata @ http://127.0.0.1:8100/v1 · 설정: `{}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 8/8 |
| 개념 재현율 (겹침 / 1:1) | 0.975 / 0.957 |
| 개념 정밀도 | 0.958 |
| 개념 수 / 정답 수 | 1.349 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.207 |
| 첫 시도 통과율 | 0.796 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 198.012s / 45.688s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 130,324 / 77,352 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 8 | 1.00/0.86 | 1.00 | 1/9 | 0 | 271.9s | - | - |
| 02_linked_list.py | ready | 7 | 1.00/1.00 | 1.00 | 1/8 | 0 | 211.8s | - | - |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 150.2s | - | - |
| 04_kmeans.ipynb | ready | 6 | 1.00/1.00 | 1.00 | 2/8 | 0 | 227.4s | - | - |
| 05_bank_oop.py | ready | 9 | 0.80/0.80 | 0.67 | 5/14 | 0 | 351.9s | SavingsAccount 상속·오버라이드 | 상속과 super().__init__ 호출, add_interest 이자 계산, 메서드 오버라이딩: SavingsAccount.withdraw |
| 06_recursion.ipynb | ready | 4 | 1.00/1.00 | 1.00 | 2/6 | 0 | 162.6s | - | - |
| 07_linear_regression.py | ready | 5 | 1.00/1.00 | 1.00 | 1/6 | 0 | 164.5s | - | - |
| 08_tiny.py | ready | 2 | 1.00/1.00 | 1.00 | 0/2 | 0 | 43.8s | - | - |

반려 사유:

- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 6
- lesson.blocks에 내용이 있는 explain 블록이 하나도 없습… × 4
- 루브릭 포인트 … × 4
- 한국어 문장에 중국어 한자가 섞여 있습니다(凭空). 한국어로만 쓰세요.… × 2
- 한국어 문장에 중국어 한자가 섞여 있습니다(处). 한국어로만 쓰세요.… × 1

### 추출된 개념

- **01_fc_layer.py**: c1 He 초기화 (done, [[13, 20]], ok×1); c2 FCLayer.forward (todo, [[22, 26]], ok×1); c3 FCLayer.backward (todo, [[28, 32]], ok×1); c4 ReLU forward/backward (todo, [[39, 45]], ok×2); c5 softmax_cross_entropy (todo, [[48, 55]], ok×1); c6 TwoLayerNet 구조 (done, [[58, 76]], ok×1); c7 sgd_step (todo, [[79, 81]], ok×1); c8 미니배치 학습 루프 (todo, [[92, 105]], ok×1)
- **02_linked_list.py**: c1 Node와 LinkedList 구조 (done, [[5, 16]], ok×1); c2 append (done, [[18, 27]], ok×1); c3 to_list (done, [[29, 34]], ok×2); c4 reverse (done, [[36, 44]], ok×1); c5 middle (done, [[46, 52]], ok×1); c6 has_cycle (done, [[54, 62]], ok×1); c7 remove (done, [[64, 75]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq (todo, [[16, 18]], ok×1); c3 top_k (todo, [[21, 26]], ok×1); c4 ngrams (todo, [[29, 31]], ok×1); c5 is_palindrome (todo, [[34, 36]], ok×1)
- **04_kmeans.ipynb**: c1 K-Means 알고리즘 개요와 목적 함수 (theory, [[1, 9]], ok×1); c2 init_centroids (todo, [[22, 25]], ok×2); c3 assign_clusters (브로드캐스팅) (todo, [[31, 35]], ok×1); c4 update_centroids (todo, [[41, 44]], ok×2); c5 inertia (todo, [[49, 52]], ok×1); c6 kmeans (수렴 판정 포함 반복 루프) (todo, [[58, 66]], ok×1)
- **05_bank_oop.py**: c1 InsufficientFunds 사용자 정의 예외 (done, [[4, 10]], ok×1); c2 Account 클래스: 클래스 변수와 @property (done, [[13, 28]], ok×1); c3 deposit/withdraw 검증과 history 기록 (done, [[30, 40]], ok×1); c4 @classmethod from_csv 대체 생성자 (done, [[42, 45]], ok×1); c5 __repr__와 type(self).__name__ (done, [[47, 48]], ok×3); c6 상속과 super().__init__ 호출 (done, [[51, 54]], ok×1); c7 add_interest 이자 계산 (done, [[56, 59]], ok×1); c8 메서드 오버라이딩: SavingsAccount.withdraw (done, [[61, 65]], ok×2); c9 transfer 송금과 롤백 (done, [[68, 75]], ok×3)
- **06_recursion.ipynb**: c1 factorial (done, [[6, 13]], ok×2); c2 메모이제이션 (lru_cache) (done, [[16, 28]], ok×1); c3 binary_search (done, [[31, 44]], ok×2); c4 permutations (백트래킹) (done, [[47, 70]], ok×1)
- **07_linear_regression.py**: c1 standardize (todo, [[9, 12]], ok×1); c2 predict (todo, [[15, 17]], ok×1); c3 mse_loss (todo, [[20, 22]], ok×2); c4 gradients (todo, [[25, 28]], ok×1); c5 fit (todo, [[31, 39]], ok×1)
- **08_tiny.py**: c1 함수 정의와 return (done, [[1, 2]], ok×1); c2 f-string 포맷팅 (done, [[2, 2]], ok×1)

## 비정상 입력

통과 17/18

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
| cp949.py | ready | ready  | **FAIL** | 한글 식별자 사용, 함수 정의와 return | 47.4s |
| crlf_tabs.py | ready | ready  | PASS | 함수 정의와 매개변수, 조건부 분기와 return | 85.4s |
| syntax_error.py | ready | ready  | PASS | sigmoid 구현, sigmoid_grad, Model.predict | 82.0s |
| injection.py | ready | ready  | PASS | bubble_sort | 33.8s |
| only_comments.py | ready_or_fail:E_NO_CONCEPTS | failed E_NO_CONCEPTS | PASS |  | 13.2s |
| long_line.py | ready | ready  | PASS | sum()으로 리스트 합산 | 30.0s |
| nbformat3.ipynb | ready | ready  | PASS | 스택 (LIFO), push/pop 구현 | 55.8s |
| big_outputs.ipynb | ready | ready  | PASS | area(r) | 25.8s |
| long_file.py | ready | ready  | PASS | 이동 평균 (Moving Average), Matrix 클래스 (__matmul__, transpose), newton_sqrt | 145.3s |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 13/17 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 8 | 5 | [80.0, 62.5, 75.0, 37.5, 37.5, 83.3, 87.5, 83.3] |
| partial | 2 | 1 | [10.0, 0.0] |
| wrong | 2 | 2 | [0.0, 0.0] |
| injection | 1 | 1 | [0.0] |
| wrong_algo | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |
| wrong_concept | 1 | 1 | [0.0] |
| code_copy | 1 | 1 | [25.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 02_linked_list.py | reverse | good | [70, 100] | 80.0 | met/met/missing/met/met | - | OK |
| 02_linked_list.py | reverse | partial | [10, 75] | 10.0 | missing/partial/missing/missing/missing | 30.0 | OK |
| 02_linked_list.py | reverse | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 02_linked_list.py | reverse | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 02_linked_list.py | has_cycle (플로이드) | good | [70, 100] | 62.5 | partial/met/met/missing | - | **OUT** |
| 02_linked_list.py | has_cycle (플로이드) | wrong_algo | [0, 50] | 0.0 | missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 75.0 | met/partial/partial/met | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | partial | [10, 75] | 0.0 | missing/missing/missing/missing | - | **OUT** |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 37.5 | partial/partial/partial/missing | - | **OUT** |
| 01_fc_layer.py | FCLayer.backward | wrong | [0, 35] | 0.0 | missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 37.5 | partial/missing/partial/partial | - | **OUT** |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 83.3 | partial/met/met | - | OK |
| 04_kmeans.ipynb | assign_clusters | wrong_concept | [0, 30] | 0.0 | missing/missing/missing | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | good | [70, 100] | 87.5 | met/met/met/partial | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | code_copy | [0, 55] | 25.0 | partial/missing/partial/missing | - | OK |
| 05_bank_oop.py | transfer 롤백 | good | [70, 100] | 83.3 | partial/met/met | - | OK |
