// 할 일 목록 과제. 아래 TODO 메서드를 구현하세요.

class TodoList {
  constructor() {
    this.items = [];
    this.nextId = 1;
  }

  // 새 할 일을 추가하고 id를 돌려준다. title이 빈 문자열이면 Error를 던진다.
  add(title) {
    throw new Error("Not implemented");
  }

  // id로 찾아 done을 true로 바꾼다. 없으면 false를 돌려준다.
  complete(id) {
    throw new Error("Not implemented");
  }

  // 완료되지 않은 항목만 새 배열로 돌려준다 (원본 배열은 바꾸지 않음).
  pending() {
    throw new Error("Not implemented");
  }

  count() {
    return this.items.length;
  }
}

const list = new TodoList();
const a = list.add("장보기");
list.add("과제 제출");
list.complete(a);
console.log(list.pending(), list.count());

module.exports = { TodoList };
