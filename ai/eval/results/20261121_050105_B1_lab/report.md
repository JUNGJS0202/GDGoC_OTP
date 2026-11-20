# A단계 평가: lab

- 시각: 2026-11-21T05:01:05 · 공급자 `local`

## 번들 생성

- 통과 3/4 · 평균 시도 1.50 · 첫 시도 통과 3
- 반려 사유 (시도 전체): 기타 3

| 문제 | 결과 | 시도 | 반려 사유 |
| --- | --- | --- | --- |
| pendulum | 통과 | 1 | - |
| ohm | 통과 | 1 | - |
| freefall | 통과 | 1 | - |
| titration | **실패** | 3 | 레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 (0.1000*25.00/V_NaOH_mL 평균 ≈ 0.1). 값과 결론은; 레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 (0.1000*25.00/V_NaOH_mL 평균 ≈ 0.1). 값과 결론은; 레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 (0.1000*25.00/V_NaOH_mL 평균 ≈ 0.1). 값과 결론은 |

## 실험 보고서 초안 점검

- 심은 오류 탐지: 6/6
- 종류별: missing_section 1/1, no_compare 1/1, sigfig 1/1, vague_error 2/2, wrong_value 1/1
- 깨끗한 답안의 문법·철자 지적(오탐 후보): 0개 / 답안 0개

| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |
| --- | --- | --- | --- | --- | --- |
| pendulum 단진자의 주기로 중력 가속도 구하기 | good | needs_work | **아니오** | 0/0 | 0 |
| pendulum 단진자의 주기로 중력 가속도 구하기 | vague_error | needs_work | **아니오** | 1/1 | 1 |
| pendulum 단진자의 주기로 중력 가속도 구하기 | wrong_value | needs_work | **아니오** | 1/1 | 2 |
| ohm 옴의 법칙으로 저항 값 구하기 | good | needs_work | **아니오** | 0/0 | 2 |
| ohm 옴의 법칙으로 저항 값 구하기 | missing_section | needs_work | **아니오** | 1/1 | 1 |
| ohm 옴의 법칙으로 저항 값 구하기 | sigfig | needs_work | **아니오** | 1/1 | 3 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | good | looks_correct | 예 | 0/0 | 0 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | no_compare | looks_correct | **아니오** | 1/1 | 1 |
| freefall 자유 낙하 시간으로 중력 가속도 구하기 | vague_error | needs_work | **아니오** | 1/1 | 1 |

## 이슈 목록 (직접 쓴 답안이라 실어도 됨)

**pendulum · good** (needs_work) 놓친 것: 없음

**pendulum · vague_error** (needs_work) 놓친 것: 없음
- [conclusion] “실험을 더 정확히 하면 좋겠다” 구체적인 개선 방안이 아니라 막연한 바람만 적혀 있다. 어떤 측정 조건을 어떻게 바꾸면 되는지 써야 한다.

**pendulum · wrong_value** (needs_work) 놓친 것: 없음
- [number] “상대 오차는 2.14%로” 계산 표의 상대 오차와 일치하지 않는다. 평균 g와 이론값을 다시 확인해 계산해 보라.
- [conclusion] “장치를 개선하겠다” 구체적인 개선 방안(예: 어떤 측정 도구나 절차를 바꿀지)이 없다.

**ohm · good** (needs_work) 놓친 것: 없음
- [conclusion] “장치를 개선하겠다” 구체적인 개선 방법(예: 4선식 측정, 전류계 사양 변경 등)이 없어 막연하다.
- [structure] “평균은 101.68 Ω” 데이터 표 없이 본문에만 수치를 서술하고 있어 단위가 표에 명시된 것이 아니다.

**ohm · missing_section** (needs_work) 놓친 것: 없음
- [structure] “평균은 101.68 Ω” V–I 그래프의 기울기(OLS)로 구한 R 값이 결과에 포함되어야 하나 빠져 있다.

**ohm · sigfig** (needs_work) 놓친 것: 없음
- [number] “101.6783627 Ω” 유효 숫자가 측정 정밀도보다 과도하다. 표준오차 자릿수에 맞춰 반올림하라.
- [number] “0.1738265 Ω” 표준오차도 유효 숫자를 1~2자리로 줄여야 한다.
- [conclusion] “장치를 개선하겠다” 어떤 장치를 어떤 방식으로 개선할지 구체적으로 써야 한다.

**freefall · good** (looks_correct) 놓친 것: 없음

**freefall · no_compare** (looks_correct) 놓친 것: 없음
- [error] “측정값이 대체로 일정하게” 결과 절에서 '실험이 잘 되었다'는 평가는 고찰의 오차 분석(계통 오차 존재)과 모순될 수 있다. 결과 절에는 수치 나열에 집중하고 평가는 고찰로 넘기는 것이 낫다.

**freefall · vague_error** (needs_work) 놓친 것: 없음
- [error] “오차는 실험 오차 때문이다.” 오차 원인이 막연하다.


## 추출 (genre·ops)

- 문항 찾음 4/4, genre=data 0/4, 연산 종류 맞음 2/4, 연산·열까지 맞음 0/4

- pendulum: genre=lab ops=['error(col=4*pi^2*L_m/T_s^2, true=9.8)']
- ohm: genre=lab ops=['describe(col=V_V/I_A)', 'error(col=V_V/I_A, true=100)']
- freefall: genre=lab ops=['error(col=2*1.200/t_s^2, true=9.8)']
- titration: genre=lab ops=['describe(col=V_NaOH_mL)', 'error(col=0.1000*25.00/V_NaOH_mL, true=0.1)']
