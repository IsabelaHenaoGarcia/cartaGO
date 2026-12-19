import { request } from "./client";
export const login = (credentials) => request("/api/auth/login", { method: "POST", skipAuth: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify(credentials) });
export const registerCitizen = (data) => request("/api/auth/registro", { method: "POST", skipAuth: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
export const logout = () => request("/api/auth/logout", { method: "POST" });
export const getDemoAccounts = () => request("/api/auth/cuentas-demo", { skipAuth: true });
