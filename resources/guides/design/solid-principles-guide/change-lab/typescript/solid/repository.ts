import type { OrderDatabase } from "./order-database.ts";

/** The repository port: checkout knows orders are stored, not where. */
export interface OrderRepository {
  save(order: string): void;
}

export class SqlOrderRepository implements OrderRepository {
  private readonly db: OrderDatabase;

  constructor(db: OrderDatabase) {
    this.db = db;
  }

  save(order: string): void {
    this.db.insert(order);
  }
}
