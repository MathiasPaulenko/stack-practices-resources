/** The port lives on the domain side: checkout states what it needs. */
export interface Notifier {
  sendConfirmation(to: string, total: number): void;
}
