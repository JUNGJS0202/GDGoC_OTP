/// Vec 기반 스택. push / pop / peek / len 을 구현하세요.
#[derive(Debug, Default)]
pub struct Stack<T> {
    items: Vec<T>,
}

impl<T> Stack<T> {
    pub fn new() -> Self {
        Stack { items: Vec::new() }
    }

    pub fn push(&mut self, x: T) {
        todo!()
    }

    /// 비어 있으면 None
    pub fn pop(&mut self) -> Option<T> {
        todo!()
    }

    /// 꺼내지 않고 맨 위를 빌려준다
    pub fn peek(&self) -> Option<&T> {
        todo!()
    }

    pub fn is_empty(&self) -> bool {
        self.items.is_empty()
    }
}

/// 괄호 짝 검사: 스택을 써서 (), [], {} 가 올바르게 닫히는지 본다.
pub fn balanced(s: &str) -> bool {
    unimplemented!("괄호 검사")
}

fn main() {
    let mut s = Stack::new();
    s.push(1);
    s.push(2);
    println!("{:?} {:?} {}", s.pop(), s.peek(), balanced("([]{})"));
}
