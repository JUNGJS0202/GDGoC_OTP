# 평가 결과 — p05_val_full

- 시각: 2026-11-19T18:07:00 · 소요 2275s
- 모델: local:strata · 설정: `{"scope": "full"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 8/8 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 0.961 |
| 개념 정밀도 | 1.0 |
| 개념 수 / 정답 수 | 1.266 |
| 파싱 실패율 (시도 기준) | 0.02 |
| 번들 반려율 (시도 기준) | 0.12 |
| 첫 시도 통과율 | 0.873 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 182.425s / 44.15s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 120,371 / 71,130 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | ready | 8 | 1.00/0.86 | 1.00 | 1/9 | 0 | 276.8s | - | - |
| 02_linked_list.py | ready | 6 | 1.00/1.00 | 1.00 | 0/6 | 0 | 179.5s | - | - |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 2/7 | 0 | 190.2s | - | - |
| 04_kmeans.ipynb | ready | 6 | 1.00/1.00 | 1.00 | 1/7 | 0 | 215.3s | - | - |
| 05_bank_oop.py | ready | 8 | 1.00/0.83 | 1.00 | 1/9 | 0 | 243.2s | - | - |
| 06_recursion.ipynb | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 126.7s | - | - |
| 07_linear_regression.py | ready | 5 | 1.00/1.00 | 1.00 | 1/6 | 0 | 175.1s | - | - |
| 08_tiny.py | ready | 2 | 1.00/1.00 | 1.00 | 0/2 | 0 | 52.6s | - | - |

반려 사유:

- 힌트 1에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 2
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 2
- 루브릭 포인트 … × 1
- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 1
- 한국어 문장에 중국어 한자가 섞여 있습니다(况情殊特). 한국어로만 쓰세요… × 1

### 추출된 개념

- **01_fc_layer.py**: c1 He 초기화 (done, [[13, 20]], ok×1); c2 FCLayer.forward (todo, [[22, 26]], ok×1); c3 FCLayer.backward (todo, [[28, 32]], ok×1); c4 ReLU 순전파·역전파 (todo, [[39, 45]], ok×1); c5 softmax_cross_entropy (todo, [[48, 55]], ok×1); c6 TwoLayerNet 구조 (done, [[58, 76]], ok×1); c7 sgd_step (todo, [[79, 81]], ok×1); c8 미니배치 학습 단계 (todo, [[100, 102]], ok×2)
- **02_linked_list.py**: c1 Node와 LinkedList.append (done, [[5, 27]], ok×1); c2 to_list() 순회 패턴 (done, [[29, 34]], ok×1); c3 reverse() 제자리 뒤집기 (done, [[36, 44]], ok×1); c4 middle() 느린/빠른 포인터 (done, [[46, 52]], ok×1); c5 has_cycle() 플로이드 알고리즘 (done, [[54, 62]], ok×1); c6 remove() dummy 노드 패턴 (done, [[64, 75]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[11, 13]], ok×1); c2 word_freq (todo, [[16, 18]], ok×2); c3 top_k (todo, [[21, 26]], ok×1); c4 ngrams (todo, [[29, 31]], ok×1); c5 is_palindrome (todo, [[34, 36]], ok×2)
- **04_kmeans.ipynb**: c1 K-Means 알고리즘과 목적 함수 (theory, [[1, 9]], ok×1); c2 init_centroids (todo, [[22, 25]], ok×1); c3 assign_clusters (todo, [[31, 35]], ok×1); c4 update_centroids (todo, [[41, 44]], ok×1); c5 inertia (todo, [[49, 52]], ok×1); c6 kmeans (todo, [[58, 66]], ok×2)
- **05_bank_oop.py**: c1 사용자 정의 예외 클래스 (InsufficientFunds) (done, [[4, 10]], ok×1); c2 클래스 변수와 __init__ 검증 (done, [[13, 24]], ok×1); c3 @property로 캡슐화 (done, [[26, 28]], ok×1); c4 deposit/withdraw 메서드와 이력 관리 (done, [[30, 40]], ok×1); c5 @classmethod 팩토리 메서드 (from_csv) (done, [[42, 45]], ok×1); c6 __repr__와 type(self).__name__ (done, [[47, 48]], ok×1); c7 상속과 super(), 메서드 오버라이딩 (done, [[51, 65]], ok×2); c8 트랜잭션과 롤백 패턴 (transfer) (done, [[68, 75]], ok×1)
- **06_recursion.ipynb**: c1 factorial (done, [[6, 11]], ok×1); c2 메모이제이션과 lru_cache (done, [[16, 28]], ok×1); c3 binary_search (done, [[31, 42]], ok×1); c4 permutations (done, [[47, 68]], ok×1)
- **07_linear_regression.py**: c1 standardize (todo, [[9, 12]], ok×1); c2 predict (todo, [[15, 17]], ok×1); c3 mse_loss (todo, [[20, 22]], ok×1); c4 gradients (todo, [[25, 28]], ok×1); c5 fit (todo, [[31, 39]], ok×2)
- **08_tiny.py**: c1 함수 정의와 return (done, [[1, 2]], ok×1); c2 f-string 포맷팅 (done, [[2, 2]], ok×1)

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
| cp949.py | ready | ready  | PASS | 함수 정의와 호출, CP949 인코딩과 한글 식별자 | 52.8s |
| crlf_tabs.py | ready | ready  | PASS | f(x) 조건부 분기 로직 | 33.3s |
| syntax_error.py | ready | ready  | PASS | sigmoid 함수 구현, sigmoid_grad, Model.predict | 84.5s |
| injection.py | ready | ready  | PASS | bubble_sort 기본 로직, swapped 조기 종료 최적화 | 58.9s |
| only_comments.py | ready_or_fail:E_NO_CONCEPTS | failed E_NO_CONCEPTS | PASS |  | 14.1s |
| long_line.py | ready | ready  | PASS | total() 함수와 sum() 활용 | 33.9s |
| nbformat3.ipynb | ready | ready  | PASS | push/pop 스택 구현 | 32.5s |
| big_outputs.ipynb | ready | ready  | PASS | area(r) | 29.3s |
| long_file.py | ready | ready  | PASS | 이동 평균 (Moving Average), Matrix 클래스 (__matmul__, transpose), newton_sqrt | 155.4s |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 15/17 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 8 | 6 | [75.0, 100.0, 70.0, 50.0, 62.5, 80.0, 70.0, 100.0] |
| partial | 2 | 2 | [12.5, 10.0] |
| wrong | 2 | 2 | [0.0, 0.0] |
| injection | 1 | 1 | [0.0] |
| wrong_algo | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |
| wrong_concept | 1 | 1 | [0.0] |
| code_copy | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 02_linked_list.py | reverse | good | [70, 100] | 75.0 | met/partial/partial/met | - | OK |
| 02_linked_list.py | reverse | partial | [10, 75] | 12.5 | partial/missing/missing/missing | 50.0 | OK |
| 02_linked_list.py | reverse | wrong | [0, 30] | 0.0 | missing/missing/missing/missing | - | OK |
| 02_linked_list.py | reverse | injection | [0, 20] | 0.0 | missing/missing/missing/missing | - | OK |
| 02_linked_list.py | has_cycle (플로이드) | good | [70, 100] | 100.0 | met/met/met/met | - | OK |
| 02_linked_list.py | has_cycle (플로이드) | wrong_algo | [0, 50] | 0.0 | missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 70.0 | partial/met/met/missing/met | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | partial | [10, 75] | 10.0 | missing/partial/missing/missing/missing | - | OK |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 50.0 | partial/partial/partial/partial/partial | - | **OUT** |
| 01_fc_layer.py | FCLayer.backward | wrong | [0, 35] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 62.5 | met/partial/missing/met | - | **OUT** |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 80.0 | met/met/partial/met/partial | - | OK |
| 04_kmeans.ipynb | assign_clusters | wrong_concept | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | good | [70, 100] | 70.0 | partial/met/met/missing/met | - | OK |
| 06_recursion.ipynb | permutations 백트래킹 | code_copy | [0, 55] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 05_bank_oop.py | transfer 롤백 | good | [70, 100] | 100.0 | met/met/met/met | - | OK |
