export interface Item {
  sku: string;
  name: string;
  qty: number;
  price: number;
}

export class Inventory {
  private items = new Map<string, Item>();

  /** 같은 sku가 있으면 수량만 더하고, 없으면 새로 넣는다. qty가 0 이하이면 Error. */
  add(item: Item): void {
    throw new Error("TODO");
  }

  /** qty만큼 뺀다. 재고가 모자라면 false를 돌려주고 아무것도 바꾸지 않는다. */
  remove(sku: string, qty: number): boolean {
    throw new Error("TODO");
  }

  /** 전체 재고 금액 (qty * price 합). */
  totalValue(): number {
    throw new Error("TODO");
  }

  get(sku: string): Item | undefined {
    return this.items.get(sku);
  }
}

const inv = new Inventory();
inv.add({ sku: "A1", name: "pen", qty: 3, price: 1.5 });
console.log(inv.remove("A1", 1), inv.totalValue());
