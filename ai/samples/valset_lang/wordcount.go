package main

import (
	"fmt"
	"sort"
	"strings"
	"unicode"
)

// Normalize 는 소문자로 바꾸고 글자·숫자가 아닌 문자를 공백으로 바꾼다. (이미 구현됨)
func Normalize(s string) string {
	return strings.Map(func(r rune) rune {
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			return unicode.ToLower(r)
		}
		return ' '
	}, s)
}

// CountWords 는 단어별 등장 횟수를 센다. strings.Fields 를 쓰세요.
func CountWords(s string) map[string]int {
	// TODO
	return nil
}

type WordCount struct {
	Word  string
	Count int
}

// TopN 은 횟수 내림차순(같으면 단어 오름차순)으로 n개를 돌려준다.
func TopN(counts map[string]int, n int) []WordCount {
	panic("not implemented")
}

func main() {
	c := CountWords(Normalize("The cat and the hat. The END!"))
	fmt.Println(TopN(c, 2))
	_ = sort.Strings
}
