type Token = { kind: "num"; value: number } | { kind: "op"; value: "+" | "-" | "*" | "/" } | { kind: "paren"; value: "(" | ")" };

const OPS = new Set(["+", "-", "*", "/"]);

/** "3 + 4*2" 같은 식을 토큰 배열로 나눈다. 공백은 건너뛰고, 숫자는 여러 자리일 수 있다. */
export function tokenize(src: string): Token[] {
  // TODO: 한 글자씩 보면서 숫자/연산자/괄호를 구분하세요
  return [];
}

/** 연산자 우선순위: * / 가 + - 보다 높다. */
export const precedence = (op: string): number => (op === "*" || op === "/" ? 2 : 1);

/**
 * 토큰을 후위 표기(RPN)로 바꾼다 (shunting-yard).
 * YOUR CODE HERE
 */
export function toRPN(tokens: Token[]): Token[] {
  return [];
}

/** 후위 표기를 스택으로 계산한다. */
export function evalRPN(rpn: Token[]): number {
  const st: number[] = [];
  for (const t of rpn) {
    if (t.kind === "num") st.push(t.value);
    else if (t.kind === "op") {
      const b = st.pop()!, a = st.pop()!;
      st.push(t.value === "+" ? a + b : t.value === "-" ? a - b : t.value === "*" ? a * b : a / b);
    }
  }
  return st[0];
}

console.log(evalRPN(toRPN(tokenize("3 + 4 * (2 - 1)"))), OPS.size);
