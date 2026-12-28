import assert from "node:assert/strict";
import { test } from "node:test";
import type { OrderRepository } from "./order-repository.ts";
import { InMemoryOrderRepository, ReadOnlyReplicaRepository } from "./order-repository.ts";

/**
 * One contract test suite, run against every implementation.
 * LSP is exactly this: substitutability verified against the contract,
 * not against the type hierarchy.
 */
const implementations: Array<[string, () => OrderRepository]> = [
  ["InMemoryOrderRepository", () => new InMemoryOrderRepository()],
  ["ReadOnlyReplicaRepository", () => new ReadOnlyReplicaRepository()],
];

for (const [name, make] of implementations) {
  test(`${name}: saved order is retrievable`, () => {
    const repo = make();
    repo.save({ id: 1, customer: "Ada", total: 180 });
    assert.deepEqual(repo.get(1), { id: 1, customer: "Ada", total: 180 });
  });

  test(`${name}: unknown order returns undefined`, () => {
    const repo = make();
    assert.equal(repo.get(999), undefined);
  });
}
