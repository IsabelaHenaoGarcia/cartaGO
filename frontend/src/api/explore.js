import { request } from "./client";

export const createItinerary = (body, { signal } = {}) =>
  request("/api/explore/itinerario", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
