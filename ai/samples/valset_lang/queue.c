#include <stdbool.h>
#include <stdio.h>

#define CAP 8

typedef struct {
    int items[CAP];
    int head;   /* 다음에 꺼낼 위치 */
    int count;
} Queue;

void q_init(Queue *q) {
    q->head = 0;
    q->count = 0;
}

/* 원형 큐: 꼬리 위치는 (head + count) % CAP */
bool q_push(Queue *q, int x) {
    if (q->count == CAP) return false;
    q->items[(q->head + q->count) % CAP] = x;
    q->count++;
    return true;
}

bool q_pop(Queue *q, int *out) {
    if (q->count == 0) return false;
    *out = q->items[q->head];
    q->head = (q->head + 1) % CAP;
    q->count--;
    return true;
}

int main(void) {
    Queue q;
    q_init(&q);
    for (int i = 0; i < 10; i++) {
        if (!q_push(&q, i)) printf("full at %d\n", i);
    }
    int x;
    while (q_pop(&q, &x)) printf("%d ", x);
    printf("\n");
    return 0;
}
