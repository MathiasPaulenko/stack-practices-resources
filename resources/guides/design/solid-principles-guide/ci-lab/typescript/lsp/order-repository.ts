/** The repository contract every implementation must honor:
 * after save(order), get(order.id) returns that same order. */
export interface Order {
  id: number;
  customer: string;
  total: number;
}

export interface OrderRepository {
  save(order: Order): void;
  get(id: number): Order | undefined;
}

/** Compliant implementation: what you save is what you get. */
export class InMemoryOrderRepository implements OrderRepository {
  private readonly store = new Map<number, Order>();

  save(order: Order): void {
    this.store.set(order.id, { ...order });
  }

  get(id: number): Order | undefined {
    return this.store.get(id);
  }
}

/**
 * LSP violation: a read-only replica exposed behind the same abstraction.
 * It compiles cleanly, satisfies the type system — and breaks the parent
 * contract the first time a caller saves through it.
 */
export class ReadOnlyReplicaRepository implements OrderRepository {
  private readonly store = new Map<number, Order>();

  save(order: Order): void {
    throw new Error("replica is read-only");
  }

  get(id: number): Order | undefined {
    return this.store.get(id);
  }
}
