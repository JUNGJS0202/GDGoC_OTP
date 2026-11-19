"""객체지향 실습: 은행 계좌 (완성 코드). 클래스, 상속, 예외, 클래스 메서드를 다룹니다."""


class InsufficientFunds(Exception):
    """잔액 부족 시 발생하는 사용자 정의 예외"""

    def __init__(self, balance, amount):
        super().__init__(f"잔액 {balance}원으로 {amount}원을 출금할 수 없습니다")
        self.balance = balance
        self.amount = amount


class Account:
    _next_id = 1
    bank_name = "OTP 은행"

    def __init__(self, owner, balance=0):
        if balance < 0:
            raise ValueError("초기 잔액은 음수일 수 없습니다")
        self.owner = owner
        self._balance = balance
        self.id = Account._next_id
        Account._next_id += 1
        self.history = []

    @property
    def balance(self):
        return self._balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("입금액은 양수여야 합니다")
        self._balance += amount
        self.history.append(("deposit", amount))

    def withdraw(self, amount):
        if amount > self._balance:
            raise InsufficientFunds(self._balance, amount)
        self._balance -= amount
        self.history.append(("withdraw", amount))

    @classmethod
    def from_csv(cls, line):
        owner, balance = line.split(",")
        return cls(owner.strip(), int(balance))

    def __repr__(self):
        return f"{type(self).__name__}(id={self.id}, owner={self.owner!r}, balance={self._balance})"


class SavingsAccount(Account):
    def __init__(self, owner, balance=0, rate=0.02):
        super().__init__(owner, balance)
        self.rate = rate

    def add_interest(self):
        interest = int(self._balance * self.rate)
        self.deposit(interest) if interest > 0 else None
        return interest

    def withdraw(self, amount):
        # 적금 계좌는 한 번에 잔액의 절반까지만 출금 가능
        if amount > self._balance // 2:
            raise InsufficientFunds(self._balance // 2, amount)
        super().withdraw(amount)


def transfer(src, dst, amount):
    """src에서 dst로 송금. 실패하면 아무 것도 바뀌지 않는다."""
    src.withdraw(amount)
    try:
        dst.deposit(amount)
    except Exception:
        src.deposit(amount)  # 되돌리기
        raise


if __name__ == "__main__":
    a = Account("민수", 1000)
    s = SavingsAccount.from_csv("지은, 5000")
    transfer(a, s, 300)
    print(a, s, s.add_interest())
    try:
        s.withdraw(10_000)
    except InsufficientFunds as e:
        print("오류:", e)
