import type { Metadata } from "next";
import { connection } from "next/server";
import { getSystemStatus, type ServiceState } from "@/lib/health";

const LABELS: Record<ServiceState, { text: string; color: string; dot: string }> = {
  up: { text: "Working", color: "text-success", dot: "bg-success" },
  down: { text: "Not working", color: "text-error", dot: "bg-error" },
  unknown: { text: "Unknown", color: "text-secondary", dot: "bg-secondary" },
};

export const metadata: Metadata = { title: "System status" };

export default async function StatusPage() {
  await connection(); // Check the status on every visit, not once at build time.
  const status = await getSystemStatus();
  const allWorking = status.api === "up" && status.database === "up";

  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col justify-center px-6 py-16">
      <h1 className="font-serif text-4xl font-semibold">PaperLens AI</h1>
      <p className="mt-3 text-secondary">
        {allWorking ? "All parts of the app are connected." : "Part of the app is not working."}
      </p>

      <section
        aria-labelledby="status-heading"
        className="mt-8 rounded-lg border border-line bg-surface p-6"
      >
        <h2 id="status-heading" className="font-semibold">
          System status
        </h2>
        <dl className="mt-3 divide-y divide-line">
          <StatusRow name="Backend" state={status.api} />
          <StatusRow name="Database" state={status.database} />
        </dl>
      </section>
    </main>
  );
}

function StatusRow({ name, state }: { name: string; state: ServiceState }) {
  const label = LABELS[state];
  return (
    <div className="flex items-center justify-between py-3">
      <dt>{name}</dt>
      <dd className={`flex items-center gap-2 text-sm font-medium ${label.color}`}>
        <span aria-hidden="true" className={`size-2 rounded-full ${label.dot}`} />
        {label.text}
      </dd>
    </div>
  );
}
