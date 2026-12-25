export type ServiceState = "up" | "down" | "unknown";

export type SystemStatus = {
  api: ServiceState;
  database: ServiceState;
};

const API_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

/** Ask the backend for its health. Never throws: a failure is a status too. */
export async function getSystemStatus(): Promise<SystemStatus> {
  try {
    const response = await fetch(`${API_URL}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    // The backend sends the same JSON shape for 200 (healthy) and 503 (unhealthy).
    const body: unknown = await response.json();
    return { api: "up", database: readDatabaseState(body) };
  } catch {
    // Without the backend, we cannot know anything about the database.
    return { api: "down", database: "unknown" };
  }
}

function readDatabaseState(body: unknown): ServiceState {
  if (typeof body === "object" && body !== null && "database" in body) {
    if (body.database === "up" || body.database === "down") return body.database;
  }
  return "unknown";
}
