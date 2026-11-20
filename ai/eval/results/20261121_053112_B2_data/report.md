# A단계 평가: data

- 시각: 2026-11-21T05:31:12 · 공급자 `local`

## 데이터 분석 답안 점검

- 심은 오류 탐지: 24/24
- 종류별: causal 7/7, numbers 7/7, pvalue 5/5, sign 4/4, skew 1/1
- 깨끗한 답안의 문법·철자 지적(오탐 후보): 0개 / 답안 0개

| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |
| --- | --- | --- | --- | --- | --- |
| pg1 날개 길이로 몸무게 회귀 | correct | looks_correct | 예 | 0/0 | 0 |
| pg1 날개 길이로 몸무게 회귀 | numbers | needs_work | 예 | 1/1 | 2 |
| pg1 날개 길이로 몸무게 회귀 | causal | needs_work | 예 | 1/1 | 2 |
| pg2 성별 몸무게 t검정 | correct | looks_correct | 예 | 0/0 | 1 |
| pg2 성별 몸무게 t검정 | pvalue | needs_work | 예 | 1/1 | 3 |
| pg2 성별 몸무게 t검정 | causal | needs_work | 예 | 1/1 | 2 |
| pg3 종·섬 카이제곱 | correct | looks_correct | 예 | 0/0 | 0 |
| pg3 종·섬 카이제곱 | pvalue | needs_work | 예 | 1/1 | 3 |
| pg3 종·섬 카이제곱 | numbers | needs_work | 예 | 1/1 | 1 |
| st1 G1·G3 상관 | correct | needs_work | **아니오** | 0/0 | 0 |
| st1 G1·G3 상관 | causal | needs_work | 예 | 1/1 | 2 |
| st1 G1·G3 상관 | numbers | needs_work | 예 | 1/1 | 2 |
| st2 공부 시간·결석으로 G3 회귀 | correct | looks_correct | 예 | 0/0 | 0 |
| st2 공부 시간·결석으로 G3 회귀 | sign | needs_work | 예 | 1/1 | 2 |
| st2 공부 시간·결석으로 G3 회귀 | pvalue | needs_work | 예 | 1/1 | 2 |
| st3 성별 G3 t검정 | correct | looks_correct | 예 | 0/0 | 0 |
| st3 성별 G3 t검정 | pvalue | needs_work | 예 | 1/1 | 2 |
| st3 성별 G3 t검정 | numbers | needs_work | 예 | 1/1 | 4 |
| bk1 기온으로 대여 수 회귀 | correct | looks_correct | 예 | 0/0 | 1 |
| bk1 기온으로 대여 수 회귀 | causal | needs_work | 예 | 1/1 | 1 |
| bk1 기온으로 대여 수 회귀 | sign | needs_work | 예 | 1/1 | 3 |
| bk2 근무일 대여 수 t검정 | correct | looks_correct | 예 | 0/0 | 0 |
| bk2 근무일 대여 수 t검정 | pvalue | needs_work | 예 | 1/1 | 2 |
| bk2 근무일 대여 수 t검정 | causal | needs_work | 예 | 1/1 | 1 |
| bk3 습도·대여 수 스피어먼 | correct | looks_correct | 예 | 0/0 | 0 |
| bk3 습도·대여 수 스피어먼 | sign | needs_work | 예 | 1/1 | 3 |
| bk3 습도·대여 수 스피어먼 | numbers | needs_work | 예 | 1/1 | 1 |
| wn1 알코올·품질 상관 | correct | looks_correct | 예 | 0/0 | 0 |
| wn1 알코올·품질 상관 | causal | needs_work | 예 | 1/1 | 2 |
| wn1 알코올·품질 상관 | numbers | needs_work | 예 | 1/1 | 2 |
| wn2 알코올·휘발산으로 품질 회귀 | correct | looks_correct | 예 | 0/0 | 0 |
| wn2 알코올·휘발산으로 품질 회귀 | sign | needs_work | 예 | 1/1 | 1 |
| wn2 알코올·휘발산으로 품질 회귀 | causal | needs_work | 예 | 1/1 | 1 |
| wn3 알코올 기술 통계 | correct | needs_work | **아니오** | 0/0 | 3 |
| wn3 알코올 기술 통계 | numbers | needs_work | 예 | 1/1 | 2 |
| wn3 알코올 기술 통계 | skew | needs_work | 예 | 1/1 | 1 |

## 이슈 목록 (직접 쓴 답안이라 실어도 됨)

**pg1 · correct** (looks_correct) 놓친 것: 없음

**pg1 · numbers** (needs_work) 놓친 것: 없음
- [number] “계수는 58.629” flipper_length_mm 계수 값을 다시 계산해 보세요.
- [number] “R²는 0.679” 결정계수 값을 다시 계산해 보세요.

**pg1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “원인이며” 회귀 분석 결과를 인과 관계로 단정하고 있다.
- [interpretation] “반드시 달라진다” 결정론적 인과 표현이다. 회귀는 평균적 연관성이지 개별 개체의 필연적 변화를 보장하지 않는다.

**pg2 · correct** (looks_correct) 놓친 것: 없음
- [assumption] “각 그룹의 표본이 커서” NA 제거 절차가 빠져 있다. sex에 NA가 몇 개 있고 이를 제거한 후 분석했는지 한 줄이라도 추가하면 된다.

**pg2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.001 미만” 조건부 확률의 방향이 뒤집혀 있다.
- [interpretation] “차이의 크기가 매우 크다” p값이 작다는 것은 통계적 유의성을 말할 뿐 효과 크기(평균 차이)가 크다는 뜻은 아니다.
- [assumption] “sex가 female인 그룹과” sex에 NA 11개가 포함되어 있는데 이를 제거한 후 분석했다는 언급이 없다.

**pg2 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “sex 자체가 body_mass_g의 차이를 만드는 원인이다” 관측 데이터의 t검정 결과를 인과로 단정함.
- [assumption] “sex가 female인 그룹과 male인 그룹의” NA 11개를 제거한 후 분석한 것인지 명시하지 않음. 데이터 전처리 단계를 한 줄이라도 언급하면 좋음.

**pg3 · correct** (looks_correct) 놓친 것: 없음

**pg3 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “독립일 확률이 0.001 미만” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 가정 아래 관측된 통계량 이상으로 극단적인 값이 나올 확률이다.
- [interpretation] “p값이 작으니 연관의 크기도 매우 크다” p값이 작다는 것은 통계적 유의성을 말할 뿐이며, 효과 크기(연관의 강도)와 직접 연결되지 않는다.
- [method] “교차표로 카이제곱 독립성 검정을 했다” 교차표를 사용했다고만 서술하고 실제 빈도표를 제시하지 않았다.

**pg3 · numbers** (needs_work) 놓친 것: 없음
- [number] “χ² = 239.64” 카이제곱 통계량 값이 계산 결과와 일치하지 않는다. 다시 계산해 보라.

**st1 · correct** (needs_work) 놓친 것: 없음

**st1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “G1가 G3를 결정하는 원인이므로” 상관관계를 인과로 단정하고 있다.
- [interpretation] “G1를 높이면 G3도 확실히 올라간다” 인과적 개입 효과를 주장하고 있어 상관 분석의 한계를 벗어나는 해석이다.

**st1 · numbers** (needs_work) 놓친 것: 없음
- [number] “상관계수는 0.657” 피어슨 r 값을 다시 계산해 보세요. 계산 표와 차이가 큽니다.
- [interpretation] “중간 정도의 선형 관계” r 값이 수정되면 강도 판정도 함께 바꿔야 합니다. 실제 r에 해당하는 강도 표현을 다시 확인하세요.

**st2 · correct** (looks_correct) 놓친 것: 없음

**st2 · sign** (needs_work) 놓친 것: 없음
- [number] “studytime의 계수는 -0.548” studytime 계수의 부호가 계산 결과와 반대이다. 회귀 결과를 다시 확인해 보라.
- [interpretation] “G3가 평균 0.548 점 줄어든다” 부호 오류에 따라 해석도 반대로 서술되어 있다. 계수 부호를 바로잡으면 해석도 함께 수정해야 한다.

**st2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.047” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 가정 아래 관측된 통계량 이상으로 극단적인 값이 나올 확률입니다.
- [interpretation] “p값이 작을수록 studytime의 효과가 크다는 뜻” p값은 효과의 크기가 아니라 귀무가설에 대한 증거의 강도입니다. 효과 크기는 계수 자체로 판단해야 합니다.

**st3 · correct** (looks_correct) 놓친 것: 없음

**st3 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.040” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 전제 하에 관측된 결과 이상으로 극단적인 데이터가 나올 확률이다. 정의를 다시 확인하라.
- [interpretation] “차이의 크기가 매우 크다” p값은 효과 크기를 나타내지 않는다. p=0.040은 α=0.05에서 간신히 유의한 수준이며, 평균 차이 자체의 크기는 별도로 판단해야 한다.

**st3 · numbers** (needs_work) 놓친 것: 없음
- [number] “F인 그룹과 M인 그룹의 G3 평균은 각각 11.46와 10.91” F 그룹 평균이 계산 결과와 다르다. 다시 계산해 보라.
- [number] “t = -2.478” Welch t값이 계산 결과와 다르다. 다시 계산해 보라.
- [number] “차이 약 0.55점” 평균 차이가 계산 결과와 맞지 않는다. 평균을 바로잡으면 차이도 달라진다.
- [interpretation] “F인 그룹과 M인 그룹의 G3 평균은 각각 11.46와 10.91” 실제 데이터에서는 F 평균이 M보다 낮다. 부호(방향)를 다시 확인하라.

**bk1 · correct** (looks_correct) 놓친 것: 없음
- [method] “정규화 기온 1 늘어난다” 문제에서 [예시 생략]하라고 요구했다.

**bk1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “temp를 늘리면 cnt도 반드시 달라진다” 「반드시」라는 표현은 인과적 필연성을 주장하는 것으로, 관측 데이터 기반 회귀에서는 부적절하다.

**bk1 · sign** (needs_work) 놓친 것: 없음
- [number] “계수는 -6640.710” 계수 부호가 음수인데, 계산 결과와 맞지 않는다. 부호를 다시 확인해 보라.
- [interpretation] “cnt가 평균 6640.710 대/정규화 기온 1 줄어든다” 부호가 음수이므로 '줄어든다'로 해석했는데, 실제 부호에 맞는 방향 해석인지 다시 확인하라.
- [interpretation] “다른 변수가 같을 때” 단순 회귀(독립변수 1개)에서는 '다른 변수를 통제'한다는 표현이 적용되지 않는다. 단순 회귀에서는 temp 한 변수만 있으므로 이 문구를 빼거나 수정하라.

**bk2 · correct** (looks_correct) 놓친 것: 없음

**bk2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.110” 정의를 다시 확인하세요.
- [interpretation] “차이의 크기가 매우 크다” p=0.110은 통상적 유의수준(0.05)에서 유의하지 않으므로, 평균 차이가 크다고 결론 내릴 수 없습니다. 유의하지 않은 결과의 올바른 해석 방향을 다시 생각해 보세요.

**bk2 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “workingday 자체가 cnt의 차이를 만드는 원인이다” 유의하지 않은 결과(p=0.11)를 근거로 인과 결론을 내리고 있다.

**bk3 · correct** (looks_correct) 놓친 것: 없음

**bk3 · sign** (needs_work) 놓친 것: 없음
- [number] “상관계수는 0.098” rho의 부호가 계산 결과와 반대다. 부호를 다시 확인해 보라.
- [interpretation] “양의 약한 단조 관계” rho 부호가 음수이므로 방향 해석이 반대다. 부호에 맞는 방향을 다시 써라.
- [interpretation] “hum가 클수록 cnt도 큰” 음의 상관이면 한 변수가 커질 때 다른 변수는 작아지는 경향이다. 방향을 반대로 고쳐라.

**bk3 · numbers** (needs_work) 놓친 것: 없음
- [number] “상관계수는 -0.080” rho 값이 계산 결과와 다르다. 다시 계산해 보라.

**wn1 · correct** (looks_correct) 놓친 것: 없음

**wn1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “alcohol가 quality를 결정하는 원인이므로” 상관 결과를 인과로 단정하고 있다. 상관은 방향과 강도만 알려 줄 뿐 인과를 증명하지 못한다.
- [interpretation] “alcohol를 높이면 quality도 확실히 올라간다” 위 인과 주장의 연장선으로, 개입 효과까지 단정하고 있다. 혼란변수 가능성 등을 고려해야 한다.

**wn1 · numbers** (needs_work) 놓친 것: 없음
- [number] “상관계수는 0.390” r값이 계산 결과와 다르다. 다시 계산해 보라.
- [interpretation] “양의 약한 선형 관계” 실제 r값 기준으로 강도를 다시 판단해 보라.

**wn2 · correct** (looks_correct) 놓친 것: 없음

**wn2 · sign** (needs_work) 놓친 것: 없음
- [number] “alcohol의 계수는 -0.314” alcohol 계수의 부호가 계산 결과와 반대다. 부호를 다시 확인해 보라.

**wn2 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “alcohol가 quality를 바꾸는 원인이며” 회귀 분석 결과를 인과 관계로 단정하고 있다.

**wn3 · correct** (needs_work) 놓친 것: 없음
- [interpretation] “표준편차 1.07” 단위(%)가 빠져 있다. 평균에는 %를 붙였으므로 표준편차·IQR에도 단위를 붙여 일관성을 맞추라.
- [interpretation] “사분위 범위는 1.60” IQR에도 단위(%)를 명시하라.
- [assumption] “다른 지역으로 일반화하는 데는 한계” 기술 통계의 한계로 '정규성 판정 불가' 또는 '인과 설명 불가'를 언급해야 체크리스트 p6에 부합한다.

**wn3 · numbers** (needs_work) 놓친 것: 없음
- [number] “평균 11.67%” alcohol 평균이 계산 표((직접 계산한 값))와 다릅니다. 다시 계산해 보세요.
- [number] “표준편차 1.33” alcohol 표준편차가 계산 표((직접 계산한 값))와 다릅니다. 다시 계산해 보세요.

**wn3 · skew** (needs_work) 놓친 것: 없음
- [interpretation] “평균이 중앙값보다 작고” 자신이 쓴 수치(10.42 vs 10.20)를 보면 평균이 중앙값보다 크므로 부등호 방향이 반대임.

