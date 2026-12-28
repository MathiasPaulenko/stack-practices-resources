/** Concrete low-level transport. */
export function sendEmail(to: string, subject: string): void {
  console.log(`SMTP -> ${to}: ${subject}`);
}
