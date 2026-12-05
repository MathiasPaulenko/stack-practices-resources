// cursor_pagination.ts
// Production-shaped keyset pagination for PostgreSQL using the `pg` driver.
// The cursor is signed, versioned, and bound to the filters that produced it.

import { createHash, createHmac, timingSafeEqual } from 'crypto';
import { Pool } from 'pg';

const CURSOR_VERSION = 1;
const SORT_ID = 'created_at_desc_id_desc';

interface PageResult<T> {
  data: T[];
  nextCursor: string | null;
  prevCursor: string | null;
  hasNext: boolean;
  hasPrevious: boolean;
}

interface Post {
  id: string;
  created_at: Date;
  title: string;
  score: number;
  status: string;
}

type Filters = Record<string, unknown>;

class InvalidCursor extends Error {}

function b64encode(value: string): string {
  return Buffer.from(value).toString('base64url');
}

function b64decode(value: string): string {
  return Buffer.from(value, 'base64url').toString('utf8');
}

function canonicalFilters(filters: Filters): string {
  return JSON.stringify(Object.fromEntries(Object.entries(filters).sort(([a], [b]) => a.localeCompare(b))));
}

function filtersDigest(filters: Filters): string {
  return createHash('sha256').update(canonicalFilters(filters)).digest('hex').slice(0, 16);
}

function sign(body: string, secret: string): string {
  return createHmac('sha256', secret).update(body).digest('hex').slice(0, 32);
}

function safeEqual(a: string, b: string): boolean {
  const left = Buffer.from(a);
  const right = Buffer.from(b);
  return left.length === right.length && timingSafeEqual(left, right);
}

export function encodeCursor(
  createdAt: Date,
  id: string,
  filters: Filters,
  secret: string,
  ttlSeconds = 3600,
): string {
  const payload = {
    v: CURSOR_VERSION,
    sort: SORT_ID,
    values: [createdAt.toISOString(), id],
    filters: filtersDigest(filters),
    exp: Math.floor(Date.now() / 1000) + ttlSeconds,
  };
  const body = b64encode(JSON.stringify(payload));
  return `${body}.${sign(body, secret)}`;
}

export function decodeCursor(cursor: string, filters: Filters, secret: string): [Date, string] {
  const [body, signature] = cursor.split('.');
  if (!body || !signature) throw new InvalidCursor('cursor must contain payload and signature');
  if (!safeEqual(signature, sign(body, secret))) throw new InvalidCursor('cursor signature mismatch');

  let payload: any;
  try {
    payload = JSON.parse(b64decode(body));
  } catch {
    throw new InvalidCursor('cursor payload is not valid JSON');
  }
  if (payload.v !== CURSOR_VERSION || payload.sort !== SORT_ID) {
    throw new InvalidCursor('unsupported cursor version or sort');
  }
  if (payload.filters !== filtersDigest(filters)) {
    throw new InvalidCursor('cursor does not match the requested filters');
  }
  if (Number(payload.exp) < Math.floor(Date.now() / 1000)) {
    throw new InvalidCursor('cursor expired');
  }
  if (!Array.isArray(payload.values) || payload.values.length !== 2) {
    throw new InvalidCursor('cursor values are malformed');
  }
  const createdAt = new Date(payload.values[0]);
  if (Number.isNaN(createdAt.getTime())) throw new InvalidCursor('cursor timestamp is malformed');
  return [createdAt, String(payload.values[1])];
}

export class PostRepository {
  constructor(
    private pool: Pool,
    private cursorSecret: string,
  ) {}

  async findPage(
    limit = 20,
    afterCursor?: string,
    beforeCursor?: string,
    filters: Filters = { status: 'published', deleted: false },
  ): Promise<PageResult<Post>> {
    if (limit < 1 || limit > 100) throw new Error('limit must be between 1 and 100');
    if (afterCursor && beforeCursor) throw new Error('use either afterCursor or beforeCursor, not both');

    const status = String(filters.status);
    let query: string;
    let params: unknown[];
    let cameBackward = false;

    if (afterCursor) {
      const [createdAt, id] = decodeCursor(afterCursor, filters, this.cursorSecret);
      query = `
        SELECT id, created_at, title, score, status
        FROM posts
        WHERE status = $1
          AND deleted_at IS NULL
          AND (created_at, id) < ($2, $3::uuid)
        ORDER BY created_at DESC, id DESC
        LIMIT $4
      `;
      params = [status, createdAt, id, limit + 1];
    } else if (beforeCursor) {
      const [createdAt, id] = decodeCursor(beforeCursor, filters, this.cursorSecret);
      query = `
        SELECT id, created_at, title, score, status
        FROM (
          SELECT id, created_at, title, score, status
          FROM posts
          WHERE status = $1
            AND deleted_at IS NULL
            AND (created_at, id) > ($2, $3::uuid)
          ORDER BY created_at ASC, id ASC
          LIMIT $4
        ) previous_rows
        ORDER BY created_at DESC, id DESC
      `;
      params = [status, createdAt, id, limit + 1];
      cameBackward = true;
    } else {
      query = `
        SELECT id, created_at, title, score, status
        FROM posts
        WHERE status = $1
          AND deleted_at IS NULL
        ORDER BY created_at DESC, id DESC
        LIMIT $2
      `;
      params = [status, limit + 1];
    }

    const result = await this.pool.query(query, params);
    const hasExtra = result.rows.length > limit;
    const data = result.rows.slice(0, limit) as Post[];

    let hasNext: boolean;
    let hasPrevious: boolean;
    if (cameBackward) {
      hasPrevious = hasExtra;
      hasNext = data.length > 0;
    } else if (afterCursor) {
      hasNext = hasExtra;
      hasPrevious = data.length > 0;
    } else {
      hasNext = hasExtra;
      hasPrevious = false;
    }

    const last = data[data.length - 1];
    const first = data[0];
    return {
      data,
      nextCursor: hasNext && last ? encodeCursor(last.created_at, last.id, filters, this.cursorSecret) : null,
      prevCursor: hasPrevious && first ? encodeCursor(first.created_at, first.id, filters, this.cursorSecret) : null,
      hasNext,
      hasPrevious,
    };
  }
}

export type { Filters, PageResult, Post };
