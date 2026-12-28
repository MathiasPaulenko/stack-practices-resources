/**
 * Low-level persistence. In production this writes to SQL;
 * here it keeps rows in memory so the lab can count inserts.
 */
export class OrderDatabase {
  readonly rows: string[] = [];

  insert(row: string): void {
    this.rows.push(row);
  }
}
