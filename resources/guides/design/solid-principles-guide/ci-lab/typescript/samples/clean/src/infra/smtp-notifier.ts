import type { Notifier } from "../ports/notifier.ts";

/** Infrastructure adapts the port, and points upward — never the reverse. */
export class SmtpNotifier implements Notifier {
  sendConfirmation(to: string, total: number): void {
    console.log(`SMTP -> ${to}: Order confirmed: ${total}`);
  }
}
