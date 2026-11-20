# 글 답안 점검 스모크

- 시각: 2026-11-20T18:56:17 · 공급자 `local`

| 파일 | 답안 | 판정 | 기대에 맞음 | 결정적 점검 | 항목 (ok/issue/unknown) | 시간(s) |
| --- | --- | --- | --- | --- | --- | --- |
| humanities_mix.txt | good | looks_correct | 예 | nonempty=✓, length_words=✓ | 4/0/0 | 16.2 |
| humanities_mix.txt | short | incomplete | 예 | nonempty=✓, length_words=✗ | 1/3/0 | 15.4 |
| humanities_mix.txt | wrong | needs_work | 예 | nonempty=✓, length_words=✗ | 1/3/0 | 18.6 |
| science_mix.txt | good | looks_correct | 예 | nonempty=✓ | 4/0/0 | 14.3 |
| science_mix.txt | short | incomplete | 예 | nonempty=✓ | 0/4/0 | 11.3 |
| science_mix.txt | wrong | needs_work | 예 | nonempty=✓ | 0/4/0 | 17.9 |
| stem_mix.md | good | looks_correct | 예 | nonempty=✓ | 4/0/0 | 15.7 |
| stem_mix.md | short | incomplete | 예 | nonempty=✓ | 0/4/0 | 10.4 |
| stem_mix.md | wrong | needs_work | 예 | nonempty=✓ | 0/4/0 | 17.3 |

## 못 갖춘 답안의 댓글 (정답을 옮기지 않았는지 사람이 확인, 직접 쓴 문제라 실어도 됨)

**humanities_mix.txt · short** (incomplete)
- ok: 'I want to sleep early'로 바꾸고 싶은 습관을 밝히고 있다.
- issue: 연결어가 'However' 하나뿐이다. 문제에서 최소 두 개를 요구하므로 하나 더 추가해야 한다.
- issue: 구체적인 예시가 전혀 없다. 'it is hard'라는 추상적 표현만 있고 실제 상황이나 일화를 들어 설명하지 않았다.
- issue: 'However' 뒤에 쉼표가 빠져 있다. 또한 분량이 너무 짧아 문법·시제를 폭넓게 확인할 수 없다.
- 다음 할 일: 레슨의 풀이 방향을 다시 보고 빠진 항목을 채워 보세요.

**humanities_mix.txt · wrong** (needs_work)
- issue: 「운동을 더 하고 싶다」는 기존 습관을 '바꾸는[예시 생략]추가하는' 것에 가까워요. 바꾸고 싶은 기존 습관을 명시해야 해요.
- issue: 「그래서」「하지만」「그래도」는 한국어 연결어예요.
- ok: 「매일 아침 30분씩 걷기」라는 구체적인 예시가 들어 있어요.
- issue: 영어로 다시 써야 해요.
- 다음 할 일: 바꾸고 싶은 기존 습관을 정한 뒤, 영어로 150단어 내외(120~180단어)로 다시 작성하세요.

**science_mix.txt · short** (incomplete)
- issue: 「표준오차는 오차다」는 순환 정의일 뿐, 표본 평균 분포의 표준편차라는 핵심 정의를 담고 있지 않아요.
- issue: SE와 σ, n 사이의 관계식이 전혀 언급되지 않았어요.
- issue: n이 4배일 때 표준오차가 어떻게 변하는지에 대한 설명이 전혀 없어요.
- issue: 표준편차와 표준오차의 구분이 전혀 없어요.
- 다음 할 일: 레슨의 풀이 방향을 다시 보고 빠진 항목을 채워 보세요.

**science_mix.txt · wrong** (needs_work)
- issue: 표준오차를 '표준편차와 같은 말'이라고 했는데, 표준오차는 표본 평균의 표본분포의 표준편차이지 개별 데이터의 표준편차와 같은 것이 아닙니다.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 표준편차와 표준오차를 구분하라는 요구에 대해 오히려 '같은 말'이라고 혼동하고 있습니다.
- 다음 할 일: 레슨의 풀이 방향을 다시 보고 빠진 항목을 채워 보세요.

**stem_mix.md · short** (incomplete)
- issue: 힙 구성 단계와 추출 단계를 나누어 설명하는 내용이 전혀 없습니다.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- 다음 할 일: 힙 정렬을 '힙 구성'과 '추출' 두 단계로 나누어 각 단계의 복잡도를 계산하는 과정을 다시 정리해 보세요.

**stem_mix.md · wrong** (needs_work)
- issue: 힙 구성 단계와 추출 단계로 나누어 설명하지 않고, 피벗 기반 분할 방식(퀵 정렬의 특징)을 힙 정렬이라고 서술하고 있다.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- issue: 이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요.
- 다음 할 일: 힙 정렬의 실제 동작(힙 구성 → 루트 추출 반복)을 다시 확인하고, 퀵 정렬과 혼동하지 않도록 두 알고리즘의 차이를 정리한 뒤 다시 작성하세요.

