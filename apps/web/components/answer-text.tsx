import { describePlace, type Inline, parseAnswer } from "@/lib/chat";

type Marked = { number: number; section: string; page: number | null; quote: string };
type AnswerTextProps<T extends Marked> = {
  text: string;
  /** Sources that can be opened. Marks of other sources are shown without a link. */
  sources: T[];
  onGoTo: (source: T) => void;
};

/** An answer of the AI, with its marks like [C1] as small buttons. */
export function AnswerText<T extends Marked>({ text, sources, onGoTo }: AnswerTextProps<T>) {
  function show(part: Inline, index: number) {
    if (part.kind === "text") return part.text;
    if (part.kind === "bold") return <strong key={index}>{part.text}</strong>;
    if (part.kind === "code") {
      return (
        <code key={index} className="font-mono text-small">
          {part.text}
        </code>
      );
    }
    const source = sources.find(({ number }) => number === part.number);
    const look = "mx-0.5 rounded bg-highlight px-1 align-super text-[10px] font-medium leading-none";
    // Sources only become links after the server has checked them.
    if (!source) {
      return (
        <span key={index} className={look}>
          {part.number}
        </span>
      );
    }
    return (
      <button
        key={index}
        type="button"
        aria-label={`Source ${part.number}: ${describePlace(source)}`}
        title={source.quote}
        onClick={() => onGoTo(source)}
        className={`${look} hover:bg-line`}
      >
        {part.number}
      </button>
    );
  }
  return parseAnswer(text).map(({ kind, lines }, index) =>
    kind === "list" ? (
      <ul key={index} className="flex list-disc flex-col gap-1 pl-5">
        {lines.map((line, row) => (
          <li key={row} className="break-words">
            {line.map(show)}
          </li>
        ))}
      </ul>
    ) : (
      <p key={index} className="break-words">
        {lines.flatMap((line, row) => [row > 0 ? " " : "", ...line.map(show)])}
      </p>
    ),
  );
}
