import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { extractApiError } from "../lib/apiClient";

describe("extractApiError", () => {
  it("extracts detail and Retry-After header from 429 response", () => {
    const err = new AxiosError("Too Many Requests", "ERR_BAD_REQUEST", undefined, undefined, {
      status: 429,
      statusText: "Too Many Requests",
      headers: new AxiosHeaders({ "retry-after": "8" }),
      config: { headers: new AxiosHeaders() },
      data: { detail: "Rate limit exceeded." },
    });
    expect(extractApiError(err)).toEqual({
      status: 429,
      message: "Rate limit exceeded.",
      retryAfterSeconds: 8,
    });
  });

  it("extracts first validation message from FastAPI 422 array", () => {
    const err = new AxiosError("Unprocessable", "ERR_BAD_REQUEST", undefined, undefined, {
      status: 422,
      statusText: "Unprocessable",
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
      data: { detail: [{ msg: "Field required" }] },
    });
    expect(extractApiError(err)).toEqual({
      status: 422,
      message: "Field required",
      retryAfterSeconds: undefined,
    });
  });

  it("returns friendly network message when response is missing", () => {
    const err = new AxiosError("Network Error", "ERR_NETWORK");
    const info = extractApiError(err);
    expect(info.status).toBe(0);
    expect(info.message.toLowerCase()).toContain("network error");
  });
});
