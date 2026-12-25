/** Calls from the browser to the PaperLens API. */

export type Proficiency = "beginner" | "intermediate" | "advanced";

export type Profile = {
  id: string;
  email: string;
  display_name: string;
  /** Null until the user finishes onboarding. */
  proficiency: Proficiency | null;
  interests: string[];
  external_ai_consent: boolean;
  revision: number;
};

export type ProfileChanges = Partial<
  Pick<Profile, "display_name" | "interests" | "external_ai_consent"> & {
    proficiency: Proficiency;
  }
>;

export type PaperStatus = "queued" | "processing" | "ready" | "partial" | "failed" | "canceled";
export type PaperStage = "checking" | "reading" | "saving";

export type Paper = {
  id: string;
  title: string;
  authors: string[];
  file_name: string;
  arxiv_id: string | null;
  byte_count: number;
  page_count: number | null;
  created_at: string;
  status: PaperStatus;
  stage: PaperStage | null;
  /** A sentence that explains what went wrong. */
  problem: string | null;
  can_retry: boolean;
};

export type PaperList = { items: Paper[]; total: number };
export type AddedPaper = { paper: Paper; already_existed: boolean };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function register(input: { email: string; password: string; display_name: string }) {
  return send<Profile>("POST", "/auth/register", input);
}

export function logIn(input: { email: string; password: string }) {
  return send<Profile>("POST", "/auth/login", input);
}

export function logOut() {
  return send<void>("POST", "/auth/logout");
}

export function getProfile() {
  return sendSignedIn<Profile>("GET", "/me");
}

/** The revision stops one tab from silently overwriting changes made in another. */
export function updateProfile(revision: number, changes: ProfileChanges) {
  return sendSignedIn<Profile>("PATCH", "/me", { expected_revision: revision, ...changes });
}

export function deleteAccount(password: string) {
  return sendSignedIn<void>("DELETE", "/me", { password });
}

export function uploadPaper(file: File) {
  return sendSignedIn<AddedPaper>("POST", "/papers", file);
}

export function importPaper(arxiv: string) {
  return sendSignedIn<AddedPaper>("POST", "/papers/import", { arxiv });
}

export function listPapers(options: { search?: string; status?: string; limit?: number; offset?: number }) {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(options)) if (value) query.set(name, String(value));
  return sendSignedIn<PaperList>("GET", `/papers?${query}`);
}

export function getPaper(id: string) {
  return sendSignedIn<Paper>("GET", `/papers/${encodeURIComponent(id)}`);
}

export function cancelPaper(id: string) {
  return sendSignedIn<Paper>("POST", `/papers/${id}/cancel`);
}

export function retryPaper(id: string) {
  return sendSignedIn<Paper>("POST", `/papers/${id}/retry`);
}

export function deletePaper(id: string) {
  return sendSignedIn<void>("DELETE", `/papers/${id}`);
}

/** A message that is safe to show for anything that was thrown. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** The access cookie lasts 15 minutes. When it runs out, renew it once and try again. */
async function sendSignedIn<T>(method: string, path: string, body?: object): Promise<T> {
  try {
    return await send<T>(method, path, body);
  } catch (error) {
    if (!isSignedOut(error)) throw error;
    await renewSession();
    return send<T>(method, path, body);
  }
}

let renewal: Promise<void> | null = null;

/** Requests that fail together share one renewal. */
function renewSession(): Promise<void> {
  renewal ??= send<void>("POST", "/auth/refresh").finally(() => {
    renewal = null;
  });
  return renewal;
}

async function send<T>(method: string, path: string, body?: object): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      cache: "no-store",
      ...describeBody(body),
      // Adding a paper can take a while: a large file, or a download from arXiv.
      signal: AbortSignal.timeout(path.startsWith("/papers") ? 120_000 : 20_000),
    });
  } catch {
    throw new ApiError(0, "UNREACHABLE", "Cannot reach PaperLens AI. Check your connection and try again.");
  }

  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) throw toApiError(response.status, data);
  if (data === null) throw new ApiError(response.status, "BAD_RESPONSE", "Something went wrong. Please try again.");
  return data as T;
}

function describeBody(body?: object): RequestInit {
  if (!body) return {};
  if (body instanceof File) {
    const headers = {
      "Content-Type": "application/pdf",
      "X-File-Name": encodeURIComponent(body.name.slice(-200)),
    };
    return { headers, body };
  }
  return { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

function toApiError(status: number, data: unknown): ApiError {
  if (typeof data === "object" && data !== null && "code" in data && "message" in data) {
    if (data.code === "INVALID_INPUT") {
      const aboutEmail = "details" in data && JSON.stringify(data.details).includes('"field":"email"');
      const message = aboutEmail
        ? "Please enter a valid email address."
        : "Please check what you entered and try again.";
      return new ApiError(status, data.code, message);
    }
    return new ApiError(status, String(data.code), String(data.message));
  }
  // Not from our API: for example, the web server could not reach the backend.
  return new ApiError(status, "UNAVAILABLE", "PaperLens AI is not available right now. Please try again soon.");
}
