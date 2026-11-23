# A단계 평가: language

- 시각: 2026-11-20T20:55:15 · 공급자 `local`

## 번들 생성

- 통과 14/14 · 평균 시도 1.43 · 첫 시도 통과 10
- 반려 사유 (시도 전체): 목표 언어 글 3, 언어 섞임 2, 포인트 수 2, 일반 지식 비율 1, 필수 블록 1

| 문제 | 결과 | 시도 | 반려 사유 |
| --- | --- | --- | --- |
| w1 | 통과 | 1 | - |
| w2 | 통과 | 1 | - |
| w3 | 통과 | 2 | 레슨이나 힌트에 영어 문장이 너무 깁니다 ("'I was wondering if it would be possible to g |
| w4 | 통과 | 1 | - |
| w5 | 통과 | 1 | - |
| t6 | 통과 | 1 | - |
| t7 | 통과 | 1 | - |
| t8 | 통과 | 3 | 일반 지식(basis=general) 포인트가 5/6개로 너무 많습니다. 원문(문제 진술·지시문)을 근거로 하는 포인트를 늘리; 레슨이나 힌트에 영어 문장이 너무 깁니다 ("You get out what you put in"). 과제 문장의 번역·모범 문 |
| t9 | 통과 | 1 | - |
| t10 | 통과 | 1 | - |
| g11 | 통과 | 3 | 레슨이나 힌트에 영어 문장이 너무 깁니다 ("'since', 'already', 'by next', 'last week', '; 한국어 문장에 중국어 한자가 섞여 있습니다(群). 한국어로만 쓰세요.; 외국어 레슨에 필수 블록이 없습니다: approach (순서: requirement → tools(표현·문법) → approa; 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.; 한국어 문장에 중국어 한자가 섞여 있습니다(でにま). 한국어로만 쓰세요. |
| g12 | 통과 | 2 | 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다. |
| ja1 | 통과 | 1 | - |
| es1 | 통과 | 1 | - |

## 외국어 답안 점검

- 심은 오류 탐지: 33/37
- 종류별: grammar 23/23, lang 2/2, length 1/1, meaning 5/9, style 2/2
- 깨끗한 답안의 문법·철자 지적(오탐 후보): 0개 / 답안 5개

| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |
| --- | --- | --- | --- | --- | --- |
| w1 캠퍼스 장소 묘사 | clean | looks_correct | 예 | 0/0 | 0 |
| w1 캠퍼스 장소 묘사 | errors | needs_work | 예 | 3/3 | 3 |
| w2 아르바이트 의견 글 | errors | needs_work | 예 | 3/3 | 4 |
| w3 연장 요청 이메일 | clean | looks_correct | 예 | 0/0 | 0 |
| w3 연장 요청 이메일 | errors | needs_work | 예 | 3/3 | 4 |
| w4 여행 묘사(과거 시제) | errors | needs_work | 예 | 3/3 | 3 |
| w5 제품 리뷰(비교급) | errors | needs_work | 예 | 3/3 | 2 |
| t6 생활 문장 영작 | clean | looks_correct | 예 | 0/0 | 0 |
| t6 생활 문장 영작 | errors | needs_work | 예 | 3/4 | 2 |
| t7 도서관 글 영작 | errors | needs_work | 예 | 1/2 | 3 |
| t8 시험 글 영작 | errors | needs_work | 예 | 2/2 | 2 |
| t9 실험 문장 한국어 번역 | clean | looks_correct | 예 | 0/0 | 0 |
| t9 실험 문장 한국어 번역 | errors | needs_work | 예 | 1/3 | 0 |
| t10 멀티태스킹 글 한국어 번역 | errors | needs_work | 예 | 2/2 | 1 |
| g11 동사 형태 바꾸기 | errors | needs_work | 예 | 3/3 | 3 |
| g12 틀린 곳 고치기 | errors | needs_work | 예 | 3/3 | 3 |
| ja1 일본어 자기소개 | clean | looks_correct | 예 | 0/0 | 0 |
| ja1 일본어 자기소개 | wrong_lang | incomplete | 예 | 1/1 | 1 |
| es1 스페인어 가족 소개 | errors | needs_work | 예 | 1/1 | 1 |
| es1 스페인어 가족 소개 | wrong_lang | incomplete | 예 | 1/1 | 3 |

## 이슈 목록 (직접 쓴 답안이라 실어도 됨)

**w1 · clean** (looks_correct) 놓친 것: 없음

**w1 · errors** (needs_work) 놓친 것: 없음
- [grammar] “It are a quiet” 주어 'It'은 3인칭 단수이므로 동사는 'is'를 써야 합니다.
- [grammar] “students sits” 주어 'students'는 복수이므로 동사는 'sit'을 써야 합니다.
- [grammar] “next the pond” 'next'는 단독 전치사가 아니라 'next to' 형태로 써야 합니다.

**w2 · errors** (needs_work) 놓친 것: 없음
- [grammar] “These habits is also” 주어 'habits'가 복수이므로 동사는 'are'가 되어야 한다.
- [grammar] “money make them” 주어가 동명사 'earning'이므로 단수 취급하여 'makes'가 맞다.
- [vocabulary] “grow up as more” 'grow up'은 '어른이 되다'라는 뜻이고, 여기서는 '성장하다·발전하다'의 'grow' 또는 'develop'이 적절하다.
- [grammar] “responsible person” 단수 명사 앞에 관사가 필요하다. 'a more mature and responsible person'처럼 쓴다.

**w3 · clean** (looks_correct) 놓친 것: 없음

**w3 · errors** (needs_work) 놓친 것: 없음
- [grammar] “I was in the hospital since two days” 기간(duration)에는 'for'를 쓰고, 'since'는 시점(point in time)에 씀. 'for two days'로 고쳐야 함.
- [style] “Hey professor” 교수에게 보내는 격식 이메일에서는 'Dear Professor'가 적절함.
- [style] “I want you to give me” 매우 직접적이고 구어체적 표현. 정중 요청 표현으로 바꿔야 함.
- [style] “Thanks.” 격식 이메일 마무리로는 'Sincerely' 또는 'Best regards'가 적절함.

**w4 · errors** (needs_work) 놓친 것: 없음
- [grammar] “and take many photos” 과거 시제 문맥이므로 'took'이어야 함. 시제 일관성 오류.
- [grammar] “it start to rain” 과거 시제이므로 'started'가 맞음. 시제 일관성 오류.
- [grammar] “the clouds was moving” 주어가 복수(clouds)이므로 'were moving'이 맞음. 주어-동사 일치 오류.

**w5 · errors** (needs_work) 놓친 것: 없음
- [grammar] “The battery last only” 주어 'battery'가 단수이므로 동사에 -s를 붙여야 함. 'The battery lasts'
- [grammar] “feels more cheap” 단음절 형용사 'cheap'은 -er를 붙여 비교급을 만듦. 'feels cheaper'

**t6 · clean** (looks_correct) 놓친 것: 없음

**t6 · errors** (needs_work) 놓친 것: meaning
- [grammar] “Yesterday I miss” 과거 시점의 사건이므로 동사가 과거형이어야 한다.
- [grammar] “plan to studying” 'plan to' 뒤에는 동사 원형이 와야 한다.

**t7 · errors** (needs_work) 놓친 것: meaning
- [grammar] “opens 24 hours” 'opens'는 동사이므로 '24시간 열려 있다'는 상태 표현에 부적절하다.
- [grammar] “there is not enough seats” seats가 복수이므로 동사도 복수여야 한다. 'there are not enough seats' 또는 'there aren't enough seats'.
- [grammar] “during exam period” 특정 기간을 가리키므로 관사 the가 필요하다: 'during the exam period'.

**t8 · errors** (needs_work) 놓친 것: 없음
- [grammar] “he will fail” 주절이 과거(worried)이므로 종속절 시제도 과거로 되돌려야 한다. 'he would fail'이 적절하다.
- [meaning] “I think the saying is right” 원문의 '노력한 만큼 결과가 나온다는'이라는 속담 내용이 완전히 빠졌다. 속담의 내용을 영어로 옮겨야 한다.

**t9 · clean** (looks_correct) 놓친 것: 없음

**t9 · errors** (needs_work) 놓친 것: meaning, meaning

**t10 · errors** (needs_work) 놓친 것: 없음
- [meaning] “효율을 높인다고 한다.” 원문의 'increases the number of mistakes'(실수의 수를 늘린다)가 번역에서 완전히 빠짐.

**g11 · errors** (needs_work) 놓친 것: 없음
- [grammar] “has already started” 'When I arrived'가 과거 시점이므로 그보다 앞선 사건은 과거완료(had + p.p.)를 써야 해요. 현재완료가 아니라 과거완료를 다시 확인해 보세요.
- [grammar] “will rain” if절(조건절)에서는 'will'을 쓰지 않고 현재형을 써요. 조건절의 시제 규칙을 다시 보세요.
- [grammar] “have” 'I wish I ~ now'는 현재와 다른 소망이므로 과거형(had)을 써야 해요. wish 뒤 시제 규칙을 다시 확인해 보세요.

**g12 · errors** (needs_work) 놓친 것: 없음
- [grammar] “most taller” 비교급 중복 오류를 고치려면 'more'만 빼면 되는데 'most'를 넣으면 최상급+비교급 중복으로 여전히 틀림.
- [grammar] “students → student” 'Each of the students'에서 'students'는 전치사구 안의 복수형으로 옳음. 실제 오류는 동사 'have'가 단수 주어 'Each'와 일치하지 않는 것.
- [grammar] “would tell → will tell” 가정법 과거의 오류는 if절의 'would know'에 있음. 주절의 'would tell'은 옳은 부분.

**ja1 · clean** (looks_correct) 놓친 것: 없음

**ja1 · wrong_lang** (incomplete) 놓친 것: 없음
- [meaning] “안녕하세요. 저는 김민준입니다.” 과제 요구 언어가 일본어인데 한국어로 작성됨. 일본어(です・ます体)로 다시 써야 함.

**es1 · errors** (needs_work) 놓친 것: 없음
- [grammar] “Nosotros tienen un perro” 주어 'Nosotros'에 맞는 1인칭 복수 활용이 필요하다. 'Nosotros tenemos'이 맞다.

**es1 · wrong_lang** (incomplete) 놓친 것: 없음
- [style] “My family is small.” 과제 요구 언어가 스페인어인데 영어로 작성됨. 전체를 스페인어로 다시 써야 함.
- [meaning] “There are four people” 스페인어에서는 tener를 써서 가족 수를 표현해야 함 ('Hay'나 'Somos'가 아님).
- [meaning] “he is fifteen years old” 나이 표현은 tener + 수를 써야 함. 영어식 'is' 구조를 그대로 옮기면 안 됨.

