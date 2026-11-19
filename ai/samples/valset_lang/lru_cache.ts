/** Map의 삽입 순서를 이용한 LRU 캐시. 가장 오래 안 쓴 항목이 Map의 맨 앞에 있다. */
export class LRUCache<K, V> {
  private map = new Map<K, V>();

  constructor(private readonly capacity: number) {
    if (capacity <= 0) throw new RangeError("capacity must be positive");
  }

  get(key: K): V | undefined {
    if (!this.map.has(key)) return undefined;
    const v = this.map.get(key)!;
    this.map.delete(key);   // 지웠다가 다시 넣어 '최근 사용'으로 옮긴다
    this.map.set(key, v);
    return v;
  }

  put(key: K, value: V): void {
    if (this.map.has(key)) this.map.delete(key);
    else if (this.map.size >= this.capacity) {
      const oldest = this.map.keys().next().value as K;
      this.map.delete(oldest);
    }
    this.map.set(key, value);
  }

  get size(): number {
    return this.map.size;
  }
}

const c = new LRUCache<string, number>(2);
c.put("a", 1);
c.put("b", 2);
c.get("a");
c.put("c", 3);   // b가 밀려난다
console.log(c.get("b"), c.size);
