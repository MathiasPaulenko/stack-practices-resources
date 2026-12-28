import type { Notifier } from "../ports/notifier.ts";

/** Clean: the domain depends only on the abstraction. */
export function checkout(notifier: Notifier, customerEmail: string, total: number): void {
  notifier.sendConfirmation(customerEmail, total);
}
