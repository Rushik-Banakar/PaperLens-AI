import { Circle, CircleCheck, CircleDot } from "lucide-react";
import type { ConceptStatus } from "@/lib/api";
import { describeStatus } from "@/lib/graph";

const LOOKS = {
  unknown: { Icon: Circle, color: "text-secondary" },
  learning: { Icon: CircleDot, color: "text-accent" },
  understood: { Icon: CircleCheck, color: "text-success" },
};

export function StatusLabel({ status }: { status: ConceptStatus }) {
  const { Icon, color } = LOOKS[status];
  return (
    <span className={`inline-flex items-center gap-1 text-small ${color}`}>
      <Icon aria-hidden="true" className="size-3.5 shrink-0" strokeWidth={1.75} />
      {describeStatus(status)}
    </span>
  );
}
