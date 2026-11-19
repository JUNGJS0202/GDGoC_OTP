# 자료구조 실습: 단일 연결 리스트 (완성 코드)
# 이 코드를 읽고 각 메서드가 어떻게 동작하는지 설명할 수 있어야 합니다.


class Node:
    def __init__(self, value, next=None):
        self.value = value
        self.next = next


class LinkedList:
    def __init__(self, items=()):
        self.head = None
        self.size = 0
        for it in items:
            self.append(it)

    def append(self, value):
        node = Node(value)
        if self.head is None:
            self.head = node
        else:
            cur = self.head
            while cur.next is not None:
                cur = cur.next
            cur.next = node
        self.size += 1

    def to_list(self):
        out, cur = [], self.head
        while cur:
            out.append(cur.value)
            cur = cur.next
        return out

    def reverse(self):
        """제자리(in-place)에서 리스트를 뒤집는다. O(n) 시간, O(1) 공간."""
        prev, cur = None, self.head
        while cur:
            nxt = cur.next
            cur.next = prev
            prev = cur
            cur = nxt
        self.head = prev

    def middle(self):
        """느린/빠른 포인터로 가운데 노드의 값을 찾는다. 짝수 개면 뒤쪽 가운데."""
        slow = fast = self.head
        while fast and fast.next:
            slow = slow.next
            fast = fast.next.next
        return slow.value if slow else None

    def has_cycle(self):
        """플로이드의 토끼와 거북이 알고리즘으로 순환 여부를 판단한다."""
        slow = fast = self.head
        while fast and fast.next:
            slow = slow.next
            fast = fast.next.next
            if slow is fast:
                return True
        return False

    def remove(self, value):
        """처음 나오는 value를 삭제한다. 삭제했으면 True."""
        dummy = Node(None, self.head)
        prev = dummy
        while prev.next:
            if prev.next.value == value:
                prev.next = prev.next.next
                self.head = dummy.next
                self.size -= 1
                return True
            prev = prev.next
        return False


if __name__ == "__main__":
    ll = LinkedList([1, 2, 3, 4, 5])
    ll.reverse()
    print(ll.to_list(), ll.middle(), ll.has_cycle())
    ll.remove(3)
    print(ll.to_list())
