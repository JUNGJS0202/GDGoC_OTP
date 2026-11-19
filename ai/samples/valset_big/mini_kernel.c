/*
 * 운영체제 실습 과제 2: 작은 커널 시뮬레이터 (mini kernel)
 *
 * 실제 하드웨어 없이, 교육용 유닉스 커널의 핵심 자료구조를 사용자 프로그램 안에서 흉내 냅니다.
 *   Part A. 물리 페이지 할당기 (free list)                 - kalloc / kfree
 *   Part B. 2단계 페이지 테이블                             - walk / map_pages / translate
 *   Part C. 프로세스 테이블과 라운드 로빈 스케줄러          - proc_alloc / scheduler_pick
 *   Part D. sleep / wakeup (채널 기반 동기화)               - sleep_on / wakeup
 *   Part E. 시스템 콜 디스패치                              - syscall_dispatch / sys_sbrk
 *   Part F. 파이프 (원형 버퍼)                              - pipe_write / pipe_read
 *
 * 규칙
 *   - "START OF YOUR CODE" 와 "END OF YOUR CODE" 사이, 그리고 TODO 표시가 있는 함수만 고치세요.
 *   - 다른 함수의 시그니처를 바꾸지 마세요. main()의 자체 테스트가 모두 PASS 해야 합니다.
 *   - 컴파일: gcc -std=c11 -Wall -O0 -o mini_kernel mini_kernel.c
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ------------------------------------------------------------------ 공통 */

#define PGSIZE      4096
#define NPAGES      64            /* 시뮬레이션할 물리 페이지 수 */
#define NPROC       8
#define NSYSCALL    6
#define PIPESIZE    16

#define PGROUNDUP(a)   (((a) + PGSIZE - 1) & ~(uint32_t)(PGSIZE - 1))
#define PGROUNDDOWN(a) ((a) & ~(uint32_t)(PGSIZE - 1))

static int tests_run = 0, tests_failed = 0;
#define CHECK(cond, msg) do { tests_run++; if (!(cond)) { tests_failed++; printf("  FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)

static void panic(const char *msg) {
    fprintf(stderr, "panic: %s\n", msg);
    exit(1);
}

/* ------------------------------------------------------------------ Part A. 물리 페이지 할당기
 *
 * 물리 메모리는 phys_mem 배열 하나로 흉내 냅니다. 빈 페이지는 연결 리스트(free list)로 관리하며,
 * 리스트의 노드는 빈 페이지 자기 자신의 첫 부분에 저장합니다 (별도 메모리를 쓰지 않음).
 */

struct run {
    struct run *next;
};

static uint8_t phys_mem[NPAGES * PGSIZE] __attribute__((aligned(PGSIZE)));
static struct run *freelist = NULL;
static int nfree = 0;

static int page_index(void *pa) {
    uintptr_t off = (uintptr_t)pa - (uintptr_t)phys_mem;
    return (int)(off / PGSIZE);
}

/*
 * kfree: 페이지 pa를 free list 맨 앞에 돌려놓는다.
 *  - pa가 페이지 경계가 아니거나 phys_mem 범위 밖이면 panic("kfree").
 *  - 이미 해제된 페이지를 다시 해제하는 실수를 잡기 위해, 해제한 페이지는 0x01로 채운다 (junk fill).
 */
void kfree(void *pa) {
    /* ===================== START OF YOUR CODE ===================== */

    /* ====================== END OF YOUR CODE ====================== */
}

/*
 * kalloc: free list에서 페이지 하나를 떼어 돌려준다. 남은 페이지가 없으면 NULL.
 *  - 돌려주기 전에 페이지를 0x05로 채워, 초기화하지 않은 메모리를 쓰는 버그가 드러나게 한다.
 */
void *kalloc(void) {
    /* ===================== START OF YOUR CODE ===================== */
    return NULL;
    /* ====================== END OF YOUR CODE ====================== */
}

/* 부팅 때 한 번: 모든 페이지를 free list에 넣는다. (이미 구현됨) */
void kinit(void) {
    freelist = NULL;
    nfree = 0;
    for (int i = NPAGES - 1; i >= 0; i--) {
        kfree(phys_mem + (size_t)i * PGSIZE);
        nfree++;
    }
}

/* ------------------------------------------------------------------ Part B. 2단계 페이지 테이블
 *
 * 32비트 가상 주소를 [10비트 L1 인덱스 | 10비트 L0 인덱스 | 12비트 오프셋] 으로 나눕니다.
 * 페이지 테이블 엔트리(PTE)는 물리 페이지 번호(PPN)를 12비트 위에, 아래에 플래그를 둡니다.
 */

typedef uint32_t pte_t;
typedef pte_t *pagetable_t;          /* 1024개 엔트리 = 한 페이지 */

#define PTE_V  (1u << 0)             /* valid */
#define PTE_R  (1u << 1)
#define PTE_W  (1u << 2)
#define PTE_U  (1u << 3)

#define PX(level, va)   (((uint32_t)(va) >> (12 + 10 * (level))) & 0x3FF)
#define PA2PTE(pa)      ((((uint32_t)page_index(pa)) << 12))
#define PTE2PA(pte)     ((void *)(phys_mem + (size_t)((pte) >> 12) * PGSIZE))
#define PTE_FLAGS(pte)  ((pte) & 0xFFF)

/*
 * walk: 가상 주소 va에 해당하는 L0 PTE의 주소를 돌려준다.
 *  - L1 엔트리가 유효하지 않으면: alloc이 1일 때만 새 페이지(kalloc, 0으로 지움)를 L0 테이블로 만들어 연결하고,
 *    alloc이 0이거나 할당에 실패하면 NULL을 돌려준다.
 *  - L1 엔트리에는 PTE_V만 켠다 (권한 비트는 L0 엔트리에만).
 */
pte_t *walk(pagetable_t pt, uint32_t va, int alloc) {
    /* ===================== START OF YOUR CODE ===================== */
    return NULL;
    /* ====================== END OF YOUR CODE ====================== */
}

/*
 * map_pages: [va, va+size) 를 [pa, pa+size) 에 perm 권한으로 매핑한다. 성공 0, 실패 -1.
 *  - va와 size는 페이지 단위로 내림/올림해서 처리한다.
 *  - 이미 유효한 PTE를 다시 매핑하려 하면 panic("remap").
 */
int map_pages(pagetable_t pt, uint32_t va, uint32_t size, void *pa, uint32_t perm) {
    // TODO: walk()를 페이지마다 호출해 PTE를 채우세요
    return -1;
}

/* 가상 주소 → 실제(시뮬레이션) 주소. 매핑이 없거나 사용자 권한이 없으면 NULL. (이미 구현됨) */
void *translate(pagetable_t pt, uint32_t va) {
    pte_t *pte = walk(pt, va, 0);
    if (pte == NULL || !(*pte & PTE_V) || !(*pte & PTE_U))
        return NULL;
    return (uint8_t *)PTE2PA(*pte) + (va & (PGSIZE - 1));
}

/* ------------------------------------------------------------------ Part C. 프로세스와 스케줄러 */

enum procstate { UNUSED, RUNNABLE, RUNNING, SLEEPING, ZOMBIE };

struct proc {
    int pid;
    enum procstate state;
    pagetable_t pagetable;
    uint32_t sz;                 /* 사용자 메모리 크기 (바이트) */
    void *chan;                  /* SLEEPING이면 기다리는 채널 */
    int ticks;                   /* 지금까지 받은 타임 슬라이스 수 */
    char name[16];
};

static struct proc proc_table[NPROC];
static int next_pid = 1;
static int last_scheduled = -1;  /* 라운드 로빈: 마지막으로 고른 슬롯 */
static struct proc *current = NULL;

/*
 * proc_alloc: UNUSED 슬롯을 찾아 pid를 매기고, 빈 페이지 테이블(kalloc + 0으로 지움)을 만든 뒤
 * RUNNABLE로 바꿔 돌려준다. 슬롯이나 메모리가 없으면 NULL (이미 잡은 자원은 돌려놓는다).
 */
struct proc *proc_alloc(const char *name) {
    // TODO
    return NULL;
}

/*
 * scheduler_pick: 라운드 로빈으로 다음에 실행할 RUNNABLE 프로세스를 고른다.
 *  - last_scheduled 다음 슬롯부터 한 바퀴 돌며 처음 만나는 RUNNABLE을 고른다.
 *  - 고른 프로세스는 RUNNING, ticks += 1, current로 설정. 이전 current가 RUNNING이면 RUNNABLE로 되돌린다.
 *  - RUNNABLE이 하나도 없으면 NULL (current는 그대로).
 */
struct proc *scheduler_pick(void) {
    /* ===================== START OF YOUR CODE ===================== */
    return NULL;
    /* ====================== END OF YOUR CODE ====================== */
}

/* ------------------------------------------------------------------ Part D. sleep / wakeup */

/*
 * sleep_on: current 프로세스를 chan 위에서 재운다 (SLEEPING, chan 기록). current가 없으면 panic("sleep").
 * 실제 커널이라면 여기서 스케줄러로 넘어가지만, 시뮬레이터에서는 상태만 바꾼다.
 */
void sleep_on(void *chan) {
    // TODO: 구현하세요
}

/* wakeup: chan 위에서 자는 모든 프로세스를 RUNNABLE로 바꾸고, 깨운 수를 돌려준다. */
int wakeup(void *chan) {
    // TODO: 구현하세요
    return 0;
}

/* ------------------------------------------------------------------ Part E. 시스템 콜 */

static int sys_getpid(int64_t a0) {
    (void)a0;
    return current ? current->pid : -1;
}

/*
 * sys_sbrk(n): current의 사용자 메모리를 n바이트 늘린다 (n >= 0만 다룸). 이전 크기(sz)를 돌려준다.
 *  - 새로 필요한 페이지마다 kalloc → 0으로 지움 → map_pages(PTE_R|PTE_W|PTE_U).
 *  - 중간에 실패하면 -1 (이번에 늘린 페이지는 그대로 둬도 됨: 단순화).
 */
static int sys_sbrk(int64_t n) {
    // TODO
    return -1;
}

static int sys_sleep(int64_t chan) {
    sleep_on((void *)(intptr_t)chan);
    return 0;
}

static int sys_wakeup(int64_t chan) {
    return wakeup((void *)(intptr_t)chan);
}

typedef int (*syscall_fn)(int64_t);
static syscall_fn syscalls[NSYSCALL] = { NULL, sys_getpid, sys_sbrk, sys_sleep, sys_wakeup, NULL };

/*
 * syscall_dispatch: 번호 num의 시스템 콜을 인자 a0로 호출한다.
 * 번호가 범위 밖이거나 표에 NULL이면 "pid N: unknown sys call M"을 출력하고 -1.
 */
int syscall_dispatch(int num, int64_t a0) {
    /* ===================== START OF YOUR CODE ===================== */
    return -1;
    /* ====================== END OF YOUR CODE ====================== */
}

/* ------------------------------------------------------------------ Part F. 파이프 (원형 버퍼)
 *
 * nread, nwrite는 계속 증가하는 카운터이고, 실제 위치는 % PIPESIZE 로 구합니다.
 * 버퍼가 가득 찬 조건: nwrite == nread + PIPESIZE, 빈 조건: nread == nwrite.
 */

struct pipe {
    char data[PIPESIZE];
    unsigned int nread;
    unsigned int nwrite;
    int readopen, writeopen;
};

void pipe_init(struct pipe *p) {
    memset(p, 0, sizeof(*p));
    p->readopen = p->writeopen = 1;
}

/*
 * pipe_write: buf에서 최대 n바이트를 쓴다. 읽는 쪽이 닫혀 있으면 -1.
 * 버퍼가 가득 차면 (시뮬레이터라 기다리지 않고) 지금까지 쓴 바이트 수를 돌려준다.
 */
int pipe_write(struct pipe *p, const char *buf, int n) {
    // TODO
    return -1;
}

/*
 * pipe_read: 최대 n바이트를 buf로 읽는다. 비어 있고 쓰는 쪽이 닫혀 있으면 0(EOF),
 * 비어 있고 쓰는 쪽이 열려 있으면 -1 (원래는 잠들어야 함).
 */
int pipe_read(struct pipe *p, char *buf, int n) {
    // TODO
    return -1;
}

/* ------------------------------------------------------------------ 자체 테스트 (고치지 마세요) */

static void test_kalloc(void) {
    printf("[A] kalloc/kfree\n");
    kinit();
    void *a = kalloc(), *b = kalloc();
    CHECK(a != NULL && b != NULL && a != b, "두 페이지는 서로 달라야 함");
    CHECK(((uintptr_t)a % PGSIZE) == 0, "페이지 경계");
    CHECK(((uint8_t *)a)[100] == 0x05, "kalloc은 0x05로 채움");
    kfree(a);
    CHECK(kalloc() == a, "LIFO: 방금 해제한 페이지가 다시 나옴");
    int cnt = 0;
    while (kalloc()) cnt++;
    CHECK(cnt == NPAGES - 2, "남은 페이지 수");
}

static void test_pagetable(void) {
    printf("[B] page table\n");
    kinit();
    pagetable_t pt = kalloc();
    memset(pt, 0, PGSIZE);
    void *pa = kalloc();
    CHECK(map_pages(pt, 0x00400000, PGSIZE, pa, PTE_R | PTE_W | PTE_U) == 0, "map 성공");
    CHECK(translate(pt, 0x00400010) == (uint8_t *)pa + 0x10, "오프셋 유지");
    CHECK(translate(pt, 0x00401000) == NULL, "매핑 안 된 페이지");
    CHECK(walk(pt, 0x80000000, 0) == NULL, "alloc=0이면 새 L0 테이블을 만들지 않음");
}

static void test_sched(void) {
    printf("[C,D] scheduler + sleep/wakeup\n");
    kinit();
    memset(proc_table, 0, sizeof(proc_table));
    last_scheduled = -1;
    current = NULL;
    struct proc *p1 = proc_alloc("init"), *p2 = proc_alloc("sh"), *p3 = proc_alloc("ls");
    CHECK(p1 && p2 && p3 && p1->pid != p2->pid, "pid는 서로 다름");
    CHECK(scheduler_pick() == p1 && scheduler_pick() == p2 && scheduler_pick() == p3, "라운드 로빈 순서");
    CHECK(scheduler_pick() == p1, "한 바퀴 돌아 처음으로");
    int chan = 42;
    sleep_on(&chan);
    CHECK(p1->state == SLEEPING, "current가 잠듦");
    CHECK(scheduler_pick() == p2 && scheduler_pick() == p3 && scheduler_pick() == p2, "자는 프로세스는 건너뜀");
    CHECK(wakeup(&chan) == 1 && p1->state == RUNNABLE, "깨우기");
}

static void test_syscall_pipe(void) {
    printf("[E,F] syscall + pipe\n");
    CHECK(syscall_dispatch(1, 0) == current->pid, "getpid");
    uint32_t old = current->sz;
    CHECK(syscall_dispatch(2, 5000) == (int)old && current->sz == old + 5000, "sbrk");
    CHECK(translate(current->pagetable, old + 4999) != NULL, "늘린 메모리는 매핑됨");
    CHECK(syscall_dispatch(9, 0) == -1, "없는 시스템 콜");
    struct pipe p;
    pipe_init(&p);
    char out[32];
    CHECK(pipe_write(&p, "hello, pipe! 123456", 19) == PIPESIZE, "가득 차면 쓴 만큼만");
    CHECK(pipe_read(&p, out, 5) == 5 && memcmp(out, "hello", 5) == 0, "읽기");
    CHECK(pipe_write(&p, "XYZ", 3) == 3, "빈 자리만큼 다시 쓰기 (원형)");
    p.writeopen = 0;
    int got = pipe_read(&p, out, 32);
    CHECK(got == PIPESIZE - 5 + 3, "남은 것 모두 읽기");
    CHECK(pipe_read(&p, out, 1) == 0, "EOF");
}

int main(void) {
    test_kalloc();
    test_pagetable();
    test_sched();
    test_syscall_pipe();
    printf("%d/%d tests passed\n", tests_run - tests_failed, tests_run);
    return tests_failed != 0;
}
