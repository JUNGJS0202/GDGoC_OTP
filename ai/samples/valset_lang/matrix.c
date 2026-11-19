#include <stdio.h>
#include <stdlib.h>

#define N 3

void print_matrix(const double m[N][N]) {
    for (int i = 0; i < N; i++) {
        for (int j = 0; j < N; j++) printf("%6.2f ", m[i][j]);
        printf("\n");
    }
}

/* TODO: out = a x b (N x N 행렬 곱). out은 0으로 초기화된 상태가 아닐 수 있습니다. */
void mat_mul(const double a[N][N], const double b[N][N], double out[N][N]) {
}

/* TODO: m을 제자리에서 전치하세요 (대각선 위아래를 맞바꿈). */
void transpose(double m[N][N]) {
}

/* 대각합. 이미 구현됨 */
double trace(const double m[N][N]) {
    double t = 0;
    for (int i = 0; i < N; i++) t += m[i][i];
    return t;
}

int main(void) {
    double a[N][N] = {{1, 2, 3}, {4, 5, 6}, {7, 8, 9}};
    double i3[N][N] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
    double out[N][N];
    mat_mul(a, i3, out);
    transpose(out);
    print_matrix(out);
    printf("trace = %.1f\n", trace(out));
    return 0;
}
