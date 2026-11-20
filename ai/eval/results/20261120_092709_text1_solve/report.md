# 평가 결과 — text1_solve

- 시각: 2026-11-20T09:27:09 · 소요 891s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 4/4 |
| 개념 재현율 (겹침 / 1:1) | 0.875 / 0.875 |
| 개념 정밀도 | 0.896 |
| 개념 수 / 정답 수 | 1.208 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.19 |
| 첫 시도 통과율 | 0.771 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 174.975s / 41.525s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 44,442 / 37,064 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 108.4s | - | - |
| prob_calc.md | ready | 4 | 0.50/0.50 | 1.00 | 2/6 | 0 | 218.8s | 마스터 정리, 순열 vs 조합 | - |
| db_mixed.txt | ready | 4 | 1.00/1.00 | 0.75 | 1/5 | 0 | 159.8s | - | 테이블 스키마 |
| 03_text_stats.py | ready | 6 | 1.00/1.00 | 0.83 | 1/7 | 0 | 212.9s | - | heapq 부분 정렬 |

반려 사유:

- 일반 지식(basis=general) 포인트가 4/5개로 너무 많습니다.… × 2
- 레슨이나 힌트에 채점 포인트와 거의 같은 문장이 있습니다 ("선택한 ca… × 1
- 한국어 문장에 중국어 한자가 섞여 있습니다(作工量). 한국어로만 쓰세요.… × 1
- 일반 지식(basis=general) 포인트가 3/4개로 너무 많습니다.… × 1
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 1

### 추출된 개념

- **ds_essay.txt**: c1 배열 리스트 vs 연결 리스트 비교 (question, [[5, 5]], ok×1); c2 해시 테이블 충돌과 해결법 비교 (question, [[7, 7]], ok×1); c3 BST 순차 삽입과 높이 제한 (question, [[9, 9]], ok×1)
- **prob_calc.md**: c1 문제 1: 주사위 합 7의 확률 (question, [[3, 6]], ok×1); c2 문제 2: 중첩 반복문의 증가 횟수와 빅오 (question, [[3, 8]], ok×1); c3 문제 3: 마스터 정리로 점화식 풀기 (question, [[3, 17]], ok×2); c4 문제 4: 순열과 조합의 차이 (question, [[3, 20]], ok×2)
- **db_mixed.txt**: c1 테이블 스키마 (theory, [[3, 5]], ok×1); c2 문제 1: 정규화 이상 설명 (question, [[7, 7]], ok×1); c3 문제 2: SQL 질의 작성 (question, [[9, 9]], ok×1); c4 문제 3: WHERE와 HAVING 차이 설명 (question, [[11, 11]], ok×2)
- **03_text_stats.py**: c1 tokenize 함수 (done, [[12, 14]], ok×1); c2 word_freq 구현 (todo, [[17, 19], [51, 51]], ok×1); c3 heapq 부분 정렬 (theory, [[7, 7], [25, 25]], ok×1); c4 top_k 구현 (todo, [[22, 27], [52, 52]], ok×1); c5 ngrams 구현 (todo, [[30, 32], [53, 53]], ok×2); c6 is_palindrome 구현 (todo, [[35, 37], [54, 54]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 4/4 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 0.875 / 0.875 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 14/14 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.21 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 174.975s / 41.525s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | solve | 3 | 0 | 0 | 1.00 | 1.00 | - |
| prob_calc.md | solve | 4 | 0 | 0 | 0.50 | 1.00 | 마스터 정리, 순열 vs 조합 |
| db_mixed.txt | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| 03_text_stats.py | solve | 4 | 2 | 0 | 1.00 | 1.00 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **ds_essay.txt**: c1 [T] 배열 리스트 vs 연결 리스트 비교 ok×1; c2 [T] 해시 테이블 충돌과 해결법 비교 ok×1; c3 [T] BST 순차 삽입과 높이 제한 ok×1
- **prob_calc.md**: c1 [T] 문제 1: 주사위 합 7의 확률 ok×1; c2 [T] 문제 2: 중첩 반복문의 증가 횟수와 빅오 ok×1; c3 [T] 문제 3: 마스터 정리로 점화식 풀기 ok×2; c4 [T] 문제 4: 순열과 조합의 차이 ok×2
- **db_mixed.txt**: c1 [P] 테이블 스키마 ok×1; c2 [T] 문제 1: 정규화 이상 설명 ←c1 ok×1; c3 [T] 문제 2: SQL 질의 작성 ←c1 ok×1; c4 [T] 문제 3: WHERE와 HAVING 차이 설명 ←c1 ok×2
- **03_text_stats.py**: c1 [P] tokenize 함수 ok×1; c2 [T] word_freq 구현 ←c1 ok×1; c3 [P] heapq 부분 정렬 ok×1; c4 [T] top_k 구현 ←c3 ok×1; c5 [T] ngrams 구현 ok×2; c6 [T] is_palindrome 구현 ok×1

## 채점 신뢰도 (정답 세트)

기대 구간 안: 7/7 · 건너뜀 2 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 3 | 3 | [80.0, 100.0, 90.0] |
| vague | 1 | 1 | [20.0] |
| wrong | 2 | 2 | [10.0, 0.0] |
| partial | 1 | 1 | [40.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | BST 편향·균형 트리 | good | [70, 100] | 80.0 | met/partial/met/met/partial | - | OK |
| ds_essay.txt | BST 편향·균형 트리 | vague | [0, 50] | 20.0 | missing/partial/missing/missing/partial | - | OK |
| ds_essay.txt | 해시 충돌·체이닝·개방 주소 | wrong | [0, 40] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| prob_calc.md | 주사위 합 7 확률 | good | [70, 100] | 100.0 | met/met/met/met/met | - | OK |
| prob_calc.md | 주사위 합 7 확률 | partial | [30, 80] | 40.0 | partial/partial/partial/missing/partial | 90.0 | OK |
| prob_calc.md | 마스터 정리 | good | [70, 100] | - | label not matched to a concept | - | SKIP |
| prob_calc.md | 마스터 정리 | vague | [0, 50] | - | label not matched to a concept | - | SKIP |
| db_mixed.txt | WHERE vs HAVING | good | [70, 100] | 90.0 | met/met/met/partial/met | - | OK |
| db_mixed.txt | WHERE vs HAVING | wrong | [0, 40] | 0.0 | missing/missing/missing/missing/missing | - | OK |
