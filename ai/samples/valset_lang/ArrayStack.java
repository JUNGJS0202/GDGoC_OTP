import java.util.Arrays;

/**
 * 배열 기반 스택 과제.
 * push, pop, peek를 구현하세요. 배열이 가득 차면 크기를 두 배로 늘립니다.
 */
public class ArrayStack<T> {
    private Object[] data;
    private int size;

    public ArrayStack(int capacity) {
        data = new Object[Math.max(1, capacity)];
        size = 0;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public int size() {
        return size;
    }

    private void grow() {
        data = Arrays.copyOf(data, data.length * 2);
    }

    /** 맨 위에 x를 넣는다. 가득 차 있으면 grow()를 먼저 호출한다. */
    public void push(T x) {
        throw new UnsupportedOperationException("TODO");
    }

    /** 맨 위 원소를 꺼내 돌려준다. 비어 있으면 IllegalStateException. */
    @SuppressWarnings("unchecked")
    public T pop() {
        throw new UnsupportedOperationException("TODO");
    }

    /** 맨 위 원소를 꺼내지 않고 돌려준다. */
    @SuppressWarnings("unchecked")
    public T peek() {
        throw new UnsupportedOperationException("TODO");
    }

    public static void main(String[] args) {
        ArrayStack<Integer> s = new ArrayStack<>(2);
        for (int i = 0; i < 5; i++) s.push(i);
        System.out.println(s.pop() + " " + s.peek() + " " + s.size());
    }
}
