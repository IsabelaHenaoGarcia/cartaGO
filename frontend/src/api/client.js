const DEFAULT_API_URL = "http://localhost:8000";
const configuredUrl = (globalThis.__SOMBRA_API_URL__ || DEFAULT_API_URL).trim().replace(/\/$/, "");
const shouldUseDevProxy =
  globalThis.__SOMBRA_DEV__ && new URL(configuredUrl).origin === DEFAULT_API_URL;

export const API_BASE_URL = shouldUseDevProxy ? "" : configuredUrl;
let sessionToken = "";
export const setApiSessionToken = (token) => { sessionToken = token || ""; };

export class ApiError extends Error {
  constructor(message, { status = 0, detail = null, cause = undefined } = {}) {
    super(message, { cause });
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function messageFromBody(body, status) {
  const detail = body?.detail;
  if (status === 422) return typeof detail === "string" && detail.trim() ? detail : "Revisa la información e inténtalo de nuevo.";
  if (status === 404) return "No encontramos ese contenido. Vuelve a intentarlo desde el inicio.";
  if (status === 409 && typeof detail === "string" && detail.trim()) return detail;
  if (status >= 500) return "El servicio tuvo un problema. Inténtalo de nuevo en un momento.";
  if (status >= 400) return "No pudimos completar esta acción. Revisa la información e inténtalo de nuevo.";
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) return "Hay información que debemos corregir. Revisa los campos señalados.";
  return "Ocurrió un problema inesperado. Inténtalo de nuevo.";
}

export async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        ...(options.body instanceof FormData ? {} : { Accept: "application/json" }),
        ...options.headers,
        ...(sessionToken && !options.skipAuth ? { Authorization: `Bearer ${sessionToken}` } : {}),
      },
    });
  } catch (cause) {
    if (cause?.name === "AbortError") throw cause;
    throw new ApiError(
      "No pudimos conectar con SOMBRA AI. Comprueba que el backend esté iniciado y vuelve a intentar.",
      { cause },
    );
  }

  if (response.status === 204) return null;
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text().catch(() => "");

  if (!response.ok) {
    if (response.status === 401 && sessionToken) {
      sessionToken = "";
      globalThis.dispatchEvent?.(new Event("sombra:session-expired"));
    }
    const jsonBody = typeof body === "object" && body !== null ? body : null;
    throw new ApiError(messageFromBody(jsonBody, response.status), {
      status: response.status,
      detail: jsonBody?.detail ?? body,
    });
  }

  return body;
}
