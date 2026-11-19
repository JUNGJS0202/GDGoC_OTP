"""
과제 7: 경사 하강법으로 선형 회귀 학습하기 (NumPy)

y = X w + b 모델을 평균제곱오차(MSE)로 학습합니다. TODO를 채우세요.
"""
import numpy as np


def standardize(X):
    # TODO: 각 열(특성)을 평균 0, 표준편차 1로 정규화하고 (X_std, mean, std)를 반환하세요.
    #       표준편차가 0인 열은 1로 나누도록 처리하세요.
    ...


def predict(X, w, b):
    # TODO: 예측값을 계산하세요. X: (N, D), w: (D,), b: 스칼라 -> (N,)
    ...


def mse_loss(y_pred, y):
    # TODO: 평균제곱오차를 계산하세요.
    ...


def gradients(X, y, w, b):
    # TODO: MSE를 w와 b로 미분한 기울기 (dw, db)를 계산하세요.
    #   dL/dw = (2/N) X^T (Xw + b - y),  dL/db = (2/N) sum(Xw + b - y)
    ...


def fit(X, y, lr=0.1, epochs=200, tol=1e-8):
    w = np.zeros(X.shape[1])
    b = 0.0
    prev = np.inf
    for ep in range(epochs):
        # TODO: 기울기를 구해 w, b를 갱신하고 손실을 계산하세요.
        #       손실 감소량이 tol보다 작아지면 조기 종료하세요.
        pass
    return w, b


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    X = rng.uniform(0, 100, size=(200, 3))
    y = X @ np.array([0.5, -2.0, 1.0]) + 3 + rng.normal(0, 1, 200)
    Xs, mu, sd = standardize(X)
    w, b = fit(Xs, y)
    print("w:", w, "b:", b, "loss:", mse_loss(predict(Xs, w, b), y))
