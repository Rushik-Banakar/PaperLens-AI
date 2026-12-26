"use client";

import { Play, RotateCcw } from "lucide-react";
import { type FormEvent, useState } from "react";
import { MathText } from "@/components/math";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import { calculateExample, type EquationExample, type Numbers } from "@/lib/api";
import { describeSize, formatRows, fromGrid, type Grid, toGrid } from "@/lib/equations";

type ExampleFormProps = { paperId: string; position: number; example: EquationExample };

/** The user can change the numbers. The server calculates, without the AI. */
export function ExampleForm({ paperId, position, example }: ExampleFormProps) {
  const { explainError } = useSession();
  const original = () => example.inputs.map(({ value }) => toGrid(value));
  const [grids, setGrids] = useState<Grid[]>(original);
  const [steps, setSteps] = useState(example.steps);
  const [isChanged, setIsChanged] = useState(false); // The results belong to other numbers.
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  function change(input: number, row: number, column: number, text: string) {
    setGrids((all) =>
      all.map((grid, i) =>
        i !== input
          ? grid
          : grid.map((cells, r) =>
              r !== row ? cells : cells.map((cell, c) => (c === column ? text : cell)),
            ),
      ),
    );
    setIsChanged(true);
  }

  async function run(event: FormEvent) {
    event.preventDefault();
    const inputs: Record<string, Numbers> = {};
    for (const [index, { name, value }] of example.inputs.entries()) {
      const numbers = fromGrid(grids[index], value);
      if (numbers === null) return setProblem(`Please enter only numbers in ${name}.`);
      inputs[name] = numbers;
    }
    setProblem("");
    setBusy(true);
    try {
      setSteps(await calculateExample(paperId, position, inputs));
      setIsChanged(false);
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setGrids(original());
    setSteps(example.steps);
    setIsChanged(false);
    setProblem("");
  }

  return (
    <form onSubmit={run} className="flex flex-col gap-4">
      <p className="text-small text-secondary">
        <MathText>{example.about}</MathText> The AI chose these numbers and formulas. They are not
        from the paper. You can change the numbers.
      </p>
      <div className="flex flex-wrap gap-3">
        {example.inputs.map(({ name, label, value }, input) => (
          <fieldset
            key={name}
            disabled={busy}
            className="min-w-0 max-w-full rounded-lg border border-line bg-background p-3"
          >
            <legend className="sr-only">{`${name}: ${label}`}</legend>
            <p aria-hidden="true" className="mb-2 flex justify-between gap-4 text-label">
              <span className="font-mono">
                {name} {describeSize(value) && `(${describeSize(value)})`}
              </span>
              <span className="text-secondary">{label}</span>
            </p>
            <div className="flex flex-col gap-2 overflow-x-auto p-0.5">
              {grids[input].map((cells, row) => (
                <div key={row} className="flex gap-2">
                  {cells.map((cell, column) => (
                    <input
                      key={column}
                      aria-label={`${name}, row ${row + 1}, column ${column + 1}`}
                      inputMode="decimal"
                      maxLength={12}
                      value={cell}
                      onChange={({ target }) => change(input, row, column, target.value)}
                      className="w-16 rounded border border-line bg-surface px-2 py-1 text-center font-mono text-small"
                    />
                  ))}
                </div>
              ))}
            </div>
          </fieldset>
        ))}
      </div>
      <div className="flex justify-between gap-2">
        <Button look="secondary" onClick={reset} disabled={busy}>
          <RotateCcw aria-hidden="true" className="size-4" strokeWidth={1.75} />
          Reset
        </Button>
        <Button type="submit" busy={busy}>
          {!busy && <Play aria-hidden="true" className="size-4" strokeWidth={1.75} />}
          Calculate
        </Button>
      </div>
      <ErrorNote>{problem}</ErrorNote>
      {isChanged && !problem && (
        <p className="text-small text-secondary">
          These results are for the numbers before your change. Press Calculate.
        </p>
      )}
      <ol
        aria-label="Results"
        aria-live="polite"
        className={`overflow-hidden rounded-lg border border-line ${isChanged ? "opacity-50" : ""}`}
      >
        {steps.map(({ name, label, formula, value }, index) => (
          <li
            key={name}
            className={`flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-line px-3 py-2.5 text-small not-first:border-t ${
              index === steps.length - 1 ? "bg-success-soft" : ""
            }`}
          >
            <span className="min-w-0">
              <span className="font-medium">
                Step {index + 1} · {label}
              </span>
              <code className="block break-words font-mono text-label text-secondary">
                {name} = {formula}
              </code>
            </span>
            <span className="ml-auto max-w-full overflow-x-auto whitespace-pre font-mono">
              {formatRows(value).join("\n")}
            </span>
          </li>
        ))}
      </ol>
    </form>
  );
}
