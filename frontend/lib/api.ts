
import type {
  AuditRequest,
  AuditResponse,
  EvaluateResponse,
  HealthResponse,
  MapRequest,
  MapResponse,
  UniverseResponse,
  ValidateRequest,
  ValidateResponse,
} from "./types";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const USE_SAMPLES =
  process.env.NEXT_PUBLIC_USE_SAMPLES !== "false";

const SAMPLE_FILES: Record<string, string> = {
  "/api/health": "health.json",
  "/api/universe": "universe.json",
  "/api/audit": "audit.json",
  "/api/evaluate": "evaluate.json",
  "/api/map": "map.json",
  "/api/validate": "validate.json",
  "/api/report.md": "report.md",
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function errorMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const loc = Array.isArray(item?.loc)
          ? item.loc.filter((p: unknown) => p !== "body").join(".")
          : "";
        const msg = item?.msg ?? "Invalid value";
        return loc ? `${loc}: ${msg}` : msg;
      })
      .join("; ");
  }

  return "Something went wrong with that request.";
}

async function request<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    body?: unknown;
    text?: boolean;
  } = {}
): Promise<T> {
  const { method = "GET", body, text = false } = options;

  let res: Response;

  try {
    if (USE_SAMPLES) {
      res = await fetch(`/samples/${SAMPLE_FILES[path]}`);
    } else {
      res = await fetch(`${API_URL}${path}`, {
        method,
        headers: body
          ? { "Content-Type": "application/json" }
          : undefined,
        body: body ? JSON.stringify(body) : undefined,
      });
    }
  } catch {
    throw new ApiError(
      "Could not reach the server. Is the backend running on port 8000?",
      0
    );
  }

  if (!res.ok) {
    let detail: unknown = res.statusText;

    try {
      detail = (await res.json()).detail;
    } catch {
      // Response body was not JSON.
    }

    throw new ApiError(errorMessage(detail), res.status);
  }

  return (text ? await res.text() : await res.json()) as T;
}

export const getHealth = () =>
  request<HealthResponse>("/api/health");

export const getUniverse = () =>
  request<UniverseResponse>("/api/universe");

export const postAudit = (body: AuditRequest) =>
  request<AuditResponse>("/api/audit", { method: "POST", body });

export const postEvaluate = (body: AuditRequest) =>
  request<EvaluateResponse>("/api/evaluate", {
    method: "POST",
    body,
  });

export const postMap = (body: MapRequest) =>
  request<MapResponse>("/api/map", { method: "POST", body });

export const postValidate = (body: ValidateRequest) =>
  request<ValidateResponse>("/api/validate", {
    method: "POST",
    body,
  });

export const postReportMd = (body: AuditRequest) =>
  request<string>("/api/report.md", {
    method: "POST",
    body,
    text: true,
  });
