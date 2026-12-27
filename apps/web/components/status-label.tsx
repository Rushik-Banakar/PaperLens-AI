import { Circle, CircleCheck, CircleDot, History } from "lucide-react";
import type { ConceptStatus } from "@/lib/api";
import { describeStatus } from "@/lib/graph";

const LOOKS = {
  unknown: { Icon: Circle, color: "text-secondary" },
  learning: { Icon: CircleDot, color: "text-accent" },
  understood: { Icon: CircleCheck, color: "text-success" },
};

type StatusLabelProps = { status: ConceptStatus; needsReview: boolean };

export function StatusLabel({ status, needsReview }: StatusLabelProps) {
  const { Icon, color } = needsReview
    ? { Icon: History, color: "text-accent" }
    : LOOKS[status];
  return (
    <span className={`inline-flex items-center gap-1 text-small ${color}`}>
      <Icon aria-hidden="true" className="size-3.5 shrink-0" strokeWidth={1.75} />
      {needsReview ? "Still known?" : describeStatus(status)}
    </span>
  );
}
