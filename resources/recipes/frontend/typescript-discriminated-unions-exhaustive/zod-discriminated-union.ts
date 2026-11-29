// Runtime validation at API boundaries: z.discriminatedUnion + exhaustive switch.
import { z } from "zod";

const EventSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("click"), x: z.number(), y: z.number() }),
  z.object({ type: z.literal("scroll"), scrollTop: z.number() }),
  z.object({ type: z.literal("input"), value: z.string() }),
]);

type Event = z.infer<typeof EventSchema>;

export function handleEvent(event: unknown): string {
  const parsed = EventSchema.parse(event);
  switch (parsed.type) {
    case "click":
      return `click at ${parsed.x},${parsed.y}`;
    case "scroll":
      return `scroll ${parsed.scrollTop}`;
    case "input":
      return `input ${parsed.value}`;
    default: {
      const _exhaustive: never = parsed;
      throw new Error(`Unhandled: ${_exhaustive}`);
    }
  }
}
