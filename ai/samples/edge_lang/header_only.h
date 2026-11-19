#ifndef LIST_H
#define LIST_H

#include <stddef.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

/* 새 노드를 맨 앞에 붙이고 새 머리를 돌려준다 */
Node *list_push(Node *head, int value);
size_t list_len(const Node *head);
void list_free(Node *head);

#endif
