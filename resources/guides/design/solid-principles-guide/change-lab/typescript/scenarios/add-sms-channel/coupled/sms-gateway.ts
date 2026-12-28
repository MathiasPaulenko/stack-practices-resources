/** Low-level SMS transport, shared by both variants. */
export class SmsGateway {
  readonly sent: string[] = [];

  send(to: string, message: string): void {
    this.sent.push(`${to}|${message}`);
    console.log(`SMS -> ${to}: ${message}`);
  }
}
