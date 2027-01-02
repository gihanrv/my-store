import { describe, expect, it } from "vitest";

import { newIdempotencyKey } from "./client";

describe("newIdempotencyKey", () => {
  it("returns a uuid-like string", () => {
    const key = newIdempotencyKey();
    expect(key).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
    );
  });
});
