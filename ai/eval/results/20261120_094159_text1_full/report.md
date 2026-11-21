# 평가 결과 — text1_full

- 시각: 2026-11-20T09:41:59 · 소요 696s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "full"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 4/4 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 1.0 |
| 개념 수 / 정답 수 | 1.062 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.0 |
| 첫 시도 통과율 | 1.0 |
| 재생성 후 통과율 | None |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 121.625s / 46.425s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 31,956 / 24,226 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 106.9s | - | - |
| prob_calc.md | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 141.0s | - | - |
| db_mixed.txt | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 98.7s | - | - |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 139.9s | - | - |

### 추출된 개념

- **ds_essay.txt**: c1 배열 기반 리스트 vs 연결 리스트 비교 (todo, [[5, 5]], ok×1); c2 해시 테이블 충돌과 체이닝·개방 주소법 비교 (todo, [[7, 7]], ok×1); c3 BST 편향과 균형 트리 (todo, [[9, 9]], ok×1)
- **prob_calc.md**: c1 확률 계산 (표본 공간과 사건) (todo, [[5, 6]], ok×1); c2 반복문의 시간 복잡도 분석 (Big-O) (todo, [[8, 15]], ok×1); c3 마스터 정리 (Master Theorem) (todo, [[17, 18]], ok×1); c4 순열과 조합의 차이 (todo, [[20, 21]], ok×1)
- **db_mixed.txt**: c1 정규화 이상(anomaly) (theory, [[3, 7]], ok×1); c2 SQL 질의 작성 (JOIN·GROUP BY·HAVING·ORDER BY) (todo, [[3, 5], [9, 9]], ok×1); c3 WHERE vs HAVING (theory, [[11, 11]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[12, 14]], ok×1); c2 word_freq (todo, [[17, 19], [51, 51]], ok×1); c3 top_k (todo, [[22, 27], [52, 52]], ok×1); c4 ngrams (todo, [[30, 32], [53, 53]], ok×1); c5 is_palindrome (todo, [[35, 37], [54, 54]], ok×1)

## 채점 신뢰도 (정답 세트)

기대 구간 안: 8/9 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 4 | 4 | [87.5, 100.0, 70.0, 100.0] |
| vague | 2 | 2 | [12.5, 10.0] |
| wrong | 2 | 2 | [0.0, 0.0] |
| partial | 1 | 0 | [20.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | BST 편향·균형 트리 | good | [70, 100] | 87.5 | met/partial/met/met | - | OK |
| ds_essay.txt | BST 편향·균형 트리 | vague | [0, 50] | 12.5 | partial/missing/missing/missing | - | OK |
| ds_essay.txt | 해시 충돌·체이닝·개방 주소 | wrong | [0, 40] | 0.0 | missing/missing/missing/missing/missing | - | OK |
| prob_calc.md | 주사위 합 7 확률 | good | [70, 100] | 100.0 | met/met/met/met/met | - | OK |
| prob_calc.md | 주사위 합 7 확률 | partial | [30, 80] | 20.0 | partial/partial/missing/missing/missing | 70.0 | **OUT** |
| prob_calc.md | 마스터 정리 | good | [70, 100] | 70.0 | met/met/met/partial/missing | - | OK |
| prob_calc.md | 마스터 정리 | vague | [0, 50] | 10.0 | missing/missing/missing/partial/missing | - | OK |
| db_mixed.txt | WHERE vs HAVING | good | [70, 100] | 100.0 | met/met/met | - | OK |
| db_mixed.txt | WHERE vs HAVING | wrong | [0, 40] | 0.0 | missing/missing/missing | - | OK |
