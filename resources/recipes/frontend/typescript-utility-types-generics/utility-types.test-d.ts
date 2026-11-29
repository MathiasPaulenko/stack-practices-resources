// Type-level tests for utility-types.ts — compile with:
//   npx tsc --strict --noEmit utility-types.test-d.ts
// If this file compiles, the utility types behave as documented.

import type {
  RequireFields,
  OptionalFields,
  PickByValue,
  OmitByValue,
  DeepPartial,
  DeepReadonly,
  Mutable,
  EventName,
  ApiResponse,
  RouteParams,
  ArrayElement,
  Awaited,
  FirstParam,
  AllParams,
} from "./utility-types";

type Equals<A, B> = (<T>() => T extends A ? 1 : 2) extends <T>() => T extends B ? 1 : 2
  ? true
  : false;
const assert = <T extends true>(): T => true as T;

interface User {
  id?: string;
  name?: string;
  email?: string;
  role: string;
}

// RequireFields makes the chosen keys required, leaves the rest alone.
assert<
  Equals<
    RequireFields<User, "id" | "email">,
    User & { id: string; email: string }
  >
>();

interface CreateUserDTO {
  name: string;
  email: string;
  role: string;
  avatar: string;
}

// OptionalFields behaves like a targeted Partial.
const update: OptionalFields<CreateUserDTO, "avatar"> = {
  name: "a",
  email: "b",
  role: "user",
};

interface Config {
  port: number;
  host: string;
  debug: boolean;
  retries: number;
  logFile: string;
}

assert<Equals<PickByValue<Config, string>, { host: string; logFile: string }>>();
assert<
  Equals<OmitByValue<Config, boolean>, { port: number; host: string; retries: number; logFile: string }>
>();

interface AppConfig {
  server: { port: number; host: string };
  database: { url: string; poolSize: number };
}

// DeepPartial allows partials at any depth.
const partial: DeepPartial<AppConfig> = { server: { port: 3000 } };

// DeepReadonly blocks mutation at any depth.
const frozen: DeepReadonly<AppConfig> = {
  server: { port: 3000, host: "x" },
  database: { url: "u", poolSize: 4 },
};
// @ts-expect-error readonly at depth
frozen.server.port = 8080;

interface ReadonlyUser {
  readonly id: string;
  readonly name: string;
}
assert<Equals<Mutable<ReadonlyUser>, { id: string; name: string }>>();

assert<Equals<EventName<"click">, "onClick">>();

const ok: ApiResponse<{ id: string }> = { success: true, data: { id: "1" }, timestamp: 0 };
const fail: ApiResponse<{ id: string }> = { success: false, error: "boom", timestamp: 0 };

const params: RouteParams<"/users/:userId/posts/:postId"> = { userId: "1", postId: "2" };
// @ts-expect-error missing postId
const badParams: RouteParams<"/users/:userId/posts/:postId"> = { userId: "1" };

assert<Equals<ArrayElement<string[]>, string>>();
assert<Equals<ArrayElement<string>, never>>();

assert<Equals<Awaited<Promise<string>>, string>>();

function createUser(name: string, age: number, email: string): { id: string } {
  return { id: "1" };
}
assert<Equals<FirstParam<typeof createUser>, string>>();
assert<Equals<AllParams<typeof createUser>, [string, number, string]>>();
