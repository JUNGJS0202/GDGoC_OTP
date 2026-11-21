use std::collections::HashMap;

/// 평균. 비어 있으면 None. (이미 구현됨)
pub fn mean(xs: &[f64]) -> Option<f64> {
    if xs.is_empty() {
        return None;
    }
    Some(xs.iter().sum::<f64>() / xs.len() as f64)
}

/// 중앙값. 정렬된 복사본을 만들어 쓰세요 (f64는 Ord가 아니라 partial_cmp 사용).
pub fn median(xs: &[f64]) -> Option<f64> {
    // TODO: 구현하세요
    None
}

/// 각 값의 등장 횟수
pub fn frequencies(xs: &[i32]) -> HashMap<i32, usize> {
    // TODO
    HashMap::new()
}

fn main() {
    let v = [3.0, 1.0, 4.0, 1.5];
    println!("{:?} {:?} {:?}", mean(&v), median(&v), frequencies(&[1, 2, 2]));
}
