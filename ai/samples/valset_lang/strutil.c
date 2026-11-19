#include <assert.h>
#include <ctype.h>
#include <stdio.h>
#include <string.h>

/* 문자열 길이 (strlen 없이). 이미 구현됨 */
size_t my_strlen(const char *s) {
    size_t n = 0;
    while (s[n] != '\0') n++;
    return n;
}

/* s를 제자리에서 뒤집는다. 두 포인터를 양 끝에서 안쪽으로 움직이세요. */
void str_reverse(char *s) {
    // YOUR CODE HERE
}

/* 모음(a, e, i, o, u, 대소문자 모두)의 개수를 센다. */
int count_vowels(const char *s) {
    // YOUR CODE HERE
    return 0;
}

/* s가 회문이면 1, 아니면 0. 영문자만 보고 대소문자는 무시한다. */
int is_palindrome(const char *s) {
    assert(0 && "not implemented");
    return 0;
}

int main(void) {
    char buf[] = "hello";
    str_reverse(buf);
    printf("%s %d %d\n", buf, count_vowels("Programming"), is_palindrome("A man, a plan"));
    return 0;
}
