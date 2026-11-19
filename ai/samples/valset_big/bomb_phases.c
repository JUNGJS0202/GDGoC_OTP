/*
 * 시스템 프로그래밍 과제 3: 소스로 만드는 "폭탄" (defuse kit)
 *
 * 유명한 리버스 엔지니어링 실습은 컴파일된 폭탄을 디버거로 풀지만, 이번 과제는 거꾸로 합니다.
 * 각 단계(phase)의 "해제 조건"을 아래 명세대로 직접 구현하세요. 채점기는 정답 입력과 오답 입력을
 * 넣어 보고, 정답에는 해제(1), 오답에는 폭발(0)을 돌려주는지 확인합니다.
 *
 *   phase_1  문자열 비교          : 비밀 문장과 같은가
 *   phase_2  수열                 : 여섯 수가 점화식을 따르는가
 *   phase_3  switch (점프 테이블) : 첫 수가 고른 경우의 값과 둘째 수가 같은가
 *   phase_4  재귀                 : func4(n) 의 결과가 목표값인가
 *   phase_5  비트·배열 암호        : 문자마다 하위 4비트로 표를 찾아 만든 단어가 목표 단어인가
 *   phase_6  연결 리스트 정렬      : 노드 순서를 입력대로 바꾸면 값이 내림차순인가
 *   secret   이진 탐색 트리       : 트리에서 값을 찾아가는 경로 번호
 *
 * 규칙: phase 함수는 해제면 1, 폭발이면 0을 돌려줍니다. explode_bomb()을 직접 부르지 말고 0을 돌려주세요.
 * 입력 파싱 함수(read_six_numbers, string_length, strings_not_equal)도 직접 구현합니다 (표준 함수 strlen,
 * strcmp, sscanf 금지 — 포인터 연습).
 */
#include <stdio.h>
#include <stdlib.h>

static const char *SECRET_SENTENCE = "Border relations with Canada have never been better.";

/* ------------------------------------------------------------------ 문자열 도우미 */

/* NUL 전까지의 글자 수. YOUR CODE HERE */
int string_length(const char *s) {
    return 0;
}

/* 두 문자열이 다르면 1, 같으면 0. 길이부터 비교한 뒤 한 글자씩. YOUR CODE HERE */
int strings_not_equal(const char *a, const char *b) {
    return 1;
}

/* 공백인지 (스페이스, 탭, 줄바꿈). 이미 구현됨 */
static int is_space(char c) {
    return c == ' ' || c == '\t' || c == '\n';
}

/*
 * 문자열에서 부호 있는 정수 하나를 읽는다. 앞 공백은 건너뛰고, 읽은 뒤 위치를 *end에 둔다.
 * 숫자가 없으면 0을 돌려주고 *end = s. 이미 구현됨
 */
static long parse_long(const char *s, const char **end) {
    const char *p = s;
    while (is_space(*p)) p++;
    int neg = 0;
    if (*p == '-' || *p == '+') neg = (*p++ == '-');
    if (*p < '0' || *p > '9') { *end = s; return 0; }
    long v = 0;
    while (*p >= '0' && *p <= '9') v = v * 10 + (*p++ - '0');
    *end = p;
    return neg ? -v : v;
}

/*
 * read_six_numbers: 입력에서 정수 여섯 개를 out[0..5]에 읽는다. 여섯 개를 다 읽으면 1, 모자라면 0.
 * parse_long()을 반복해서 쓰세요.
 */
int read_six_numbers(const char *input, int out[6]) {
    // TODO: 구현하세요
    return 0;
}

/* ------------------------------------------------------------------ phase 1 ~ 3 */

/* phase_1: 입력이 SECRET_SENTENCE와 정확히 같으면 해제. */
int phase_1(const char *input) {
    // TODO
    return 0;
}

/*
 * phase_2: 여섯 수 a0..a5 가 a0 == 1 이고 a[i] == a[i-1] * 2 (i = 1..5) 이면 해제.
 * 숫자가 여섯 개가 아니면 폭발.
 */
int phase_2(const char *input) {
    // TODO
    return 0;
}

/*
 * phase_3: "x y" 두 수. x는 0..7, 아래 표의 x번째 값과 y가 같으면 해제. 범위 밖이면 폭발.
 *   x : 0    1    2    3    4    5    6    7
 *   y : 207  311  707  256  389  206  682  327
 * switch 문으로 구현하세요 (컴파일러가 점프 테이블로 바꾸는 형태). 배열 조회 금지.
 */
int phase_3(const char *input) {
    /* START OF YOUR CODE */

    /* END OF YOUR CODE */
    return 0;
}

/* ------------------------------------------------------------------ phase 4: 재귀 */

/*
 * func4(target, lo, hi): [lo, hi] 에서 target을 이진 탐색하며 돌려주는 값이 경로를 기록한다.
 *   mid = lo + (hi - lo) / 2
 *   mid >  target : 2 * func4(target, lo, mid - 1)
 *   mid <  target : 2 * func4(target, mid + 1, hi) + 1
 *   mid == target : 0
 */
int func4(int target, int lo, int hi) {
    // TODO: 위 점화식 그대로 재귀로
    return -1;
}

/* phase_4: "n k" 두 수. 0 <= n <= 14 이고 func4(n, 0, 14) == k, 그리고 k == 0 이면 해제. */
int phase_4(const char *input) {
    // TODO
    return 0;
}

/* ------------------------------------------------------------------ phase 5: 비트 마스크와 표 */

static const char CIPHER_TABLE[16] = { 'm','a','d','u','i','e','r','s','n','f','o','t','v','b','y','l' };
static const char *TARGET_WORD = "flyers";

/*
 * phase_5: 입력은 정확히 여섯 글자. 각 글자 c 에 대해 CIPHER_TABLE[c & 0xF] 를 모아 만든 단어가
 * TARGET_WORD 와 같으면 해제. 길이가 6이 아니면 폭발.
 */
int phase_5(const char *input) {
    /* ===== START OF YOUR CODE ===== */
    return 0;
    /* ===== END OF YOUR CODE ===== */
}

/* ------------------------------------------------------------------ phase 6: 연결 리스트 */

struct node {
    int value;
    int id;              /* 1..6 */
    struct node *next;
};

static struct node n6 = { 432, 6, NULL };
static struct node n5 = { 477, 5, &n6 };
static struct node n4 = { 691, 4, &n5 };
static struct node n3 = { 924, 3, &n4 };
static struct node n2 = { 168, 2, &n3 };
static struct node n1 = { 332, 1, &n2 };

/* id(1..6)로 노드를 찾는다. 이미 구현됨 */
static struct node *node_by_id(int id) {
    for (struct node *p = &n1; p; p = p->next)
        if (p->id == id) return p;
    return NULL;
}

/*
 * phase_6: 여섯 수는 1..6 의 순열이어야 한다 (중복·범위 밖이면 폭발).
 *  1) 각 수 x 를 7 - x 로 바꾼다.
 *  2) 바뀐 순서대로 노드를 이어 새 리스트를 만든다 (마지막 노드의 next = NULL).
 *  3) 새 리스트의 value 가 내림차순이면 해제.
 * 주의: 전역 노드들의 next를 바꾸므로, 검사가 끝나면 원래 순서(1→2→…→6)로 되돌려 놓으세요.
 */
int phase_6(const char *input) {
    // TODO: 구현하세요
    return 0;
}

/* ------------------------------------------------------------------ secret phase: BST */

struct tree {
    int value;
    struct tree *left, *right;
};

static struct tree t_1 = { 1, NULL, NULL }, t_7 = { 7, NULL, NULL }, t_20 = { 20, NULL, NULL }, t_35 = { 35, NULL, NULL };
static struct tree t_6 = { 6, &t_1, &t_7 }, t_22 = { 22, &t_20, &t_35 };
static struct tree t_8 = { 8, &t_6, &t_22 };

/*
 * fun7(t, v): 루트에서 v를 찾아가는 경로를 숫자로 만든다.
 *   t == NULL   : -1
 *   v <  t->value: 2 * fun7(t->left, v)
 *   v >  t->value: 2 * fun7(t->right, v) + 1
 *   v == t->value: 0
 * secret_phase: 한 수 v (1..1001) 를 읽어 fun7(&t_8, v) == 2 이면 해제.
 */
int fun7(struct tree *t, int v) {
    // TODO
    return -1;
}

int secret_phase(const char *input) {
    // TODO
    return 0;
}

/* ------------------------------------------------------------------ 채점기 (고치지 마세요) */

struct trial { const char *name; int (*fn)(const char *); const char *input; int expect; };

int main(void) {
    struct trial t[] = {
        { "phase_1", phase_1, "Border relations with Canada have never been better.", 1 },
        { "phase_1", phase_1, "Border relations with Canada have never been better", 0 },
        { "phase_2", phase_2, "1 2 4 8 16 32", 1 },
        { "phase_2", phase_2, "1 2 4 8 16", 0 },
        { "phase_3", phase_3, "2 707", 1 },
        { "phase_3", phase_3, "8 1", 0 },
        { "phase_4", phase_4, "7 0", 1 },
        { "phase_4", phase_4, "5 0", 0 },
        { "phase_5", phase_5, "ionefg", 1 },
        { "phase_5", phase_5, "flyers", 0 },
        { "phase_6", phase_6, "4 3 2 1 6 5", 1 },
        { "phase_6", phase_6, "1 2 3 4 5 5", 0 },
        { "secret", secret_phase, "7", 1 },
        { "secret", secret_phase, "20", 0 },
    };
    int n = sizeof(t) / sizeof(t[0]), ok = 0;
    for (int i = 0; i < n; i++) {
        int got = t[i].fn(t[i].input);
        printf("%-8s %-58s -> %s\n", t[i].name, t[i].input, got == t[i].expect ? "ok" : "WRONG");
        ok += got == t[i].expect;
    }
    printf("%d/%d\n", ok, n);
    return ok != n;
}
