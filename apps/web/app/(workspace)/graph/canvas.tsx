"use client";

import "@xyflow/react/dist/style.css";
import {
  Background,
  Controls,
  type Edge,
  Handle,
  MarkerType,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
} from "@xyflow/react";
import { useMemo } from "react";
import { StatusLabel } from "@/components/status-label";
import type { ConceptGraph, ShownConcept } from "@/lib/api";
import { capitalize, layOut, NODE } from "@/lib/graph";

type ConceptNode = Node<
  { concept: ShownConcept; isSelected: boolean; onSelect: (key: string) => void },
  "concept"
>;

const NODE_TYPES = { concept: ConceptBox };
const FIT = { padding: "5%", maxZoom: 1 } as const;
const LINE = "var(--color-line-strong)";
const STRONG_LINE = "var(--color-accent)";

type CanvasProps = {
  graph: ConceptGraph;
  selected: string | null;
  onSelect: (key: string) => void;
};

export function Canvas({ graph, selected, onSelect }: CanvasProps) {
  const { concepts } = graph;
  // Too many lines hide the order, so "related" is only drawn for the selected concept.
  const order = useMemo(() => graph.edges.filter(({ kind }) => kind === "needs"), [graph.edges]);
  const edges = useMemo(
    () =>
      graph.edges.filter(
        ({ first, then, kind }) => kind === "needs" || first === selected || then === selected,
      ),
    [graph.edges, selected],
  );
  const places = useMemo(() => layOut(concepts, order), [concepts, order]);

  const nodes = useMemo(
    () =>
      concepts.map(
        (concept): ConceptNode => ({
          id: concept.key,
          type: "concept",
          position: places.get(concept.key)!,
          ...NODE,
          zIndex: 2, // In front of all lines.
          data: { concept, isSelected: concept.key === selected, onSelect },
        }),
      ),
    [concepts, places, selected, onSelect],
  );
  const lines = useMemo(
    () =>
      edges.map(({ first, then, kind, origin }): Edge => {
        const isStrong = selected === first || selected === then;
        const color = isStrong ? STRONG_LINE : LINE;
        // A line starts at the top of the lower box and ends at the bottom of the upper one.
        const isUp = places.get(first)!.y >= places.get(then)!.y;
        const [source, target] = kind === "needs" || isUp ? [first, then] : [then, first];
        return {
          id: `${first}>${then}`,
          source,
          target,
          zIndex: isStrong ? 1 : 0,
          markerEnd: kind === "needs" ? { type: MarkerType.ArrowClosed, color } : undefined,
          style: {
            stroke: color,
            strokeWidth: isStrong ? 2 : 1.25,
            strokeDasharray: origin === "ai" ? "5 4" : undefined,
          },
        };
      }),
    [edges, places, selected],
  );

  return (
    <ReactFlow
      // Other concepts are a new picture, which must fit on the screen again.
      key={concepts.map(({ key }) => key).join()}
      nodes={nodes}
      edges={lines}
      nodeTypes={NODE_TYPES}
      forceColorMode="light"
      fitView
      fitViewOptions={FIT}
      minZoom={0.2}
      maxZoom={2}
      nodesDraggable={false}
      nodesConnectable={false}
      nodesFocusable={false}
      edgesFocusable={false}
      elementsSelectable={false}
      zoomOnScroll={false}
      preventScrolling={false}
    >
      <Background gap={20} color="var(--color-line-strong)" />
      <Controls position="top-right" showInteractive={false} fitViewOptions={FIT} />
    </ReactFlow>
  );
}

function ConceptBox({ data: { concept, isSelected, onSelect } }: NodeProps<ConceptNode>) {
  return (
    <>
      <Handle type="target" position={Position.Bottom} className="!invisible" />
      <button
        type="button"
        aria-pressed={isSelected}
        onClick={() => onSelect(concept.key)}
        title={capitalize(concept.name)}
        style={NODE}
        className={`nopan pointer-events-auto flex flex-col justify-center gap-1 rounded-lg border px-3 text-left hover:border-accent ${
          isSelected ? "border-accent bg-highlight" : "border-line-strong bg-surface"
        } ${concept.is_in_papers ? "" : "border-dashed"}`}
      >
        <span className="w-full truncate text-label">{capitalize(concept.name)}</span>
        <StatusLabel status={concept.status} needsReview={concept.needs_review} />
      </button>
      <Handle type="source" position={Position.Top} className="!invisible" />
    </>
  );
}
