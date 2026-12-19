import { request } from "./client";

export function getHealth({ signal } = {}) {
  return request("/api/health", { signal });
}
