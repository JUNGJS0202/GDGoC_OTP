class EventEmitter {
  constructor() {
    this.listeners = new Map();   // 이벤트 이름 -> 리스너 배열
  }

  on(name, fn) {
    if (!this.listeners.has(name)) this.listeners.set(name, []);
    this.listeners.get(name).push(fn);
    return () => this.off(name, fn);   // 구독 해제 함수
  }

  off(name, fn) {
    const arr = this.listeners.get(name);
    if (!arr) return;
    this.listeners.set(name, arr.filter((f) => f !== fn));
  }

  // 한 번만 실행되는 리스너: 실행 직전에 스스로를 해제한다
  once(name, fn) {
    const wrapper = (...args) => {
      this.off(name, wrapper);
      fn(...args);
    };
    return this.on(name, wrapper);
  }

  emit(name, ...args) {
    // 리스너 안에서 off가 불려도 안전하도록 복사본을 돈다
    for (const fn of [...(this.listeners.get(name) || [])]) fn(...args);
  }
}

const e = new EventEmitter();
e.once("hi", (who) => console.log("hello", who));
e.emit("hi", "kim");
e.emit("hi", "lee");

module.exports = { EventEmitter };
