public class BinarySearch {
    /** 정렬된 배열에서 target의 위치를 찾는다. 없으면 -1. */
    public static int search(int[] a, int target) {
        int lo = 0, hi = a.length - 1;
        while (lo <= hi) {
            int mid = lo + (hi - lo) / 2;   // (lo + hi) / 2 는 오버플로가 날 수 있다
            if (a[mid] == target) return mid;
            if (a[mid] < target) lo = mid + 1;
            else hi = mid - 1;
        }
        return -1;
    }

    /** target 이상인 첫 위치 (lower bound). */
    public static int lowerBound(int[] a, int target) {
        int lo = 0, hi = a.length;
        while (lo < hi) {
            int mid = (lo + hi) >>> 1;
            if (a[mid] < target) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    /** 삽입 정렬: 앞부분을 정렬된 상태로 유지하며 하나씩 끼워 넣는다. */
    public static void insertionSort(int[] a) {
        for (int i = 1; i < a.length; i++) {
            int key = a[i];
            int j = i - 1;
            while (j >= 0 && a[j] > key) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = key;
        }
    }

    public static void main(String[] args) {
        int[] a = {5, 2, 9, 1, 7};
        insertionSort(a);
        System.out.println(search(a, 7) + " " + lowerBound(a, 6));
    }
}
