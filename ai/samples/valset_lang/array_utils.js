'use strict';

/** 배열을 size 크기의 조각으로 나눈다. chunk([1,2,3,4,5], 2) -> [[1,2],[3,4],[5]] */
const chunk = (arr, size) => {
  // TODO
};

/** 중첩 배열을 한 단계만 편다. */
const flattenOnce = (arr) => arr.reduce((acc, x) => acc.concat(x), []);

/**
 * 마지막 호출 후 ms 동안 다시 호출되지 않을 때만 fn을 실행하는 함수를 돌려준다.
 * setTimeout / clearTimeout 을 쓰세요.
 */
function debounce(fn, ms) {
  /* YOUR CODE HERE */
}

/** 두 배열에 모두 있는 값 (중복 없이, 첫 배열 순서). Set을 쓰세요. */
function intersection(a, b) {
  // TODO: 구현하세요
  return [];
}

module.exports = { chunk, flattenOnce, debounce, intersection };
