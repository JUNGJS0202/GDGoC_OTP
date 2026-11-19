package main

import (
	"errors"
	"fmt"
)

var ErrInsufficient = errors.New("잔액 부족")

type Account struct {
	Owner   string
	balance int64
	history []string
}

func NewAccount(owner string) *Account {
	return &Account{Owner: owner}
}

func (a *Account) Balance() int64 { return a.balance }

// Deposit 은 amount(> 0)를 더하고 history에 기록한다. 0 이하이면 오류.
func (a *Account) Deposit(amount int64) error {
	panic("TODO")
}

// Withdraw 는 잔액이 모자라면 ErrInsufficient 를 돌려주고 아무것도 바꾸지 않는다.
func (a *Account) Withdraw(amount int64) error {
	panic("TODO")
}

// Transfer 는 from에서 to로 옮긴다. 출금이 실패하면 입금하지 않는다.
func Transfer(from, to *Account, amount int64) error {
	panic("TODO")
}

func main() {
	a, b := NewAccount("kim"), NewAccount("lee")
	_ = a.Deposit(100)
	fmt.Println(Transfer(a, b, 30), a.Balance(), b.Balance())
}
