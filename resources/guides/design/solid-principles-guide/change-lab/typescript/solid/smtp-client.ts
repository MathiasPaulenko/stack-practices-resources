/**
 * Low-level email transport. In production this talks to an SMTP server;
 * here it records sends so the lab can observe and count them.
 */
export class SmtpClient {
  readonly sent: string[] = [];

  send(to: string, subject: string): void {
    this.sent.push(`${to}|${subject}`);
    console.log(`SMTP -> ${to}: ${subject}`);
  }
}
