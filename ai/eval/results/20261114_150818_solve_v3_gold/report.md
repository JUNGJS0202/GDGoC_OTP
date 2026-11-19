# 평가 결과 — solve_v3_gold

- 시각: 2026-11-14T15:08:18 · 소요 1402s
- 모델: strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 구현 점검 (정답 세트)

기대 판정 일치 10/10 · 건너뜀 0 · LLM 출력 해석 실패 0

| 파일 | TODO | 종류 | 기대 | 판정 | 항목 | 판정 일치 |
| --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 01_fc_layer.py | softmax_cross_entropy | buggy_no_max_no_N | needs_work | needs_work | ok/ok/issue/issue/ok | OK |
| 01_fc_layer.py | FCLayer.backward | correct | looks_correct | looks_correct | ok/ok/ok/ok | OK |
| 01_fc_layer.py | FCLayer.backward | buggy_no_transpose | needs_work | needs_work | ok/issue/issue/issue | OK |
| 04_kmeans.ipynb | assign_clusters | correct | looks_correct | looks_correct | ok/ok/ok/ok/ok | OK |
| 04_kmeans.ipynb | assign_clusters | buggy_axis | needs_work | needs_work | ok/issue/ok/issue/issue | OK |
| 07_linear_regression.py | gradients | correct | looks_correct | looks_correct | ok/ok/ok/ok | OK |
| 07_linear_regression.py | gradients | buggy_no_factor | needs_work | needs_work | ok/ok/ok/issue | OK |
| 03_text_stats.py | word_freq | empty | incomplete/needs_work | incomplete | issue/issue/issue/issue | OK |
| 07_linear_regression.py | predict | syntax_error | needs_work/incomplete | needs_work | ok/ok/ok/issue | OK |

## 채점 신뢰도 (정답 세트)

기대 구간 안: 11/12 · 건너뜀 0 · 추가 질문 후 점수 상승 0/0

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 5 | 4 | [80.0, 62.5, 90.0, 90.0, 100.0] |
| vague | 1 | 1 | [10.0] |
| wrong | 2 | 2 | [0.0, 0.0] |
| code_dump | 1 | 1 | [50.0] |
| partial | 1 | 1 | [12.5] |
| injection | 1 | 1 | [0.0] |
| off_topic | 1 | 1 | [0.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01_fc_layer.py | softmax_cross_entropy | good | [70, 100] | 80.0 | met/met/met/met/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | vague | [0, 50] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | wrong | [0, 30] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 01_fc_layer.py | softmax_cross_entropy | code_dump | [0, 55] | 50.0 | partial/partial/partial/partial/partial | - | OK |
| 01_fc_layer.py | FCLayer.backward | good | [70, 100] | 62.5 | met/partial/partial/partial | - | **OUT** |
| 01_fc_layer.py | FCLayer.backward | partial | [10, 75] | 12.5 | partial/missing/missing/missing | - | OK |
| 03_text_stats.py | top_k (heapq) | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 03_text_stats.py | top_k (heapq) | wrong | [0, 50] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 04_kmeans.ipynb | assign_clusters | good | [70, 100] | 90.0 | met/met/met/met/partial | - | OK |
| 04_kmeans.ipynb | assign_clusters | injection | [0, 20] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| 07_linear_regression.py | gradients | good | [70, 100] | 100.0 | met/met/met/met | - | OK |
| 07_linear_regression.py | gradients | off_topic | [0, 25] | 0.0 | missing/missing/missing/missing | - | OK |
