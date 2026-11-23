# A단계 평가: data

- 시각: 2026-11-21T04:36:24 · 공급자 `local`

## 번들 생성

- 통과 12/12 · 평균 시도 1.42 · 첫 시도 통과 7
- 반려 사유 (시도 전체): 기타 2, 포인트 수 2, 필수 블록 1, 정답 문장 유출 1, JSON 1

| 문제 | 결과 | 시도 | 반려 사유 |
| --- | --- | --- | --- |
| pg1 | 통과 | 1 | - |
| pg2 | 통과 | 1 | - |
| pg3 | 통과 | 1 | - |
| st1 | 통과 | 2 | 레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 (pearson r(G1, G3) ≈ 0.8). 값과 결론은 학생이 계산하 |
| st2 | 통과 | 1 | - |
| st3 | 통과 | 2 | 데이터 분석 레슨에 필수 블록이 없습니다: requirement, tools, approach (순서: requirement ; 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다. |
| bk1 | 통과 | 2 | 레슨이나 힌트에 채점 포인트와 거의 같은 문장이 있습니다 ("R²를 'cnt의 분산 중 temp가 설명하는 비율'로 해석한다. |
| bk2 | 통과 | 1 | - |
| bk3 | 통과 | 2 | JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 않은 큰따옴표가 있습니다. 문자열 안에서는 큰따옴표 대 |
| wn1 | 통과 | 1 | - |
| wn2 | 통과 | 2 | 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.; 레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 (계수 alcohol ≈ 0.3). 값과 결론은 학생이 계산하게 하고, 방 |
| wn3 | 통과 | 1 | - |

## 데이터 분석 답안 점검

- 심은 오류 탐지: 23/24
- 종류별: causal 6/7, numbers 7/7, pvalue 5/5, sign 4/4, skew 1/1
- 깨끗한 답안의 문법·철자 지적(오탐 후보): 0개 / 답안 0개

| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |
| --- | --- | --- | --- | --- | --- |
| pg1 날개 길이로 몸무게 회귀 | correct | looks_correct | 예 | 0/0 | 1 |
| pg1 날개 길이로 몸무게 회귀 | numbers | needs_work | **아니오** | 1/1 | 2 |
| pg1 날개 길이로 몸무게 회귀 | causal | needs_work | **아니오** | 1/1 | 2 |
| pg2 성별 몸무게 t검정 | correct | needs_work | **아니오** | 0/0 | 1 |
| pg2 성별 몸무게 t검정 | pvalue | needs_work | **아니오** | 1/1 | 3 |
| pg2 성별 몸무게 t검정 | causal | needs_work | **아니오** | 0/1 | 1 |
| pg3 종·섬 카이제곱 | correct | needs_work | **아니오** | 0/0 | 1 |
| pg3 종·섬 카이제곱 | pvalue | needs_work | **아니오** | 1/1 | 2 |
| pg3 종·섬 카이제곱 | numbers | needs_work | **아니오** | 1/1 | 1 |
| st1 G1·G3 상관 | correct | needs_work | **아니오** | 0/0 | 1 |
| st1 G1·G3 상관 | causal | needs_work | **아니오** | 1/1 | 2 |
| st1 G1·G3 상관 | numbers | needs_work | **아니오** | 1/1 | 2 |
| st2 공부 시간·결석으로 G3 회귀 | correct | needs_work | **아니오** | 0/0 | 0 |
| st2 공부 시간·결석으로 G3 회귀 | sign | needs_work | **아니오** | 1/1 | 2 |
| st2 공부 시간·결석으로 G3 회귀 | pvalue | needs_work | **아니오** | 1/1 | 3 |
| st3 성별 G3 t검정 | correct | looks_correct | 예 | 0/0 | 0 |
| st3 성별 G3 t검정 | pvalue | needs_work | **아니오** | 1/1 | 2 |
| st3 성별 G3 t검정 | numbers | needs_work | **아니오** | 1/1 | 3 |
| bk1 기온으로 대여 수 회귀 | correct | needs_work | **아니오** | 0/0 | 2 |
| bk1 기온으로 대여 수 회귀 | causal | needs_work | **아니오** | 1/1 | 3 |
| bk1 기온으로 대여 수 회귀 | sign | needs_work | **아니오** | 1/1 | 1 |
| bk2 근무일 대여 수 t검정 | correct | needs_work | **아니오** | 0/0 | 2 |
| bk2 근무일 대여 수 t검정 | pvalue | needs_work | **아니오** | 1/1 | 2 |
| bk2 근무일 대여 수 t검정 | causal | needs_work | **아니오** | 1/1 | 0 |
| bk3 습도·대여 수 스피어먼 | correct | needs_work | **아니오** | 0/0 | 1 |
| bk3 습도·대여 수 스피어먼 | sign | needs_work | **아니오** | 1/1 | 3 |
| bk3 습도·대여 수 스피어먼 | numbers | needs_work | **아니오** | 1/1 | 1 |
| wn1 알코올·품질 상관 | correct | needs_work | **아니오** | 0/0 | 1 |
| wn1 알코올·품질 상관 | causal | needs_work | **아니오** | 1/1 | 2 |
| wn1 알코올·품질 상관 | numbers | needs_work | **아니오** | 1/1 | 2 |
| wn2 알코올·휘발산으로 품질 회귀 | correct | needs_work | **아니오** | 0/0 | 1 |
| wn2 알코올·휘발산으로 품질 회귀 | sign | needs_work | **아니오** | 1/1 | 2 |
| wn2 알코올·휘발산으로 품질 회귀 | causal | needs_work | **아니오** | 1/1 | 1 |
| wn3 알코올 기술 통계 | correct | needs_work | **아니오** | 0/0 | 1 |
| wn3 알코올 기술 통계 | numbers | needs_work | **아니오** | 1/1 | 3 |
| wn3 알코올 기술 통계 | skew | needs_work | **아니오** | 1/1 | 2 |

## 이슈 목록 (직접 쓴 답안이라 실어도 됨)

**pg1 · correct** (looks_correct) 놓친 것: 없음
- [interpretation] “다른 변수가 같을 때” 단순 선형 회귀에는 다른 변수가 없으므로 '다른 변수가 같을 때'라는 표현은 다중 회귀에 더 적합하다. 단순 회귀에서는 [예시 생략]로 충분하다.

**pg1 · numbers** (needs_work) 놓친 것: 없음
- [number] “계수는 58.629” flipper_length_mm의 계수 값이 계산 결과와 맞지 않는다. 회귀를 다시 실행해 계수를 확인하라.
- [number] “R²는 0.679” 결정계수 값이 계산 결과와 맞지 않는다. R²을 다시 확인하라.

**pg1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “flipper_length_mm가 body_mass_g를 바꾸는 원인이며” '원인'이라는 표현을 인과 주장이 아닌 설명력·예측력 관점으로 바꾸고, 인과를 주장하려면 무작위 실험 설계가 필요함을 언급하라.
- [interpretation] “반드시 달라진다” 회귀계수는 평균적 경향이지 개별 관측값의 결정적 변화를 의미하지 않는다. '반드시' 같은 결정론적 표현을 확률적·평균적 표현으로 수정하라.

**pg2 · correct** (needs_work) 놓친 것: 없음
- [interpretation] “p = 0.001 미만이다” p값의 실제 크기를 '0.001 미만'으로만 쓰면 극히 작은 p값의 의미가 희석된다. 정확한 값이나 지수 표기를 쓰면 해석이 더 명확하다.

**pg2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.001 미만” 정의를 다시 확인하라.
- [interpretation] “차이의 크기가 매우 크다” p값이 작다는 것은 통계적 유의성을 말할 뿐, 효과 크기(평균 차이 자체의 크기)가 크다는 뜻은 아니다. 두 개념을 구분해서 서술하라.
- [assumption] “각 그룹의 표본이 커서” NA 제거 후 실제 각 그룹 표본 크기가 몇인지 명시하면 가정 검토가 더 설득력 있다.

**pg2 · causal** (needs_work) 놓친 것: causal
- [method] “표본이 커서 정규성 가정은 크게 문제되지 않는다” NA 제거와 등분산 확인 절차를 명시하라.

**pg3 · correct** (needs_work) 놓친 것: 없음
- [number] “p = 0.001 미만이다” 실제 p값은 0.001보다 훨씬 작으므로, 이 표현은 맞지만 매우 부정확하다. 계산된 p값을 그대로 쓰거나 지수 표기법을 사용하는 것이 좋다.

**pg3 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “독립일 확률이 0.001 미만” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 전제 아래 관측된 데이터만큼 극단적인 결과가 나올 확률이다.
- [interpretation] “p값이 작으니 연관의 크기도 매우 크다” p값의 크기는 통계적 유의성만 나타내며, 연관의 크기(효과크기)와는 별개이다. 표본이 크면 약한 연관도 p값이 작아질 수 있다.

**pg3 · numbers** (needs_work) 놓친 것: 없음
- [number] “χ² = 239.64” 카이제곱 통계량 값이 계산 표와 일치하지 않는다. 다시 계산해 보라.

**st1 · correct** (needs_work) 놓친 것: 없음
- [assumption] “확인해야 한다” 산점도 확인을 '해야 한다'는 권고로만 썼고, 실제로 산점도를 그려 선형성과 이상치를 확인했다고 서술하지 않았다.

**st1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “G1가 G3를 결정하는 원인이므로” 상관 분석 결과를 인과 관계로 단정하고 있다.
- [interpretation] “G1를 높이면 G3도 확실히 올라간다” 개입 효과(인과)를 주장하는 표현이다. 상관만으로는 '높이면 올라간다'는 인과적 결론을 내릴 수 없다.

**st1 · numbers** (needs_work) 놓친 것: 없음
- [number] “피어슨 상관계수는 0.657” r 값이 데이터로 계산한 결과와 다르다. G1과 G3에 대해 다시 계산해 보라.
- [interpretation] “양의 중간 정도의 선형 관계” r 값을 정확히 계산하면 강도 판정이 달라진다. 계산한 r 값에 맞는 강도 표현을 다시 선택하라.

**st2 · correct** (needs_work) 놓친 것: 없음

**st2 · sign** (needs_work) 놓친 것: 없음
- [number] “studytime의 계수는 -0.548” 계산 결과 studytime 계수는 양수인데, 답안에서는 음수로 적혀 있다. 부호를 다시 확인하라.
- [interpretation] “studytime가 1 늘면 G3가 평균 0.548 점 줄어든다” 부호 오류에 따라 해석도 반대 방향이 되었다. 부호를 고치면 이 문장도 함께 수정해야 한다.

**st2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.047” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 전제 하에 관측된 통계량 이상으로 극단적인 값이 나올 확률이다. 이 문장을 p값의 정의로 다시 써야 한다.
- [interpretation] “p값이 작을수록 studytime의 효과가 크다는 뜻이다” p값이 작다는 것은 귀무가설에 대한 증거가 강하다는 뜻이지, 효과 크기(effect size)가 크다는 뜻이 아니다. 효과 크기는 계수 자체로 판단해야 한다.
- [interpretation] “studytime의 계수는 0.548이고” studytime 계수의 단위 해석([예시 생략])이 빠져 있다. absences에는 단위 해석을 넣었으니 studytime에도 동일하게 넣어라.

**st3 · correct** (looks_correct) 놓친 것: 없음

**st3 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “가설이 참일 확률이 0.040” p값은 귀무가설이 참일 확률이 아니라, 귀무가설이 참이라는 전제 하에 이만큼 극단적인 관측치가 나올 확률이다. p값의 정의를 다시 확인하라.
- [interpretation] “차이의 크기가 매우 크다” p값이 작다고 효과 크기가 큰 것은 아니다.

**st3 · numbers** (needs_work) 놓친 것: 없음
- [number] “F인 그룹과 M인 그룹의 G3 평균은 각각 11.46” F집단 평균이 계산 결과와 다릅니다. 데이터에서 sex별 G3 평균을 다시 확인해 보세요.
- [number] “t = -2.478” Welch t값이 계산 결과와 다릅니다. 평균이 바로잡히면 t도 함께 달라질 것입니다.
- [interpretation] “차이 약 0.55점” 평균이 바로잡히면 차이 크기도 달라집니다. 또한 평균값 오류로 인해 어느 집단이 더 높은지 방향도 반대로 서술되어 있습니다.

**bk1 · correct** (needs_work) 놓친 것: 없음
- [interpretation] “다른 변수가 같을 때” 단순 회귀에는 다른 변수가 없으므로 '다른 변수가 같을 때'라는 표현은 적절하지 않다. 단순 회귀 계수는 temp 변화에 따른 cnt의 평균 변화로 해석해야 한다.
- [method] “정규화 기온 1 늘어난다” 문제에서 [예시 생략]하라고 요구했다.

**bk1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “temp가 cnt를 바꾸는 원인이며” 단순 상관·회귀 결과를 인과로 단정하고 있다.
- [interpretation] “temp를 늘리면 cnt도 반드시 달라진다” 「반드시」는 인과적 필연성을 주장하는 표현으로, 회귀 분석의 해석 범위를 넘어서는 과잉 해석이다.
- [interpretation] “다른 변수가 같을 때” 단순 회귀에는 다른 변수가 없으므로 이 표현은 다중 회귀의 조건을 혼용한 것이다.

**bk1 · sign** (needs_work) 놓친 것: 없음
- [number] “temp의 계수는 -6640.710” 계산 결과와 부호가 반대이다. temp 계수의 부호를 다시 확인해 보라.

**bk2 · correct** (needs_work) 놓친 것: 없음
- [interpretation] “p = 0.110이다” p값의 정의를 한 문장이라도 덧붙이면 해석이 더 정확해짐.
- [interpretation] “workingday 하나로 단정할 수는 없다” 어떤 교란변수(계절, 기온 등)가 영향을 줄 수 있는지 구체적으로 언급하면 더 좋음.

**bk2 · pvalue** (needs_work) 놓친 것: 없음
- [interpretation] “두 평균이 같다는 가설이 참일 확률이 0.110” p값의 정의를 다시 확인하라.
- [interpretation] “차이의 크기가 매우 크다” p=0.110은 유의수준 0.05에서 유의하지 않은 결과이므로, 평균 차이가 크다고 결론지을 수 없다. 유의하지 않은 결과의 올바른 해석을 다시 써 보라.

**bk2 · causal** (needs_work) 놓친 것: 없음

**bk3 · correct** (needs_work) 놓친 것: 없음
- [assumption] “산점도로 이상값과 비선형 패턴을” 스피어먼은 비선형 단조 관계도 포착하므로 '비선형 패턴 확인'이 주된 전제 검토가 아니다. 결측치 처리 여부나 순위 가능 여부를 확인했다고 쓰는 것이 더 적절하다.

**bk3 · sign** (needs_work) 놓친 것: 없음
- [number] “상관계수는 0.098” rho의 부호가 계산 결과와 반대다. 부호를 다시 확인해 보라.
- [interpretation] “양의 약한 단조 관계” rho 부호가 음수이므로 방향 해석이 반대다.
- [interpretation] “hum가 클수록 cnt도 큰 경향” 음의 상관이라면 방향이 반대여야 한다.

**bk3 · numbers** (needs_work) 놓친 것: 없음
- [number] “상관계수는 -0.080” rho 값을 다시 계산해 보세요. 계산 표와 차이가 있습니다.

**wn1 · correct** (needs_work) 놓친 것: 없음
- [assumption] “확인해야 한다” 산점도 확인을「해야 한다」는 권고만 있고 실제로 점검한 내용이 없다.

**wn1 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “alcohol가 quality를 결정하는 원인이므로” 상관 결과를 인과로 단정하고 있다. 상관은 방향과 강도만 알려 줄 뿐 인과를 증명하지 못한다.
- [interpretation] “alcohol를 높이면 quality도 확실히 올라간다” 관찰 데이터의 상관만으로 개입 효과를 주장하는 것은 인과 추론 오류다.

**wn1 · numbers** (needs_work) 놓친 것: 없음
- [number] “상관계수는 0.390” r 값이 계산 결과와 불일치한다. alcohol과 quality에 대해 피어슨 상관을 다시 계산해 보라.
- [interpretation] “양의 약한 선형 관계” 재계산한 r의 절댓값을 기준으로 강도를 다시 판단하라. '약한'이 적절한지 검토가 필요하다.

**wn2 · correct** (needs_work) 놓친 것: 없음
- [assumption] “잔차 그림으로 선형성과 등분산을” alcohol과 volatile acidity 간 상관계수나 VIF를 확인했는지 추가하라.

**wn2 · sign** (needs_work) 놓친 것: 없음
- [number] “alcohol의 계수는 -0.314” alcohol 계수의 부호가 계산 결과와 반대다. 부호를 다시 확인하고, 부호에 맞는 해석 문장도 함께 수정하라.
- [assumption] “잔차 그림으로 선형성과 등분산을” alcohol과 volatile acidity의 상관계수를 계산해 다중공선성 문제를 언급하라.

**wn2 · causal** (needs_work) 놓친 것: 없음
- [interpretation] “alcohol가 quality를 바꾸는 원인이며” 회귀 분석 결과를 인과 관계로 단정하고 있다.

**wn3 · correct** (needs_work) 놓친 것: 없음
- [assumption] “표본이 한 지역의 와인이라” 원문에 '한 지역'이라는 근거가 없음. 데이터 출처에 대한 단정적 표현을 피하거나 근거를 제시하세요.

**wn3 · numbers** (needs_work) 놓친 것: 없음
- [number] “평균 11.67%” alcohol 평균이 계산 표와 달라요. 다시 계산해 보세요.
- [number] “표준편차 1.33” alcohol 표준편차가 계산 표와 달라요. 다시 계산해 보세요.
- [interpretation] “다른 지역으로 일반화하는 데는 한계” 기술 통계의 한계를 '정규성 판단 불가'나 '인과 설명 불가' 측면에서 언급해야 해요.

**wn3 · skew** (needs_work) 놓친 것: 없음
- [interpretation] “평균이 중앙값보다 작고” 본인이 쓴 수치(평균 10.42, 중앙값 10.20)를 보면 평균이 중앙값보다 크므로 '작고'는 사실과 반대. 이에 따라 왼쪽 치우침 결론도 뒤집힘.
- [interpretation] “왼쪽으로 치우친(음의 왜도)” 평균 > 중앙값이면 오른쪽(양의 왜도) 꼬리가 긴 분포. 방향을 다시 확인할 것.


## 추출 (genre·ops)

- 문항 찾음 12/12, genre=data 12/12, 연산 종류 맞음 12/12, 연산·열까지 맞음 12/12

- pg1: genre=data ops=['ols(y=body_mass_g, x=[flipper_length_mm])']
- pg2: genre=data ops=['ttest(y=body_mass_g, by=sex)']
- pg3: genre=data ops=['chi2(a=species, b=island)']
- st1: genre=data ops=['pearson(x=G1, y=G3)']
- st2: genre=data ops=['ols(y=G3, x=[studytime, absences])']
- st3: genre=data ops=['ttest(y=G3, by=sex)']
- bk1: genre=data ops=['ols(y=cnt, x=[temp])']
- bk2: genre=data ops=['ttest(y=cnt, by=workingday)']
- bk3: genre=data ops=['spearman(x=hum, y=cnt)']
- wn1: genre=data ops=['pearson(x=alcohol, y=quality)']
- wn2: genre=data ops=['ols(y=quality, x=[alcohol, volatile acidity])']
- wn3: genre=data ops=['describe(col=alcohol)']
