# 평가 결과 — lang1_solve

- 시각: 2026-11-19T22:31:43 · 소요 2932s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 21/21 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 0.852 |
| 개념 수 / 정답 수 | 1.437 |
| 파싱 실패율 (시도 기준) | 0.023 |
| 번들 반려율 (시도 기준) | 0.091 |
| 첫 시도 통과율 | 0.931 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 129.871s / 45.205s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 200,276 / 129,137 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ArrayStack.java | ready | 5 | 1.00/1.00 | 0.80 | 1/6 | 0 | 180.9s | - | 클래스 필드와 isEmpty() |
| GradeBook.java | ready | 4 | 1.00/1.00 | 1.00 | 1/5 | 0 | 148.0s | - | - |
| BinarySearch.java | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 105.4s | - | - |
| matrix.c | ready | 2 | 1.00/1.00 | 1.00 | 0/2 | 0 | 72.0s | - | - |
| strutil.c | ready | 4 | 1.00/1.00 | 1.00 | 1/5 | 0 | 161.4s | - | - |
| queue.c | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 126.7s | - | 원형 큐 인덱스 계산 |
| vector_stats.cpp | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 132.0s | - | - |
| shape.cpp | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 127.2s | - | Shape 추상 클래스 |
| graph_bfs.cpp | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 122.3s | - | 인접 리스트로 그래프 표현 |
| todo_list.js | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 111.7s | - | TodoList 생성자 |
| array_utils.js | ready | 4 | 1.00/1.00 | 1.00 | 1/5 | 0 | 163.4s | - | - |
| event_emitter.js | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 117.9s | - | EventEmitter 기본 구조 |
| inventory.ts | ready | 4 | 1.00/1.00 | 1.00 | 0/4 | 0 | 120.4s | - | - |
| calc_parser.ts | ready | 4 | 1.00/1.00 | 0.50 | 0/4 | 0 | 112.6s | - | Token 타입, OPS 집합 |
| lru_cache.ts | ready | 3 | 1.00/1.00 | 0.67 | 0/3 | 0 | 126.9s | - | Map 삽입 순서를 이용한 LRU 원리 |
| wordcount.go | ready | 4 | 1.00/1.00 | 0.75 | 0/4 | 0 | 110.0s | - | WordCount 구조체 |
| bank.go | ready | 4 | 1.00/1.00 | 0.75 | 4/8 | 0 | 211.6s | - | Account 구조체와 기본 메서드 |
| merge_sort.go | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 97.8s | - | - |
| stack.rs | ready | 6 | 1.00/1.00 | 0.67 | 0/6 | 0 | 167.5s | - | Stack<T> 구조체 정의, Stack::is_empty |
| stats.rs | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 102.9s | - | - |
| fib_memo.rs | ready | 3 | 1.00/1.00 | 1.00 | 0/3 | 0 | 108.7s | - | - |

반려 사유:

- 힌트 2에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 2
- JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 … × 2
- 유효한 루브릭 포인트가 0개입니다. 3~5개가 필요합니다.… × 2
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 3개 있습니다 (예: `x… × 1
- 과제 해결 레슨에 필수 블록이 없습니다: approach (순서: req… × 1
- 힌트 2에 정답 코드처럼 보이는 인라인 코드가 3개 있습니다 (예: `x… × 1
- 과제 해결 레슨에 필수 블록이 없습니다: requirement, io, … × 1

### 추출된 개념

- **ArrayStack.java**: c1 grow() 메서드 (done, [[24, 26]], ok×1); c2 ArrayStack.push 구현 (todo, [[28, 31]], ok×1); c3 클래스 필드와 isEmpty() (done, [[8, 18]], ok×1); c4 ArrayStack.pop 구현 (todo, [[33, 37]], ok×2); c5 ArrayStack.peek 구현 (todo, [[39, 43]], ok×1)
- **GradeBook.java**: c1 scores 데이터 구조와 addScore (done, [[7, 7], [9, 14]], ok×1); c2 GradeBook.average 구현 (todo, [[16, 19]], ok×1); c3 GradeBook.topStudent 구현 (todo, [[21, 24]], ok×2); c4 GradeBook.letterGrade 구현 (todo, [[26, 32]], ok×1)
- **BinarySearch.java**: c1 search (이진 탐색) (done, [[3, 12]], ok×1); c2 lowerBound (done, [[15, 23]], ok×1); c3 insertionSort (done, [[26, 36]], ok×1)
- **matrix.c**: c1 mat_mul 구현 (todo, [[13, 15]], ok×1); c2 transpose 구현 (todo, [[17, 19]], ok×1)
- **strutil.c**: c1 my_strlen (done, [[7, 11]], ok×1); c2 str_reverse (todo, [[13, 16]], ok×1); c3 count_vowels (todo, [[18, 22]], ok×1); c4 is_palindrome (todo, [[24, 28]], ok×2)
- **queue.c**: c1 Queue 구조체 설계 (done, [[4, 10]], ok×1); c2 원형 큐 인덱스 계산 (theory, [[17, 17]], ok×1); c3 q_push (done, [[18, 23]], ok×1); c4 q_pop (done, [[25, 31]], ok×1)
- **vector_stats.cpp**: c1 stats::median (todo, [[17, 20]], ok×1); c2 stats::mode (todo, [[22, 25]], ok×1); c3 stats::mean (done, [[9, 15]], ok×1); c4 stats::variance (todo, [[27, 31]], ok×1)
- **shape.cpp**: c1 Shape 추상 클래스 (theory, [[6, 11]], ok×1); c2 Circle::area 구현 (todo, [[17, 20]], ok×1); c3 Rectangle::perimeter 구현 (todo, [[29, 32]], ok×1); c4 total_area 구현 (todo, [[36, 39]], ok×1)
- **graph_bfs.cpp**: c1 인접 리스트로 그래프 표현 (done, [[5, 5]], ok×1); c2 add_edge (무방향 간선 추가) (done, [[7, 11]], ok×1); c3 bfs_dist (BFS 최단 거리) (done, [[13, 30]], ok×1); c4 count_components (연결 요소 개수) (done, [[32, 49]], ok×1)
- **todo_list.js**: c1 TodoList 생성자 (done, [[3, 7]], ok×1); c2 TodoList.add (todo, [[10, 12]], ok×1); c3 TodoList.complete (todo, [[15, 17]], ok×1); c4 TodoList.pending (todo, [[20, 22]], ok×1)
- **array_utils.js**: c1 flattenOnce (done, [[8, 9]], ok×1); c2 chunk (todo, [[3, 6]], ok×2); c3 debounce (todo, [[11, 17]], ok×1); c4 intersection (todo, [[19, 23]], ok×1)
- **event_emitter.js**: c1 EventEmitter 기본 구조 (done, [[1, 4]], ok×1); c2 on / off: 구독과 해제 (done, [[6, 16]], ok×1); c3 once: wrapper 패턴 (done, [[18, 25]], ok×1); c4 emit: 복사본 순회 (done, [[27, 30]], ok×1)
- **inventory.ts**: c1 Item 인터페이스와 items Map (done, [[1, 9]], ok×1); c2 Inventory.add 구현 (todo, [[11, 14]], ok×1); c3 Inventory.remove 구현 (todo, [[16, 19]], ok×1); c4 Inventory.totalValue 구현 (todo, [[21, 24]], ok×1)
- **calc_parser.ts**: c1 Token 타입 (theory, [[1, 1]], ok×1); c2 OPS 집합 (done, [[3, 3]], ok×1); c3 tokenize (todo, [[5, 9]], ok×1); c4 toRPN (todo, [[14, 20]], ok×1)
- **lru_cache.ts**: c1 Map 삽입 순서를 이용한 LRU 원리 (theory, [[1, 3]], ok×1); c2 get(): delete + set으로 접근 순서 갱신 (done, [[9, 15]], ok×1); c3 put(): 용량 초과 시 맨 앞 키 eviction (done, [[17, 24]], ok×1)
- **wordcount.go**: c1 Normalize 함수 (done, [[10, 18]], ok×1); c2 CountWords 구현 (todo, [[20, 24]], ok×1); c3 WordCount 구조체 (done, [[26, 29]], ok×1); c4 TopN 구현 (todo, [[32, 34]], ok×1)
- **bank.go**: c1 Account 구조체와 기본 메서드 (done, [[8, 20]], ok×1); c2 Deposit 구현 (todo, [[22, 25]], ok×3); c3 Withdraw 구현 (todo, [[27, 30]], ok×3); c4 Transfer 구현 (todo, [[32, 35]], ok×1)
- **merge_sort.go**: c1 merge (done, [[5, 20]], ok×1); c2 MergeSort (done, [[22, 29]], ok×1); c3 CountInversions (done, [[31, 53]], ok×1)
- **stack.rs**: c1 Stack<T> 구조체 정의 (done, [[2, 10]], ok×1); c2 Stack::push 구현 (todo, [[12, 14]], ok×1); c3 Stack::pop 구현 (todo, [[17, 19]], ok×1); c4 Stack::peek 구현 (todo, [[22, 24]], ok×1); c5 Stack::is_empty (done, [[26, 28]], ok×1); c6 balanced 구현 (todo, [[32, 34]], ok×1)
- **stats.rs**: c1 mean 함수 (done, [[3, 9]], ok×1); c2 median 구현 (todo, [[11, 15]], ok×1); c3 frequencies 구현 (todo, [[17, 21]], ok×1)
- **fib_memo.rs**: c1 fib_memo: HashMap 메모이제이션 (done, [[3, 14]], ok×1); c2 fib_iter: 반복문 기반 피보나치 (done, [[16, 25]], ok×1); c3 Iterator trait 구현 (Fib 구조체) (done, [[27, 41]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 21/21 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 39/39 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.44 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 137.257s / 41.964s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ArrayStack.java | solve | 3 | 2 | 0 | 1.00 | 1.00 | - |
| GradeBook.java | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| BinarySearch.java | full | 0 | 0 | 0 | - | - | - |
| matrix.c | solve | 2 | 0 | 0 | 1.00 | 1.00 | - |
| strutil.c | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| queue.c | full | 0 | 0 | 0 | - | - | - |
| vector_stats.cpp | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| shape.cpp | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| graph_bfs.cpp | full | 0 | 0 | 0 | - | - | - |
| todo_list.js | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| array_utils.js | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| event_emitter.js | full | 0 | 0 | 0 | - | - | - |
| inventory.ts | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| calc_parser.ts | solve | 2 | 2 | 0 | 1.00 | 1.00 | - |
| lru_cache.ts | full | 0 | 0 | 0 | - | - | - |
| wordcount.go | solve | 2 | 2 | 0 | 1.00 | 1.00 | - |
| bank.go | solve | 3 | 1 | 0 | 1.00 | 1.00 | - |
| merge_sort.go | full | 0 | 0 | 0 | - | - | - |
| stack.rs | solve | 4 | 2 | 0 | 1.00 | 1.00 | - |
| stats.rs | solve | 2 | 1 | 0 | 1.00 | 1.00 | - |
| fib_memo.rs | full | 0 | 0 | 0 | - | - | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **ArrayStack.java**: c1 [P] grow() 메서드 ok×1; c2 [T] ArrayStack.push 구현 ←c1 ok×1; c3 [P] 클래스 필드와 isEmpty() ok×1; c4 [T] ArrayStack.pop 구현 ←c3 ok×2; c5 [T] ArrayStack.peek 구현 ←c3 ok×1
- **GradeBook.java**: c1 [P] scores 데이터 구조와 addScore ok×1; c2 [T] GradeBook.average 구현 ←c1 ok×1; c3 [T] GradeBook.topStudent 구현 ok×2; c4 [T] GradeBook.letterGrade 구현 ok×1
- **matrix.c**: c1 [T] mat_mul 구현 ok×1; c2 [T] transpose 구현 ok×1
- **strutil.c**: c1 [P] my_strlen ok×1; c2 [T] str_reverse ←c1 ok×1; c3 [T] count_vowels ok×1; c4 [T] is_palindrome ←c1 ok×2
- **vector_stats.cpp**: c1 [T] stats::median ok×1; c2 [T] stats::mode ok×1; c3 [P] stats::mean ok×1; c4 [T] stats::variance ←c3 ok×1
- **shape.cpp**: c1 [P] Shape 추상 클래스 ok×1; c2 [T] Circle::area 구현 ←c1 ok×1; c3 [T] Rectangle::perimeter 구현 ←c1 ok×1; c4 [T] total_area 구현 ←c1 ok×1
- **todo_list.js**: c1 [P] TodoList 생성자 ok×1; c2 [T] TodoList.add ←c1 ok×1; c3 [T] TodoList.complete ←c1 ok×1; c4 [T] TodoList.pending ←c1 ok×1
- **array_utils.js**: c1 [P] flattenOnce ok×1; c2 [T] chunk ←c1 ok×2; c3 [T] debounce ok×1; c4 [T] intersection ok×1
- **inventory.ts**: c1 [P] Item 인터페이스와 items Map ok×1; c2 [T] Inventory.add 구현 ←c1 ok×1; c3 [T] Inventory.remove 구현 ←c1 ok×1; c4 [T] Inventory.totalValue 구현 ←c1 ok×1
- **calc_parser.ts**: c1 [P] Token 타입 ok×1; c2 [P] OPS 집합 ok×1; c3 [T] tokenize ←c1,c2 ok×1; c4 [T] toRPN ←c1 ok×1
- **wordcount.go**: c1 [P] Normalize 함수 ok×1; c2 [T] CountWords 구현 ←c1 ok×1; c3 [P] WordCount 구조체 ok×1; c4 [T] TopN 구현 ←c3 ok×1
- **bank.go**: c1 [P] Account 구조체와 기본 메서드 ok×1; c2 [T] Deposit 구현 ←c1 ok×3; c3 [T] Withdraw 구현 ←c1 ok×3; c4 [T] Transfer 구현 ok×1
- **stack.rs**: c1 [P] Stack<T> 구조체 정의 ok×1; c2 [T] Stack::push 구현 ←c1 ok×1; c3 [T] Stack::pop 구현 ←c1 ok×1; c4 [T] Stack::peek 구현 ←c1 ok×1; c5 [P] Stack::is_empty ok×1; c6 [T] balanced 구현 ←c5 ok×1
- **stats.rs**: c1 [P] mean 함수 ok×1; c2 [T] median 구현 ←c1 ok×1; c3 [T] frequencies 구현 ←c1 ok×1

## 비정상 입력

통과 3/3

| 파일 | 기대 | 결과 | 판정 | 개념 | 시간 |
| --- | --- | --- | --- | --- | --- |
| minified.js | ready_or_fail:E_NO_CONCEPTS | ready  | PASS | 재귀 피보나치 함수 a(n), 함수 팩토리 패턴 (v0~vN) | 70.5s |
| broken_braces.java | ready | ready  | PASS | add 메서드 참고, mul 메서드 구현 | 62.2s |
| header_only.h | ready_or_fail:E_NO_CONCEPTS | ready  | PASS | Node 구조체, 연결 리스트 API 설계 | 71.7s |
