# 평가 결과 — big1_solve

- 시각: 2026-11-20T00:28:08 · 소요 2216s
- 모델: local:strata @ http://127.0.0.1:8100/v1 · 설정: `{"scope": "solve"}`

## 검증셋 (개념 추출·번들)

| 지표 | 값 |
| --- | --- |
| 완료 파일 | 4/4 |
| 개념 재현율 (겹침 / 1:1) | 1.0 / 1.0 |
| 개념 정밀도 | 0.806 |
| 개념 수 / 정답 수 | 1.416 |
| 파싱 실패율 (시도 기준) | 0.0 |
| 번들 반려율 (시도 기준) | 0.09 |
| 첫 시도 통과율 | 0.886 |
| 재생성 후 통과율 | 1.0 |
| 최종 실패 번들 | 0 |
| 평균 처리 시간 / 첫 레슨까지 | 554.025s / 69.2s |
| 대기 화면 발생 (개념당 180s 가정) | 0 |
| 길이 한도 종료 | 0 |
| 토큰 (입력/출력) | 236,196 / 118,248 |

| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mini_kernel.c | ready | 17 | 1.00/1.00 | 0.71 | 0/17 | 0 | 575.8s | - | Free list 구조, 페이지 테이블 매크로, struct proc과 procstate, syscalls 배열, struct pipe |
| bomb_phases.c | ready | 17 | 1.00/1.00 | 0.82 | 1/18 | 0 | 604.0s | - | SECRET_SENTENCE, CIPHER_TABLE_TARGET, tree_struct_and_nodes |
| MiniInterpreter.java | ready | 11 | 1.00/1.00 | 0.82 | 3/14 | 0 | 466.8s | - | 문법 정의, AST 노드 정의 |
| kanban_board.js | ready | 16 | 1.00/1.00 | 0.88 | 2/18 | 0 | 569.5s | - | isOverdue(), store.update() |

반려 사유:

- 힌트 2에 정답 코드처럼 보이는 인라인 코드가 3개 있습니다 (예: `x… × 4
- 힌트 3에 정답 코드처럼 보이는 인라인 코드가 2개 있습니다 (예: `x… × 2

### 추출된 개념

- **mini_kernel.c**: c1 Free list 구조 (done, [[47, 58]], ok×1); c2 kfree (todo, [[65, 69]], ok×1); c3 kalloc (todo, [[75, 79]], ok×1); c4 페이지 테이블 매크로 (done, [[97, 108]], ok×1); c5 walk (todo, [[116, 120]], ok×1); c6 map_pages (todo, [[127, 130]], ok×1); c7 struct proc과 procstate (done, [[142, 157]], ok×1); c8 proc_alloc (todo, [[163, 166]], ok×1); c9 scheduler_pick (todo, [[174, 178]], ok×1); c10 sleep_on (todo, [[186, 188]], ok×1); c11 wakeup (todo, [[191, 194]], ok×1); c12 sys_sbrk (todo, [[208, 211]], ok×1); c13 syscalls 배열 (done, [[222, 223]], ok×1); c14 syscall_dispatch (todo, [[229, 233]], ok×1); c15 struct pipe (done, [[241, 251]], ok×1); c16 pipe_write (todo, [[257, 260]], ok×1); c17 pipe_read (todo, [[266, 269]], ok×1)
- **bomb_phases.c**: c1 string_length (todo, [[27, 30]], ok×1); c2 strings_not_equal (todo, [[32, 35]], ok×1); c3 parse_long (done, [[42, 56]], ok×1); c4 read_six_numbers (todo, [[58, 65]], ok×1); c5 SECRET_SENTENCE (done, [[23, 23]], ok×1); c6 phase_1 (todo, [[69, 73]], ok×1); c7 phase_2 (todo, [[75, 82]], ok×1); c8 phase_3 (todo, [[91, 93]], ok×1); c9 func4 (todo, [[99, 109]], ok×1); c10 phase_4 (todo, [[111, 115]], ok×1); c11 CIPHER_TABLE_TARGET (done, [[119, 120]], ok×1); c12 phase_5 (todo, [[127, 129]], ok×1); c13 node_struct_and_nodes (done, [[134, 152]], ok×1); c14 phase_6 (todo, [[154, 164]], ok×1); c15 tree_struct_and_nodes (done, [[168, 175]], ok×1); c16 fun7 (todo, [[177, 188]], ok×2); c17 secret_phase (todo, [[190, 193]], ok×1)
- **MiniInterpreter.java**: c1 문법 정의 (theory, [[6, 28]], ok×1); c2 Lexer.next 연산자 처리 (todo, [[98, 118]], ok×1); c3 AST 노드 정의 (done, [[133, 144]], ok×1); c4 Parser.parseStatement 구현 (todo, [[196, 202]], ok×1); c5 Parser 식 파싱 구현 (todo, [[208, 231]], ok×1); c6 Environment 구조와 Interpreter.exec (done, [[242, 300]], ok×1); c7 Environment.define 구현 (todo, [[250, 253]], ok×2); c8 Environment.get 구현 (todo, [[255, 258]], ok×1); c9 Environment.assign 구현 (todo, [[260, 263]], ok×1); c10 Interpreter.execWhile 구현 (todo, [[302, 305]], ok×2); c11 Interpreter.eval 구현 (todo, [[307, 315]], ok×2)
- **kanban_board.js**: c1 parseTags (todo, [[88, 94]], ok×1); c2 validateForm (todo, [[96, 104]], ok×1); c3 visibleCards (todo, [[107, 109]], ok×2); c4 moveCard (todo, [[117, 119]], ok×2); c5 el() DOM 헬퍼 (done, [[130, 144]], ok×1); c6 isOverdue() (done, [[123, 125]], ok×1); c7 renderCard (todo, [[156, 158]], ok×1); c8 dropIndex() (done, [[171, 178]], ok×1); c9 renderColumn (todo, [[166, 168]], ok×1); c10 renderToolbar() (done, [[181, 190]], ok×1); c11 render (todo, [[197, 199]], ok×1); c12 openModal (todo, [[209, 211]], ok×1); c13 closeModal (todo, [[213, 215]], ok×1); c14 store.update() (done, [[54, 58]], ok×1); c15 submitForm (todo, [[219, 224]], ok×1); c16 onBoardClick (todo, [[227, 229]], ok×1)

## 과제 해결 모드 (scope=solve)

| 지표 | 값 |
| --- | --- |
| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | 4/4 |
| TODO 재현율 (겹침 / 1:1, task 개념 기준) | 1.0 / 1.0 |
| task 개념 정밀도 (TODO 라벨과 매칭) | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 43/43 |
| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | 0 |
| 선행 개념 / task | 0.42 |
| 정답 코드 유출로 반려된 시도 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 554.025s / 69.2s |

| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mini_kernel.c | solve | 12 | 5 | 0 | 1.00 | 1.00 | - |
| bomb_phases.c | solve | 12 | 5 | 0 | 1.00 | 1.00 | - |
| MiniInterpreter.java | solve | 8 | 3 | 0 | 1.00 | 1.00 | - |
| kanban_board.js | solve | 11 | 5 | 0 | 1.00 | 1.00 | - |

### 과제 해결 모드 개념 (역할·선행 연결)

- **mini_kernel.c**: c1 [P] Free list 구조 ok×1; c2 [T] kfree ←c1 ok×1; c3 [T] kalloc ←c1 ok×1; c4 [P] 페이지 테이블 매크로 ok×1; c5 [T] walk ←c4 ok×1; c6 [T] map_pages ←c4 ok×1; c7 [P] struct proc과 procstate ok×1; c8 [T] proc_alloc ←c7 ok×1; c9 [T] scheduler_pick ←c7 ok×1; c10 [T] sleep_on ←c7 ok×1; c11 [T] wakeup ←c7 ok×1; c12 [T] sys_sbrk ←c4 ok×1; c13 [P] syscalls 배열 ok×1; c14 [T] syscall_dispatch ←c13 ok×1; c15 [P] struct pipe ok×1; c16 [T] pipe_write ←c15 ok×1; c17 [T] pipe_read ←c15 ok×1
- **bomb_phases.c**: c1 [T] string_length ok×1; c2 [T] strings_not_equal ok×1; c3 [P] parse_long ok×1; c4 [T] read_six_numbers ←c3 ok×1; c5 [P] SECRET_SENTENCE ok×1; c6 [T] phase_1 ←c5 ok×1; c7 [T] phase_2 ok×1; c8 [T] phase_3 ok×1; c9 [T] func4 ok×1; c10 [T] phase_4 ok×1; c11 [P] CIPHER_TABLE_TARGET ok×1; c12 [T] phase_5 ←c11 ok×1; c13 [P] node_struct_and_nodes ok×1; c14 [T] phase_6 ←c13 ok×1; c15 [P] tree_struct_and_nodes ok×1; c16 [T] fun7 ←c15 ok×2; c17 [T] secret_phase ok×1
- **MiniInterpreter.java**: c1 [P] 문법 정의 ok×1; c2 [T] Lexer.next 연산자 처리 ←c1 ok×1; c3 [P] AST 노드 정의 ok×1; c4 [T] Parser.parseStatement 구현 ←c1,c3 ok×1; c5 [T] Parser 식 파싱 구현 ←c1,c3 ok×1; c6 [P] Environment 구조와 Interpreter.exec ok×1; c7 [T] Environment.define 구현 ←c6 ok×2; c8 [T] Environment.get 구현 ←c6 ok×1; c9 [T] Environment.assign 구현 ←c6 ok×1; c10 [T] Interpreter.execWhile 구현 ←c3,c6 ok×2; c11 [T] Interpreter.eval 구현 ←c3,c6 ok×2
- **kanban_board.js**: c1 [T] parseTags ok×1; c2 [T] validateForm ok×1; c3 [T] visibleCards ok×2; c4 [T] moveCard ok×2; c5 [P] el() DOM 헬퍼 ok×1; c6 [P] isOverdue() ok×1; c7 [T] renderCard ←c5,c6 ok×1; c8 [P] dropIndex() ok×1; c9 [T] renderColumn ←c5,c8 ok×1; c10 [P] renderToolbar() ok×1; c11 [T] render ←c5,c10 ok×1; c12 [T] openModal ←c5 ok×1; c13 [T] closeModal ok×1; c14 [P] store.update() ok×1; c15 [T] submitForm ←c14 ok×1; c16 [T] onBoardClick ←c14 ok×1
