"""
과제 3: 텍스트 통계

함수 본문의 `pass`를 지우고 구현하세요. 표준 라이브러리만 사용할 수 있습니다.
"""
import heapq
import re
from collections import Counter


def tokenize(text):
    """소문자로 바꾸고 영문/숫자 단어만 뽑아 리스트로 돌려준다. (이미 구현됨)"""
    return re.findall(r"[a-z0-9']+", text.lower())


def word_freq(words):
    """TODO: 단어 -> 등장 횟수 딕셔너리를 만드세요. Counter를 써도 됩니다."""
    pass


def top_k(freq, k):
    """
    TODO: 가장 많이 나온 단어 k개를 (단어, 횟수) 리스트로, 횟수 내림차순으로 반환하세요.
    횟수가 같으면 단어 사전순. 전체 정렬 대신 heapq를 사용해 O(n log k)로 만들어 보세요.
    """
    pass


def ngrams(words, n):
    """TODO: 연속된 n개 단어의 튜플 리스트를 반환하세요. 예) n=2: [('a','b'), ('b','c')]"""
    pass


def is_palindrome(s):
    """TODO: 영문자와 숫자만 보고(대소문자 무시) 회문인지 판단하세요. 두 포인터를 사용하세요."""
    pass


if __name__ == "__main__":
    text = "The cat and the hat. The cat sat."
    w = tokenize(text)
    f = word_freq(w)
    print(top_k(f, 2))
    print(ngrams(w, 2)[:3])
    print(is_palindrome("A man, a plan, a canal: Panama"))
