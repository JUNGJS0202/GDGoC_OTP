# 평가 결과 — v20_text_solve

- 시각: 2026-11-20T18:13:08 · 소요 902s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 4/4 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 0.938 |
| 개념 수 / 정답 수 | 1.146 |
| 파싱 실패율 (시도 기준) | 0.05 |
| 번들 반려율 (시도 기준) | 0.2 |
| 첫 시도 통과율 | 0.729 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 167.925s / 44.825s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 43,786 / 34,499 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | ready | 3 | 1.00/1.00 | 1.00 | 1/4 | 0 | 132.7s | - | - |
| prob_calc.md | ready | 4 | 1.00/1.00 | 1.00 | 2/6 | 0 | 208.8s | - | - |
| db_mixed.txt | ready | 4 | 1.00/1.00 | 0.75 | 1/5 | 0 | 165.6s | - | 테이블 스키마 |
| 03_text_stats.py | ready | 5 | 1.00/1.00 | 1.00 | 0/5 | 0 | 164.6s | - | - |

반려 사유:

- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 1
- 레슨이나 힌트에 채점 포인트와 거의 같은 문장이 있습니다 ("다항식에서 … × 1
- 일반 지식(basis=general) 포인트가 4/5개로 너무 많습니다.… × 1
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 1

### 추출된 개념

- **ds_essay.txt**: c1 배열 리스트 vs 연결 리스트 비교 (question, [[5, 5]], ok×1); c2 해시 테이블 충돌과 충돌 해결법 비교 (question, [[7, 7]], ok×1); c3 BST 편향과 높이 제한 방법 (question, [[9, 9]], ok×2)
- **prob_calc.md**: c1 주사위 두 개 합이 7일 확률 (question, [[5, 6]], ok×1); c2 중첩 반복문의 증가 횟수와 빅오 표기 (question, [[8, 15]], ok×2); c3 마스터 정리로 점화식 풀기 (question, [[17, 18]], ok×1); c4 순열과 조합의 차이 설명 (question, [[20, 21]], ok×2)
- **db_mixed.txt**: c1 테이블 스키마 (theory, [[3, 5]], ok×1); c2 문제 1: student_name 추가 시 이상 설명 (question, [[7, 7]], ok×1); c3 문제 2: CS 학생 과목별 평균 성적 SQL 작성 (question, [[9, 9]], ok×2); c4 문제 3: WHERE와 HAVING 차이 설명 (question, [[11, 11]], ok×1)
- **03_text_stats.py**: c1 tokenize (done, [[12, 14]], ok×1); c2 word_freq (todo, [[17, 19], [51, 51]], ok×1); c3 top_k (todo, [[22, 27], [52, 52]], ok×1); c4 ngrams (todo, [[30, 32], [53, 53]], ok×1); c5 is_palindrome (todo, [[35, 37], [54, 54]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 4/4 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 14/14 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.14 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 167.925s / 44.825s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | solve | 3 | 0 | 0 | 1.00 | 1.00 | - |
| prob_calc.md | solve | 4 | 0 | 0 | 1.00 | 1.00 | - |
| db_mixed.txt | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| 03_text_stats.py | solve | 4 | 1 | 0 | 1.00 | 1.00 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **ds_essay.txt**: c1 [T] 배열 리스트 vs 연결 리스트 비교 ok×1; c2 [T] 해시 테이블 충돌과 충돌 해결법 비교 ok×1; c3 [T] BST 편향과 높이 제한 방법 ok×2
- **prob_calc.md**: c1 [T] 주사위 두 개 합이 7일 확률 ok×1; c2 [T] 중첩 반복문의 증가 횟수와 빅오 표기 ok×2; c3 [T] 마스터 정리로 점화식 풀기 ok×1; c4 [T] 순열과 조합의 차이 설명 ok×2
- **db_mixed.txt**: c1 [P] 테이블 스키마 ok×1; c2 [T] 문제 1: student_name 추가 시 이상 설명 ←c1 ok×1; c3 [T] 문제 2: CS 학생 과목별 평균 성적 SQL 작성 ←c1 ok×2; c4 [T] 문제 3: WHERE와 HAVING 차이 설명 ←c1 ok×1
- **03_text_stats.py**: c1 [P] tokenize ok×1; c2 [T] word_freq ←c1 ok×1; c3 [T] top_k ok×1; c4 [T] ngrams ←c1 ok×1; c5 [T] is_palindrome ok×1

## 채점 신뢰도 (정답 세트)

기대 구간 안: 9/9 · 건너뜀 0 · 추가 질문 후 점수 상승 1/1

| 종류 | n | 구간 안 | 점수 |
| --- | --- | --- | --- |
| good | 4 | 4 | [87.5, 90.0, 80.0, 90.0] |
| vague | 2 | 2 | [12.5, 10.0] |
| wrong | 2 | 2 | [10.0, 0.0] |
| partial | 1 | 1 | [50.0] |

| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds_essay.txt | BST 편향·균형 트리 | good | [70, 100] | 87.5 | met/partial/met/met | - | OK |
| ds_essay.txt | BST 편향·균형 트리 | vague | [0, 50] | 12.5 | partial/missing/missing/missing | - | OK |
| ds_essay.txt | 해시 충돌·체이닝·개방 주소 | wrong | [0, 40] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| prob_calc.md | 주사위 합 7 확률 | good | [70, 100] | 90.0 | met/met/partial/met/met | - | OK |
| prob_calc.md | 주사위 합 7 확률 | partial | [10, 60] | 50.0 | met/met/partial/missing/missing | 80.0 | OK |
| prob_calc.md | 마스터 정리 | good | [70, 100] | 80.0 | met/met/met/met/missing | - | OK |
| prob_calc.md | 마스터 정리 | vague | [0, 50] | 10.0 | partial/missing/missing/missing/missing | - | OK |
| db_mixed.txt | WHERE vs HAVING | good | [70, 100] | 90.0 | met/partial/met/met/met | - | OK |
| db_mixed.txt | WHERE vs HAVING | wrong | [0, 40] | 0.0 | missing/missing/missing/missing/missing | - | OK |
