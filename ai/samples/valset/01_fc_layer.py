"""
과제 1: NumPy로 2층 신경망(FC Layer) 구현하기

MNIST와 비슷한 장난감 데이터로 2층 완전연결 신경망을 학습합니다.
아래 TODO 부분을 채워 넣으세요. PyTorch 등 자동미분 라이브러리는 사용하지 마세요.
"""
import numpy as np


class FCLayer:
    """완전연결(Fully Connected) 층: y = x W + b"""

    def __init__(self, in_dim, out_dim, seed=0):
        rng = np.random.default_rng(seed)
        # He 초기화
        self.W = rng.standard_normal((in_dim, out_dim)) * np.sqrt(2.0 / in_dim)
        self.b = np.zeros(out_dim)
        self.x = None
        self.dW = None
        self.db = None

    def forward(self, x):
        # TODO 1: 순전파를 구현하세요.
        #   x: (N, in_dim) -> 반환값: (N, out_dim)
        #   역전파에서 쓸 수 있도록 입력을 저장해 두세요.
        raise NotImplementedError

    def backward(self, dout):
        # TODO 2: 역전파를 구현하세요.
        #   dout: (N, out_dim) — 출력에 대한 손실의 기울기
        #   self.dW, self.db 를 계산해 저장하고, 입력에 대한 기울기 dx (N, in_dim) 를 반환하세요.
        raise NotImplementedError


class ReLU:
    def __init__(self):
        self.mask = None

    def forward(self, x):
        # TODO 3: ReLU 순전파. 역전파를 위해 어떤 원소가 0 이하였는지 기억하세요.
        raise NotImplementedError

    def backward(self, dout):
        # TODO 4: ReLU 역전파
        raise NotImplementedError


def softmax_cross_entropy(logits, labels):
    """
    TODO 5: 소프트맥스 + 교차 엔트로피 손실을 구현하세요.
      logits: (N, C), labels: (N,) 정수 클래스
      반환: (loss: float, dlogits: (N, C))
    수치 안정성을 위해 각 행의 최댓값을 빼고 계산하세요.
    """
    raise NotImplementedError


class TwoLayerNet:
    def __init__(self, in_dim, hidden, n_class):
        self.fc1 = FCLayer(in_dim, hidden, seed=1)
        self.relu = ReLU()
        self.fc2 = FCLayer(hidden, n_class, seed=2)

    def forward(self, x):
        h = self.relu.forward(self.fc1.forward(x))
        return self.fc2.forward(h)

    def backward(self, dlogits):
        dh = self.fc2.backward(dlogits)
        dh = self.relu.backward(dh)
        self.fc1.backward(dh)

    def params_and_grads(self):
        for layer in (self.fc1, self.fc2):
            yield layer, "W", "dW"
            yield layer, "b", "db"


def sgd_step(model, lr):
    # TODO 6: 모든 파라미터를 경사 하강법으로 갱신하세요. (param -= lr * grad)
    raise NotImplementedError


def make_data(n=600, dim=20, n_class=3, seed=0):
    rng = np.random.default_rng(seed)
    centers = rng.standard_normal((n_class, dim)) * 3
    y = rng.integers(0, n_class, size=n)
    x = centers[y] + rng.standard_normal((n, dim))
    return x, y


def train(epochs=20, batch=32, lr=0.05):
    x, y = make_data()
    model = TwoLayerNet(x.shape[1], 64, 3)
    for ep in range(epochs):
        perm = np.random.permutation(len(x))
        total = 0.0
        for i in range(0, len(x), batch):
            idx = perm[i:i + batch]
            # TODO 7: 미니배치 학습 한 단계를 작성하세요.
            #   순전파 -> 손실 계산 -> 역전파 -> sgd_step
            pass
        acc = (model.forward(x).argmax(axis=1) == y).mean()
        print(f"epoch {ep:2d}  loss {total:.3f}  acc {acc:.3f}")
    return model


if __name__ == "__main__":
    train()
