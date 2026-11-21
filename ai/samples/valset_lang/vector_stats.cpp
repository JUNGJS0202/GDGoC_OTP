#include <algorithm>
#include <iostream>
#include <map>
#include <stdexcept>
#include <vector>

namespace stats {

// 평균. 빈 벡터면 std::invalid_argument를 던진다. (이미 구현됨)
double mean(const std::vector<double>& v) {
    if (v.empty()) throw std::invalid_argument("empty");
    double s = 0;
    for (double x : v) s += x;
    return s / v.size();
}

// 중앙값: 정렬한 복사본에서 가운데 값. 짝수 개면 가운데 두 값의 평균.
double median(std::vector<double> v) {
    throw std::logic_error("not implemented");
}

// 최빈값: 가장 많이 나온 값. 동률이면 더 작은 값.
int mode(const std::vector<int>& v) {
    throw std::logic_error("not implemented");
}

// 표본 분산 (n - 1로 나눔). mean()을 쓰세요.
double variance(const std::vector<double>& v) {
    // TODO
    return 0.0;
}

}  // namespace stats

int main() {
    std::vector<double> v{3, 1, 4, 1, 5, 9};
    std::cout << stats::mean(v) << " " << stats::median(v) << " " << stats::variance(v) << "\n";
    std::cout << stats::mode({1, 2, 2, 3, 3}) << "\n";
    return 0;
}
