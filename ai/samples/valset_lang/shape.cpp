#include <cmath>
#include <iostream>
#include <memory>
#include <vector>

class Shape {
public:
    virtual ~Shape() = default;
    virtual double area() const = 0;
    virtual double perimeter() const = 0;
};

class Circle : public Shape {
    double r_;
public:
    explicit Circle(double r) : r_(r) {}
    double area() const override {
        // TODO: 구현하세요 (M_PI 사용)
        return 0;
    }
    double perimeter() const override { return 2 * M_PI * r_; }
};

class Rectangle : public Shape {
    double w_, h_;
public:
    Rectangle(double w, double h) : w_(w), h_(h) {}
    double area() const override { return w_ * h_; }
    double perimeter() const override {
        // TODO: 구현하세요
        return 0;
    }
};

// 모든 도형의 넓이 합. 템플릿이 아니라 다형성(가상 함수)으로 호출합니다.
// TODO: 구현하세요
double total_area(const std::vector<std::unique_ptr<Shape>>& shapes) {
    return 0;
}

int main() {
    std::vector<std::unique_ptr<Shape>> v;
    v.push_back(std::make_unique<Circle>(1.0));
    v.push_back(std::make_unique<Rectangle>(2.0, 3.0));
    std::cout << total_area(v) << "\n";
}
