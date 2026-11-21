package main

import "fmt"

// merge 는 정렬된 두 슬라이스를 합쳐 새 정렬 슬라이스를 만든다.
func merge(a, b []int) []int {
	out := make([]int, 0, len(a)+len(b))
	i, j := 0, 0
	for i < len(a) && j < len(b) {
		if a[i] <= b[j] { // <= 이라 같은 값은 왼쪽이 먼저: 안정 정렬
			out = append(out, a[i])
			i++
		} else {
			out = append(out, b[j])
			j++
		}
	}
	out = append(out, a[i:]...)
	return append(out, b[j:]...)
}

// MergeSort 는 절반으로 나눠 각각 정렬한 뒤 합친다. O(n log n)
func MergeSort(xs []int) []int {
	if len(xs) <= 1 {
		return xs
	}
	mid := len(xs) / 2
	return merge(MergeSort(xs[:mid]), MergeSort(xs[mid:]))
}

// CountInversions 는 병합하면서 i<j, xs[i]>xs[j] 쌍의 수를 센다.
func CountInversions(xs []int) ([]int, int) {
	if len(xs) <= 1 {
		return xs, 0
	}
	mid := len(xs) / 2
	l, a := CountInversions(xs[:mid])
	r, b := CountInversions(xs[mid:])
	out := make([]int, 0, len(xs))
	inv, i, j := a+b, 0, 0
	for i < len(l) && j < len(r) {
		if l[i] <= r[j] {
			out = append(out, l[i])
			i++
		} else {
			out = append(out, r[j])
			inv += len(l) - i // l[i:] 전부가 r[j]보다 크다
			j++
		}
	}
	out = append(append(out, l[i:]...), r[j:]...)
	return out, inv
}

func main() {
	s, n := CountInversions([]int{3, 1, 2, 5, 4})
	fmt.Println(MergeSort([]int{5, 2, 8, 1}), s, n)
}
