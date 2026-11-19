use std::collections::HashMap;

/// 메모이제이션 피보나치: 이미 계산한 값은 HashMap에서 꺼낸다.
fn fib_memo(n: u64, memo: &mut HashMap<u64, u64>) -> u64 {
    if n <= 1 {
        return n;
    }
    if let Some(&v) = memo.get(&n) {
        return v;
    }
    let v = fib_memo(n - 1, memo) + fib_memo(n - 2, memo);
    memo.insert(n, v);
    v
}

/// 반복으로 푸는 버전: 앞의 두 값만 들고 간다. O(n) 시간, O(1) 공간.
fn fib_iter(n: u64) -> u64 {
    let (mut a, mut b) = (0u64, 1u64);
    for _ in 0..n {
        let t = a + b;
        a = b;
        b = t;
    }
    a
}

struct Fib {
    a: u64,
    b: u64,
}

/// Iterator 구현: next()가 호출될 때마다 다음 피보나치 수
impl Iterator for Fib {
    type Item = u64;
    fn next(&mut self) -> Option<u64> {
        let r = self.a;
        self.a = self.b;
        self.b += r;
        Some(r)
    }
}

fn main() {
    let mut memo = HashMap::new();
    let first: Vec<u64> = Fib { a: 0, b: 1 }.take(10).collect();
    println!("{} {} {:?}", fib_memo(50, &mut memo), fib_iter(50), first);
}
