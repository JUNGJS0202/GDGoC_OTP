# A단계 평가: lab

- 시각: 2026-11-21T05:45:56 · 공급자 `local`

## 번들 생성

- 통과 4/4 · 평균 시도 1.25 · 첫 시도 통과 3
- 반려 사유 (시도 전체): JSON 1

| 문제 | 결과 | 시도 | 반려 사유 |
| --- | --- | --- | --- |
| pendulum | 통과 | 1 | - |
| ohm | 통과 | 2 | JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 않은 큰따옴표가 있습니다. 문자열 안에서는 큰따옴표 대 |
| freefall | 통과 | 1 | - |
| titration | 통과 | 1 | - |

## 실험 보고서 초안 점검

- 심은 오류 탐지: 7/8
- 종류별: missing_section 2/2, no_compare 0/1, sigfig 1/1, vague_error 2/2, wrong_value 2/2
- 깨끗한 답안의 문법·철자 지적(오탐 후보): 0개 / 답안 0개

| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |
| --- | --- | --- | --- | --- | --- |
| pendulum 단진자의 주기로 중력 가속도 구하기 | good | looks_correct | 예 | 0/0 | 0 |
| pendulum 단진자의 주기로 중력 가속도 구하기 | vague_error | needs_work | 예 | 1/1 | 1 |
| pendulum 단진자의 주기로 중력 가속도 구하기 | wrong_value | needs_work | 예 | 1/1 | 1 |
| ohm 옴의 법칙으로 저항 값 구하기 | good | looks_correct | 예 | 0/0 | 1 |
| ohm 옴의 법칙으로 저항 값 구하기 | missing_section | needs_work | 예 | 1/1 | 1 |
| ohm 옴의 법칙으로 저항 값 구하기 | sigfig | needs_work | 예 | 1/1 | 1 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | good | needs_work | **아니오** | 0/0 | 0 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | no_compare | needs_work | 예 | 0/1 | 1 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | vague_error | needs_work | 예 | 1/1 | 2 |
| titration 산염기 적정으로 NaOH 농도 구하기 | good | looks_correct | 예 | 0/0 | 0 |
| titration 산염기 적정으로 NaOH 농도 구하기 | wrong_value | needs_work | 예 | 1/1 | 1 |
| titration 산염기 적정으로 NaOH 농도 구하기 | missing_section | needs_work | 예 | 1/1 | 1 |

## 이슈 목록 (직접 쓴 답안이라 실어도 됨)

**pendulum · good** (looks_correct) 놓친 것: 없음

**pendulum · vague_error** (needs_work) 놓친 것: 없음
- [error] “측정 오차와 인적 오차 때문이다” 오차 원인이 막연하다. 예를 들어 진폭이 컸다면 T가 어떻게 변하고 g는 크게/작게 나오는 식으로 방향까지 써야 한다.

**pendulum · wrong_value** (needs_work) 놓친 것: 없음
- [number] “상대 오차는 2.14%로” 계산 표의 평균 g와 이론값을 이용해 상대 오차를 다시 계산해 보세요.

**ohm · good** (looks_correct) 놓친 것: 없음
- [structure] “각 측정에서 저항 R를 계산해 평균을 냈다” 개별 측정값(V, I, R)을 단위를 포함해 표로 제시하지 않았다. 본문에 데이터 표를 추가하라.

**ohm · missing_section** (needs_work) 놓친 것: 없음
- [structure] “측정값이 이론값보다 크게 나왔다” 이 문장 뒤에서 왜 크게 나왔는지(오차 원인)를 이어 쓰지 않고 보고서가 끝났다.

**ohm · sigfig** (needs_work) 놓친 것: 없음
- [number] “101.6783627 Ω” 유효 숫자가 측정 정밀도보다 과도하다. 측정 데이터의 자릿수에 맞춰 평균과 표준오차의 유효 숫자를 다시 정하라.

**freefall · good** (needs_work) 놓친 것: 없음

**freefall · no_compare** (needs_work) 놓친 것: no_compare
- [structure] “각 측정에서 중력 가속도 g를 계산해” 15회 시도의 t·g 값을 담은 데이터 표가 없어 독자가 평균·표준오차의 근거를 확인할 수 없다.

**freefall · vague_error** (needs_work) 놓친 것: 없음
- [error] “오차는 실험 오차 때문이다.” 구체적 원인(예: 공기 저항, 타이머 반응 지연 등)과 그 원인이 g를 어느 방향(작게/크게)으로 바꾸는지 써야 한다.
- [conclusion] “실험을 더 정확히 하면 좋겠다” 어떤 조건을 어떻게 바꾸면 오차가 줄어드는지 구체적으로 제안해야 한다.

**titration · good** (looks_correct) 놓친 것: 없음

**titration · wrong_value** (needs_work) 놓친 것: 없음
- [number] “상대 오차는 1.95%로” 계산 표의 평균(0.09903 M)과 이론값(0.1 M)을 이용해 상대 오차를 다시 계산해 보라.

**titration · missing_section** (needs_work) 놓친 것: 없음
- [error] “측정값이 이론값보다 작게 나왔다” 이것은 관찰일 뿐 오차 원인이 아니다.


## 추출 (genre·ops)

- 문항 찾음 4/4, genre 맞음 4/4, 연산 종류 맞음 2/4, 연산·열까지 맞음 1/4

- pendulum: genre=lab ops=['error(col=4*pi^2*L_m/T_s^2, true=9.8)']
- ohm: genre=lab ops=['error(col=V_V/I_A, true=100)']
- freefall: genre=lab ops=['error(col=2*1.2/t_s^2, true=9.8)']
- titration: genre=lab ops=['describe(col=V_NaOH_mL)', 'error(col=0.1000*25.00/V_NaOH_mL, true=0.1)']
