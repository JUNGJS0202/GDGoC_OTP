# 평가 결과 — lang1_full

- 시각: 2026-11-19T23:44:48 · 소요 2582s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "full"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 21/21 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 0.976 |
| 개념 정밀도 | 0.939 |
| 개념 수 / 정답 수 | 1.306 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.099 |
| 첫 시도 통과율 | 0.925 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 114.333s / 43.405s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 174,617 / 116,200 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ArrayStack.java | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 131.5s | - | - |
| GradeBook.java | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 110.8s | - | - |
| BinarySearch.java | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 94.2s | - | - |
| matrix.c | ready | 3 | 1.00/1.00 | 1.00 | 1/4 | 0 | 111.5s | - | - |
| strutil.c | ready | 4 | 1.00/1.00 | 1.00 | 2/6 | 0 | 168.6s | - | - |
| queue.c | ready | 2 | 1.00/0.50 | 1.00 | 0/2 | 0 | 76.4s | - | - |
| vector_stats.cpp | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 124.8s | - | - |
| shape.cpp | ready | 4 | 1.00/1.00 | 0.75 | 1/5 | 0 | 149.7s | - | 추상 클래스 Shape |
| graph_bfs.cpp | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 87.5s | - | - |
| todo_list.js | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 84.5s | - | - |
| array_utils.js | ready | 4 | 1.00/1.00 | 1.00 | 1/5 | 0 | 140.0s | - | - |
| event_emitter.js | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 96.5s | - | - |
| inventory.ts | ready | 4 | 1.00/1.00 | 1.00 | 1/5 | 0 | 132.4s | - | - |
| calc_parser.ts | ready | 4 | 1.00/1.00 | 0.75 | 2/6 | 0 | 170.4s | - | Token 타입 (discriminated union) |
| lru_cache.ts | ready | 3 | 1.00/1.00 | 0.67 | 0/3 | 0 | 97.5s | - | LRU Cache와 Map 삽입 순서 |
| wordcount.go | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 86.6s | - | - |
| bank.go | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 118.2s | - | Account 구조체와 캡슐화 |
| merge_sort.go | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 94.5s | - | - |
| stack.rs | ready | 5 | 1.00/1.00 | 0.80 | 0/5 | 0 | 147.9s | - | Stack<T> 구조체 설계 |
| stats.rs | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 85.3s | - | - |
| fib_memo.rs | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 92.2s | - | - |

반려 사유:

- lesson.blocks에 내용이 있는 explain 블록이 하나도 없습… × 4
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 4
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 2
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 4개 있습니다 (예: `x… × 1
- 힌트 2에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 1

### 추출된 개념

- **ArrayStack.java**: c1 grow() (done, [[24, 26]], ok×1); c2 push(T x) (todo, [[28, 31]], ok×1); c3 pop() (todo, [[33, 37]], ok×1); c4 peek() (todo, [[39, 43]], ok×1)
- **GradeBook.java**: c1 addScore와 computeIfAbsent (done, [[7, 14]], ok×1); c2 average (todo, [[16, 19]], ok×1); c3 topStudent (todo, [[21, 24]], ok×1); c4 letterGrade (todo, [[26, 32]], ok×1)
- **BinarySearch.java**: c1 search (이진탐색) (done, [[3, 12]], ok×1); c2 lowerBound (하한 이진탐색) (done, [[15, 23]], ok×1); c3 insertionSort (삽입정렬) (done, [[26, 36]], ok×1)
- **matrix.c**: c1 mat_mul (todo, [[13, 15]], ok×2); c2 transpose (todo, [[17, 19]], ok×1); c3 trace (done, [[21, 26]], ok×1)
- **strutil.c**: c1 my_strlen (done, [[7, 11]], ok×1); c2 str_reverse (todo, [[14, 16]], ok×1); c3 count_vowels (todo, [[19, 22]], ok×3); c4 is_palindrome (todo, [[25, 28]], ok×1)
- **queue.c**: c1 Queue 구조체와 head/count 설계 (done, [[4, 15]], ok×1); c2 원형 큐 push/pop 연산 (done, [[17, 31]], ok×1)
- **vector_stats.cpp**: c1 mean() (done, [[9, 15]], ok×1); c2 median() (todo, [[17, 20]], ok×1); c3 mode() (todo, [[22, 25]], ok×1); c4 variance() (todo, [[27, 31]], ok×1)
- **shape.cpp**: c1 추상 클래스 Shape (done, [[6, 11]], ok×1); c2 Circle::area() 구현 (todo, [[17, 20]], ok×1); c3 Rectangle::perimeter() 구현 (todo, [[29, 32]], ok×1); c4 total_area() 구현 (todo, [[35, 39]], ok×2)
- **graph_bfs.cpp**: c1 인접 리스트 그래프 표현과 add_edge (done, [[5, 5], [8, 11]], ok×1); c2 bfs_dist: BFS 최단 거리 (done, [[13, 30]], ok×1); c3 count_components: 연결 요소 개수 (done, [[32, 49]], ok×1)
- **todo_list.js**: c1 add(title) (todo, [[9, 12]], ok×1); c2 complete(id) (todo, [[14, 17]], ok×1); c3 pending() (todo, [[19, 22]], ok×1)
- **array_utils.js**: c1 chunk (todo, [[3, 6]], ok×1); c2 flattenOnce (done, [[8, 9]], ok×1); c3 debounce (todo, [[11, 17]], ok×2); c4 intersection (todo, [[19, 23]], ok×1)
- **event_emitter.js**: c1 Map 기반 리스너 저장소와 on/off (done, [[1, 16]], ok×1); c2 once: 자기 해제 래퍼 패턴 (done, [[18, 25]], ok×1); c3 emit: 복사본 순회로 안전한 이벤트 발화 (done, [[27, 30]], ok×1)
- **inventory.ts**: c1 Item 인터페이스와 Map<string, Item> 자료구조 (done, [[1, 9]], ok×1); c2 add(item: Item): void (todo, [[11, 14]], ok×1); c3 remove(sku: string, qty: number): boolean (todo, [[16, 19]], ok×1); c4 totalValue(): number (todo, [[21, 24]], ok×2)
- **calc_parser.ts**: c1 Token 타입 (discriminated union) (done, [[1, 1]], ok×1); c2 tokenize (lexer 구현) (todo, [[5, 9]], ok×3); c3 shunting-yard 알고리즘 (toRPN) (todo, [[11, 20]], ok×1); c4 evalRPN (스택 기반 후위 표기 계산) (done, [[22, 33]], ok×1)
- **lru_cache.ts**: c1 LRU Cache와 Map 삽입 순서 (theory, [[1, 3]], ok×1); c2 get 메서드: delete + set으로 최근 사용 이동 (done, [[9, 15]], ok×1); c3 put 메서드: 용량 초과 시 가장 오래된 항목 제거 (done, [[17, 24]], ok×1)
- **wordcount.go**: c1 Normalize (done, [[10, 18]], ok×1); c2 CountWords (todo, [[20, 24]], ok×1); c3 TopN (todo, [[26, 34]], ok×1)
- **bank.go**: c1 Account 구조체와 캡슐화 (done, [[8, 20]], ok×1); c2 Deposit (todo, [[22, 25]], ok×1); c3 Withdraw (todo, [[27, 30]], ok×1); c4 Transfer (todo, [[32, 35]], ok×1)
- **merge_sort.go**: c1 merge (done, [[5, 20]], ok×1); c2 MergeSort (done, [[22, 29]], ok×1); c3 CountInversions (done, [[31, 53]], ok×1)
- **stack.rs**: c1 Stack<T> 구조체 설계 (done, [[2, 10]], ok×1); c2 push 구현 (todo, [[12, 14]], ok×1); c3 pop 구현 (todo, [[16, 19]], ok×1); c4 peek 구현 (todo, [[21, 24]], ok×1); c5 balanced 괄호 짝 검사 (todo, [[31, 34]], ok×1)
- **stats.rs**: c1 mean (done, [[3, 9]], ok×1); c2 median (todo, [[11, 15]], ok×1); c3 frequencies (todo, [[17, 21]], ok×1)
- **fib_memo.rs**: c1 fib_memo: HashMap 메모이제이션 (done, [[3, 14]], ok×1); c2 fib_iter: 반복형 피보나치 (done, [[16, 25]], ok×1); c3 Iterator trait 구현 (Fib) (done, [[27, 41]], ok×1)

## 비정상 입력

통과 3/3

| 파일 | 기대 | 결과 | 판정 | 개념 | 시간 |
| --- | --- | --- | --- | --- | --- |
| minified.js | ready_or_fail:E_NO_CONCEPTS | ready  | PASS | 재귀적 피보나치 함수 a(n), 상수 곱셈 함수 패턴 (v0~v59) | 62.0s |
| broken_braces.java | ready | ready  | PASS | add 메서드, mul 메서드 | 58.5s |
| header_only.h | ready_or_fail:E_NO_CONCEPTS | ready  | PASS | Node 구조체 (자기참조 struct), 연결 리스트 API (list_push, list_len, list_free) | 60.8s |
