// Reusable TypeScript utility types — copy into your project and adapt.
// Companion to https://stackpractices.com/recipes/typescript-utility-types-generics/

/** Make specific optional properties of T required. */
export type RequireFields<T, K extends keyof T> = T & {
  [P in K]-?: T[P];
};

/** Make specific required properties of T optional. */
export type OptionalFields<T, K extends keyof T> = Omit<T, K> & {
  [P in K]?: T[P];
};

/** Keep only properties whose value type extends ValueType. */
export type PickByValue<T, ValueType> = {
  [P in keyof T as T[P] extends ValueType ? P : never]: T[P];
};

/** Drop properties whose value type extends ValueType. */
export type OmitByValue<T, ValueType> = {
  [P in keyof T as T[P] extends ValueType ? never : P]: T[P];
};

/** Partial at every nesting level. */
export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

/** Readonly at every nesting level. */
export type DeepReadonly<T> = {
  readonly [P in keyof T]: T[P] extends object ? DeepReadonly<T[P]> : T[P];
};

/** Remove readonly from every property of T. */
export type Mutable<T> = {
  -readonly [P in keyof T]: T[P];
};

/** Turn an event name into an "onX"-style handler name. */
export type EventName<T extends string> = `on${Capitalize<T>}`;

/** Discriminated union wrapper for API responses. */
export type ApiResponse<T, E = string> =
  | { success: true; data: T; timestamp: number }
  | { success: false; error: E; timestamp: number };

/** Extract `/:param` segments of a route string into an object type. */
export type RouteParams<T extends string> = T extends `${string}:${infer Param}/${infer Rest}`
  ? { [K in Param]: string } & RouteParams<Rest>
  : T extends `${string}:${infer Param}`
    ? { [K in Param]: string }
    : {};

/** Element type of an array type, or never for non-arrays. */
export type ArrayElement<T> = T extends (infer E)[] ? E : never;

/** Unwrap a Promise type one level (or fully in TS 4.5+). */
export type Awaited<T> = T extends Promise<infer U> ? U : T;

/** First parameter of a function type. */
export type FirstParam<T> = T extends (first: infer P, ...rest: any[]) => any ? P : never;

/** All parameters of a function type as a tuple. */
export type AllParams<T> = T extends (...args: infer P) => any ? P : never;
