/** Calls from the browser to the PaperLens API. */

import { EventReader } from "./chat";
import { DEMO } from "./demo";

export type Proficiency = "beginner" | "intermediate" | "advanced";

export type Profile = {
  id: string;
  email: string;
  display_name: string;
  /** Null until the user finishes onboarding. */
  proficiency: Proficiency | null;
  interests: string[];
  external_ai_consent: boolean;
  memory_enabled: boolean;
  revision: number;
};

export type ProfileChanges = Partial<
  Pick<Profile, "display_name" | "interests" | "external_ai_consent" | "memory_enabled"> & {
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
  last_read_at: string | null;
  /** The block at the top of the screen when the user stopped reading. */
  read_position: number;
  read_percent: number;
};

export type ArticleBlock = {
  position: number;
  kind:
    | "title"
    | "heading"
    | "paragraph"
    | "list_item"
    | "equation"
    | "table"
    | "figure"
    | "code"
    | "footnote";
  level: number | null;
  text: string;
  caption: string;
  page: number;
  picture: { width: number; height: number } | null;
};

export type Article = { paper: Paper; blocks: ArticleBlock[] };

export type NoteKind = "highlight" | "bookmark" | "note";

export type Note = {
  id: string;
  kind: NoteKind;
  /** The user's own words. Can be empty for highlights and bookmarks. */
  body: string;
  /** Empty when the paper was deleted. */
  paper_id: string | null;
  paper_title: string;
  section: string;
  page: number | null;
  position: number | null;
  start_offset: number | null;
  end_offset: number | null;
  quote: string;
  revision: number;
  created_at: string;
  updated_at: string;
};

export type NewNote = Partial<
  Pick<Note, "body" | "paper_id" | "position" | "start_offset" | "end_offset">
> & { kind: NoteKind };

export type NoteList = { items: Note[]; total: number };

/** A technical term in the article. Offsets count characters, like in notes. */
export type TermMark = { term: string; position: number; start: number; end: number };

export type Explanation = {
  id: string;
  term: string;
  /** Its key in the concept graph. Null for longer texts that the user selected. */
  concept_key: string | null;
  depth: Proficiency;
  definition: string;
  /** Empty when nobody asked for it yet, or when the paper does not say enough. */
  role: string;
  example: string;
  prerequisites: { term: string; reason: string }[];
  /** Passages that "role" is based on. */
  evidence: { position: number; page: number; section: string; quote: string }[];
  model: string;
  created_at: string;
};

/** What the user said about a concept. There are none while the learning memory is off. */
export type SavedStatus = { key: string; status: ConceptStatus; needs_review: boolean };
export type Concepts = {
  marks: TermMark[];
  explanations: Explanation[];
  statuses: SavedStatus[];
};

/** Where to look for answers: only in this paper, or also in other papers. */
export type ChatMode = "paper" | "sources";
export type ChatStage = "searching" | "rephrasing" | "looking_outside" | "writing";
export type SelectedPassage = { position: number; quote: string };

export type Source = {
  /** The 1 in the mark "[C1]" in the answer. */
  number: number;
  kind: "paper" | "library" | "arxiv";
  title: string;
  paper_id: string | null;
  arxiv_id: string | null;
  section: string;
  page: number | null;
  position: number | null;
  quote: string;
};

export type Turn = {
  id: string;
  conversation_id: string;
  question: string;
  passage: SelectedPassage | null;
  mode: ChatMode;
  status: "writing" | "complete" | "not_found" | "stopped" | "failed";
  answer: string;
  sources: Source[];
  follow_ups: string[];
  problem: string | null;
  model: string | null;
};

export type Conversation = { id: string; title: string; updated_at: string };

export type ChatEvent =
  | { type: "accepted" | "done"; turn: Turn }
  | { type: "stage"; stage: ChatStage }
  | { type: "text"; text: string };

export type SummaryItem = {
  topic: string;
  /** Empty when nothing was found about this topic. */
  text: string;
  sources: { section: string; page: number; position: number }[];
};
export type SummaryPart = {
  part: string;
  items: SummaryItem[];
  /** How many percent of a section the AI has read. */
  coverage: number;
  model: string;
  created_at: string;
  is_outdated: boolean;
};
export type SummarySection = { part: string; title: string; page: number; position: number };
export type Summary = { parts: SummaryPart[]; sections: SummarySection[] };

/** Text can have LaTeX between $ signs. Fields called "latex" have only LaTeX. */
export type EquationPlace = { section: string; page: number; position: number };
export type EquationExplanation = {
  /** How the AI read the equation. Empty if it could not. */
  latex: string;
  unreadable: string;
  /** False if the AI only had the text of the PDF. */
  from_picture: boolean;
  summary: string;
  simple: string;
  intuition: string;
  symbols: {
    latex: string;
    meaning: string;
    size: string;
    value: string;
    place: EquationPlace | null;
  }[];
  steps: { title: string; text: string }[];
  prerequisites: string[];
};
export type EquationDerivation = {
  kind: "derivation" | "definition";
  note: string;
  assumptions: string[];
  /** Steps without a place were added by the AI. */
  steps: { latex: string; reason: string; place: EquationPlace | null }[];
  skipped: string;
};
export type Numbers = number | number[] | number[][];
export type ExampleStep = { name: string; label: string; formula: string; value: Numbers };
export type EquationExample = {
  about: string;
  inputs: { name: string; label: string; value: Numbers }[];
  steps: ExampleStep[];
};
type Written = { model: string; created_at: string; is_outdated: boolean };
export type EquationPart = Written &
  (
    | { part: "explanation"; content: EquationExplanation }
    | { part: "derivation"; content: EquationDerivation }
    | { part: "example"; content: EquationExample }
  );
export type EquationPartName = EquationPart["part"];

export type Figure = {
  position: number;
  kind: "figure" | "table";
  /** "Figure 2", or empty if the paper gives it no number. */
  label: string;
  /** 1, 2, ... if several pictures share one caption. */
  part: number;
  caption: string;
  section: string;
  page: number;
  text: string;
  picture: { width: number; height: number } | null;
};
export type PaperFigures = { title: string; arxiv_id: string | null; figures: Figure[] };
export type FigureAnalysis = {
  kind: "diagram" | "chart" | "table" | "image";
  /** False if the AI only had the caption and the text. */
  from_picture: boolean;
  overview: string;
  purpose: string;
  how_to_read: string;
  unreadable: string;
  parts: { name: string; role: string; place: EquationPlace | null }[];
  /** Confirmed: all its numbers are also in the text of the paper. Null without numbers. */
  findings: { text: string; is_confirmed: boolean | null }[];
  concepts: string[];
};
export type FigureQuestion = {
  id: string;
  question: string;
  answer: {
    text: string;
    from_picture: boolean;
    is_confirmed: boolean | null;
    places: EquationPlace[];
  };
  model: string;
  created_at: string;
};
type FigureAnalysisPart = Written & {
  content: FigureAnalysis;
  equations: (EquationPlace & { number: string })[];
};
export type FigureContent = {
  mentions: (EquationPlace & { text: string })[];
  analysis: FigureAnalysisPart | null;
  questions: FigureQuestion[];
};

export type SearchDomain = "all" | "learning" | "language" | "vision" | "retrieval";
export type SearchFilters = {
  domain: SearchDomain;
  source: "arxiv" | "openalex" | null;
  year_from: number | null;
  only_open: boolean;
};
export type FoundPaper = {
  title: string;
  authors: string[];
  author_count: number;
  year: number | null;
  venue: string;
  abstract: string;
  /** A sentence from the abstract that fits the search. */
  reason: string;
  sources: ("arxiv" | "openalex")[];
  arxiv_id: string | null;
  openalex_id: string | null;
  citations: number | null;
  is_open: boolean;
  link: string;
  /** The user's own copy. */
  paper_id: string | null;
};
export type FoundPapers = { papers: FoundPaper[]; problems: string[]; has_more: boolean };
export type RelatedTo = { paper_id: string } | { openalex_id: string } | { arxiv_id: string };
export type Related = {
  title: string;
  foundations: FoundPaper[];
  references: FoundPaper[];
  cited_by: FoundPaper[];
  similar: FoundPaper[];
  reference_count: number;
  problems: string[];
};

/** A place in one of the compared papers, which are numbered 1, 2, ... */
export type PaperPlace = EquationPlace & { paper: number };
export type ComparisonPoint = { title: string; text: string; places: PaperPlace[] };
export type Benchmark = {
  dataset: string;
  metric: string;
  results: { paper: number; value: string }[];
};
export type ComparedPaper = {
  number: number;
  /** Null after the paper was deleted. */
  paper_id: string | null;
  title: string;
  name: string;
  authors: string[];
  arxiv_id: string | null;
  /** "2017-06", only known for papers from arXiv. */
  published: string | null;
  items: SummaryItem[];
  missing_parts: string[];
};
export type ComparisonQuestion = {
  id: string;
  question: string;
  answer: {
    text: string;
    was_found: boolean;
    sources: (PaperPlace & { number: number; quote: string })[];
    not_cited: number[];
  };
  model: string;
  created_at: string;
};
export type Comparison = {
  id: string;
  created_at: string;
  papers: ComparedPaper[];
  analysis: {
    content: {
      similarities: ComparisonPoint[];
      differences: ComparisonPoint[];
      conflicts: ComparisonPoint[];
      benchmarks: Benchmark[];
      conclusion: ComparisonPoint | null;
    };
    model: string;
    written_at: string;
    is_outdated: boolean;
  } | null;
  questions: ComparisonQuestion[];
};
export type ListedComparison = {
  id: string;
  created_at: string;
  is_written: boolean;
  papers: { title: string; is_deleted: boolean }[];
};

export type ConceptStatus = "unknown" | "learning" | "understood";
/** "list": our own list. "paper": a sentence of a paper. "ai": without a source. */
export type ConnectionOrigin = "list" | "paper" | "ai";
export type NamedConcept = {
  key: string;
  name: string;
  status: ConceptStatus;
  /** "Understood", but the user said so more than 30 days ago. */
  needs_review: boolean;
};
export type ShownConcept = NamedConcept & { subject: string; is_in_papers: boolean };
/** For "needs", "first" is what to learn first, and "then" builds on it. */
export type ShownEdge = {
  first: string;
  then: string;
  kind: "needs" | "related";
  origin: ConnectionOrigin;
};
export type GraphPaper = { paper_id: string; title: string; can_link: boolean };
export type ConceptGraph = {
  concepts: ShownConcept[];
  edges: ShownEdge[];
  total: number;
  papers: GraphPaper[];
  subjects: string[];
  names: NamedConcept[];
};
export type GraphFilters = {
  around?: string;
  paper_id?: string;
  subject?: string;
  status?: string;
};
export type ConceptConnection = {
  concept: NamedConcept;
  origin: ConnectionOrigin;
  proofs: (EquationPlace & { text: string; paper_id: string | null; title: string })[];
};
export type LearningPath = {
  steps: { concept: NamedConcept; reason: string | null; is_certain: boolean }[];
  skipped: string[];
  loops: [string, string][];
};
export type ConceptDetail = NamedConcept & {
  subject: string;
  meaning: string;
  is_meaning_by_ai: boolean;
  needs: ConceptConnection[];
  leads_to: ConceptConnection[];
  related: ConceptConnection[];
  papers: (EquationPlace & { paper_id: string; title: string; count: number })[];
  path: LearningPath;
};

export type MemoryNote = { id: string; text: string; changed_at: string };
export type RememberedConcept = NamedConcept & { changed_at: string };
export type Memory = { notes: MemoryNote[]; concepts: RememberedConcept[] };

export type Statement = { text: string; places: EquationPlace[] };
export type CodeStep = Statement & {
  key: string;
  title: string;
  /** Added by the user, so the roadmap says nothing about it. */
  is_own: boolean;
};
export type CodeGuide = {
  overview: Statement;
  steps: Statement[];
  pseudocode: string[];
  /** Without a place, the size is only an example. */
  symbols: { name: string; size: number; meaning: string; place: EquationPlace | null }[];
  /** "example" is empty if the backend could not calculate it. */
  shapes: { name: string; shape: string; example: string; role: string }[];
  concepts: string[];
  code: string;
  /** The passages behind marks like [C2] in the code. */
  sources: (EquationPlace & { number: number; quote: string })[];
  assumptions: string[];
  /** What the check still found after the last correction. */
  mistakes: { line: number; text: string }[];
  corrections: number;
  equations: (EquationPlace & { number: string })[];
  figures: (EquationPlace & { label: string })[];
};
export type CodeValidation = {
  experiments: {
    title: string;
    task: string;
    dataset: string;
    metric: string;
    paper_result: Statement | null;
    expectation: string;
  }[];
  missing: string[];
  hardware: Statement | null;
  small_version: string;
};
export type Repository = {
  name: string;
  url: string;
  /** The authors call it their own code. */
  is_official: boolean;
  found_in: "paper" | "arxiv";
  quote: string;
  place: EquationPlace | null;
  state: "found" | "missing" | "unchecked";
  description: string;
  stars: number | null;
  license: string;
  is_archived: boolean;
};
export type CodeRoadmapPart = Written & { content: { steps: CodeStep[] } };
export type CodeGuidePart = Written & { step: string; content: CodeGuide };
export type CodeValidationPart = Written & { content: CodeValidation };
export type RepositoriesPart = { created_at: string; content: { items: Repository[] } };
export type PaperCode = {
  title: string;
  arxiv_id: string | null;
  roadmap: CodeRoadmapPart | null;
  guides: CodeGuidePart[];
  validation: CodeValidationPart | null;
  repositories: RepositoriesPart | null;
};
export type GuideStage = "finding" | "planning" | "looking_up" | "writing" | "checking" | "fixing";
export type GuideEvent =
  | { type: "stage"; stage: GuideStage }
  | { type: "text"; text: string }
  | { type: "done"; guide: CodeGuidePart }
  | { type: "failed"; code: string; message: string };

export type PaperList = { items: Paper[]; total: number };
export type AddedPaper = { paper: Paper; already_existed: boolean };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    /** Seconds until it makes sense to try again, if the server knows. */
    readonly retryAfter: number | null = null,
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

/** Signs the visitor in to a new guest account, only on the demo website. */
export function startDemo() {
  return send<Profile>("POST", "/demo");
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

export async function importPaper(arxiv: string) {
  const added = await sendSignedIn<AddedPaper>("POST", "/papers/import", { arxiv });
  if (DEMO && !added.already_existed) {
    // Nobody has to wait for this: the paper can already be read. If it fails, the first
    // question does it.
    void sendSignedIn("POST", `/papers/${added.paper.id}/search-index`).catch(() => {});
  }
  return added;
}

type ListOptions = { search?: string; limit?: number; offset?: number };

export function listPapers(options: ListOptions & { status?: string; sort?: "added" | "read" }) {
  return sendSignedIn<PaperList>("GET", `/papers?${toQuery(options)}`);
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

export function getArticle(id: string) {
  return sendSignedIn<Article>("GET", `/papers/${encodeURIComponent(id)}/article`);
}

export function saveProgress(id: string, position: number, percent: number) {
  return sendSignedIn<void>("PUT", `/papers/${id}/progress`, { position, percent });
}

export function listNotes(options: ListOptions & { paper_id?: string; show?: string }) {
  return sendSignedIn<NoteList>("GET", `/notes?${toQuery(options)}`);
}

export function createNote(note: NewNote) {
  return sendSignedIn<Note>("POST", "/notes", note);
}

export function updateNote(note: Note, body: string) {
  return sendSignedIn<Note>("PATCH", `/notes/${note.id}`, {
    expected_revision: note.revision,
    body,
  });
}

export function deleteNote(id: string) {
  return sendSignedIn<void>("DELETE", `/notes/${id}`);
}

/** Terms to mark in the article, and the explanations that were already made. */
export function getConcepts(paperId: string) {
  return sendSignedIn<Concepts>("GET", `/papers/${encodeURIComponent(paperId)}/concepts`);
}

export function explain(request: {
  paper_id: string;
  term: string;
  position: number | null;
  depth: Proficiency;
}) {
  return sendSignedIn<Explanation>("POST", "/explanations", request);
}

/** Asks the AI what the paper uses the term for. */
export function explainRole(id: string) {
  return sendSignedIn<Explanation>("POST", `/explanations/${id}/role`);
}

export function reportExplanation(id: string) {
  return sendSignedIn<void>("POST", `/explanations/${id}/report`);
}

export function hideTerm(paperId: string, term: string) {
  return sendSignedIn<void>("POST", `/papers/${paperId}/hidden-terms`, { term });
}

export function listConversations(paperId: string) {
  return sendSignedIn<{ items: Conversation[] }>("GET", `/papers/${paperId}/conversations`);
}

export function getConversation(id: string) {
  return sendSignedIn<Conversation & { turns: Turn[] }>("GET", `/conversations/${id}`);
}

export function deleteConversation(id: string) {
  return sendSignedIn<void>("DELETE", `/conversations/${id}`);
}

type Question = {
  id: string;
  conversation_id: string | null;
  question: string;
  mode: ChatMode;
  passage: SelectedPassage | null;
};

/** Reports the answer while it is being written. Abort the signal to stop it. */
export async function askQuestion(
  paperId: string,
  question: Question,
  onEvent: (event: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  await stream(`/papers/${paperId}/questions`, question, onEvent, signal);
}

/** Passes on "server-sent events" until the last one, which is "done" or "failed". */
async function stream<Event extends { type: string }>(
  path: string,
  body: object,
  onEvent: (event: Event) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await renewIfNeeded(() => request("POST", path, body, signal));
  const reader = response.body?.pipeThrough(new TextDecoderStream()).getReader();
  const events = new EventReader<Event>();
  let isDone = false;
  try {
    while (reader) {
      const { done, value } = await reader.read();
      if (done) break;
      for (const event of events.read(value)) {
        onEvent(event);
        isDone ||= event.type === "done" || event.type === "failed";
      }
    }
  } catch {
    throw unreachable();
  }
  if (!isDone) throw unreachable();
}

export function getSummary(paperId: string) {
  return sendSignedIn<Summary>("GET", `/papers/${encodeURIComponent(paperId)}/summary`);
}

export function summarize(paperId: string, part: string, replace: boolean) {
  return sendSignedIn<SummaryPart>("POST", `/papers/${paperId}/summary`, { part, replace });
}

/** The parts that were already written. */
export function getEquation(paperId: string, position: number) {
  return sendSignedIn<{ parts: EquationPart[] }>("GET", `/papers/${paperId}/equations/${position}`);
}

export function writeEquationPart(
  paperId: string,
  position: number,
  part: EquationPartName,
  replace: boolean,
) {
  const path = `/papers/${paperId}/equations/${position}`;
  return sendSignedIn<EquationPart>("POST", path, { part, replace });
}

export function calculateExample(
  paperId: string,
  position: number,
  inputs: Record<string, Numbers>,
) {
  const path = `/papers/${paperId}/equations/${position}/calculate`;
  return sendSignedIn<ExampleStep[]>("POST", path, { inputs });
}

export function getFigures(paperId: string) {
  return sendSignedIn<PaperFigures>("GET", `/papers/${encodeURIComponent(paperId)}/figures`);
}

/** What the paper says about a figure, and what the AI has already written. */
export function getFigure(paperId: string, position: number) {
  return sendSignedIn<FigureContent>("GET", `/papers/${paperId}/figures/${position}`);
}

export function analyzeFigure(paperId: string, position: number, replace: boolean) {
  const path = `/papers/${paperId}/figures/${position}`;
  return sendSignedIn<FigureAnalysisPart>("POST", path, { replace });
}

export function askAboutFigure(paperId: string, position: number, question: string) {
  const path = `/papers/${paperId}/figures/${position}/questions`;
  return sendSignedIn<FigureQuestion>("POST", path, { question });
}

/** Everything about building the paper that was already written. */
export function getCode(paperId: string) {
  return sendSignedIn<PaperCode>("GET", `/papers/${encodeURIComponent(paperId)}/code`);
}

/** Replacing a roadmap also deletes its guides. */
export function writeCodeRoadmap(paperId: string, replace: boolean) {
  return sendSignedIn<CodeRoadmapPart>("POST", `/papers/${paperId}/code/roadmap`, { replace });
}

export function addCodeStep(paperId: string, title: string) {
  return sendSignedIn<CodeRoadmapPart>("POST", `/papers/${paperId}/code/steps`, { title });
}

export function writeCodeValidation(paperId: string, replace: boolean) {
  return sendSignedIn<CodeValidationPart>("POST", `/papers/${paperId}/code/validation`, { replace });
}

export function findRepositories(paperId: string) {
  return sendSignedIn<RepositoriesPart>("POST", `/papers/${paperId}/code/repositories`);
}

/** Reports the guide while it is being written. Abort the signal to stop it. */
export function writeCodeGuide(
  paperId: string,
  step: string,
  replace: boolean,
  onEvent: (event: GuideEvent) => void,
  signal: AbortSignal,
) {
  return stream(`/papers/${paperId}/code/guides`, { step, replace }, onEvent, signal);
}

export function searchPapers(question: string, filters: SearchFilters, page: number) {
  return sendSignedIn<FoundPapers>("POST", "/discovery/search", { question, ...filters, page });
}

/** OpenAlex does not always know that a paper is also on arXiv. */
export function findArxivCopy(title: string, first_author: string) {
  const body = { title, first_author };
  return sendSignedIn<{ arxiv_id: string | null }>("POST", "/discovery/arxiv-copy", body);
}

export function findRelated(paper: RelatedTo) {
  return sendSignedIn<Related>("GET", `/discovery/related?${toQuery(paper)}`);
}

export function listComparisons() {
  return sendSignedIn<{ items: ListedComparison[] }>("GET", "/comparisons");
}

/** Opens the saved comparison if these papers were already compared. */
export function startComparison(paperIds: string[]) {
  return sendSignedIn<Comparison>("POST", "/comparisons", { paper_ids: paperIds });
}

export function getComparison(id: string) {
  return sendSignedIn<Comparison>("GET", `/comparisons/${encodeURIComponent(id)}`);
}

export function deleteComparison(id: string) {
  return sendSignedIn<void>("DELETE", `/comparisons/${id}`);
}

export function writeComparison(id: string, replace: boolean) {
  return sendSignedIn<Comparison>("POST", `/comparisons/${id}/analysis`, { replace });
}

export function askAcrossPapers(id: string, question: string) {
  return sendSignedIn<ComparisonQuestion>("POST", `/comparisons/${id}/questions`, { question });
}

export function getGraph(filters: GraphFilters) {
  return sendSignedIn<ConceptGraph>("GET", `/graph?${toQuery(filters)}`);
}

export function getConcept(key: string) {
  return sendSignedIn<ConceptDetail>("GET", `/graph/concept?${toQuery({ key })}`);
}

export function setConceptStatus(key: string, status: ConceptStatus) {
  return sendSignedIn<void>("PUT", "/graph/status", { key, status });
}

export function findConceptLinks(paper_id: string) {
  return sendSignedIn<{ found: number }>("POST", "/graph/links", { paper_id });
}

export function getMemory() {
  return sendSignedIn<Memory>("GET", "/memory");
}

export function addMemoryNote(text: string) {
  return sendSignedIn<MemoryNote>("POST", "/memory/notes", { text });
}

export function changeMemoryNote(id: string, text: string) {
  return sendSignedIn<MemoryNote>("PUT", `/memory/notes/${id}`, { text });
}

export function deleteMemoryNote(id: string) {
  return sendSignedIn<void>("DELETE", `/memory/notes/${id}`);
}

export function resetMemory() {
  return sendSignedIn<void>("POST", "/memory/reset");
}

/** Leaves out empty options. */
function toQuery(options: Record<string, string | number | undefined>): URLSearchParams {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(options)) if (value) query.set(name, String(value));
  return query;
}

/** A message that is safe to show for anything that was thrown. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** The access cookie lasts 15 minutes. When it runs out, renew it once and try again. */
async function renewIfNeeded<T>(action: () => Promise<T>): Promise<T> {
  try {
    return await action();
  } catch (error) {
    if (!isSignedOut(error)) throw error;
    await renewSession();
    return action();
  }
}

function sendSignedIn<T>(method: string, path: string, body?: object): Promise<T> {
  return renewIfNeeded(() => send<T>(method, path, body));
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
  // Adding a paper can take a while: a large file, or a download from arXiv.
  const signal = AbortSignal.timeout(/^\/(papers|discovery|comparisons|graph)/.test(path) ? 120_000 : 20_000);
  const response = await request(method, path, body, signal);
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (data === null) throw new ApiError(response.status, "BAD_RESPONSE", "Something went wrong. Please try again.");
  return data as T;
}

/** Returns the response if it is a good one, and throws an ApiError if not. */
async function request(
  method: string,
  path: string,
  body: object | undefined,
  signal: AbortSignal,
): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      cache: "no-store",
      ...describeBody(body),
      signal,
    });
  } catch {
    throw unreachable();
  }
  if (!response.ok) throw toApiError(response.status, await response.json().catch(() => null));
  return response;
}

function unreachable(): ApiError {
  return new ApiError(0, "UNREACHABLE", "Cannot reach PaperLens AI. Check your connection and try again.");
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
    const wait = "retry_after" in data ? data.retry_after : null;
    const retryAfter = typeof wait === "number" ? wait : null;
    return new ApiError(status, String(data.code), String(data.message), retryAfter);
  }
  // Not from our API: for example, the web server could not reach the backend.
  return new ApiError(status, "UNAVAILABLE", "PaperLens AI is not available right now. Please try again soon.");
}
