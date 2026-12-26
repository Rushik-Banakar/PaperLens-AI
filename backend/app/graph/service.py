"""Rules for the concept graph. It is put together again for each request.

It joins three sources: our hand-written list, the user's own papers, and what the AI said in
saved explanations. Everything except the list is private to the user.
"""

from dataclasses import asdict
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.ai import gateway
from app.concepts.models import Explanation, HiddenTerm
from app.concepts.terms import glossary, simplify
from app.core.errors import AppError
from app.graph import finder, prompt
from app.graph.building import Edge, Graph, PaperMention, Proof, Status
from app.graph.models import ConceptStatus, PaperConcepts
from app.graph.taxonomy import known_concepts
from app.infrastructure.database import owner_session
from app.papers.models import Block, Paper
from app.papers.service import get_article

TIMEOUT = 25
MAX_WORDS = 5  # A longer "term" is a sentence that the user selected, and not a concept.


def load(user_id: UUID) -> tuple[Graph, list[tuple[Paper, PaperConcepts]]]:
    papers = _load_papers(user_id)
    with owner_session(user_id) as db:
        explanations = db.scalars(
            select(Explanation)
            .where(Explanation.owner_id == user_id, Explanation.reported_at.is_(None))
            .order_by(Explanation.created_at.desc())
        ).all()
        statuses = db.scalars(select(ConceptStatus).where(ConceptStatus.owner_id == user_id)).all()
        hidden = db.execute(
            select(HiddenTerm.paper_id, HiddenTerm.term_key).where(HiddenTerm.owner_id == user_id)
        ).all()
    hidden_terms = {(row.paper_id, row.term_key) for row in hidden}

    graph = Graph()
    for paper, found in papers:
        for item in found.concepts:
            mention = finder.Mention(**item)
            if (paper.id, mention.key) not in hidden_terms:
                graph.add(mention.key, mention.name).papers.append(
                    PaperMention(
                        paper.id,
                        paper.title,
                        mention.count,
                        mention.section,
                        mention.page,
                        mention.position,
                    )
                )
        for link in found.links or []:
            proof = Proof(
                link["quote"],
                paper.id,
                paper.title,
                link["section"],
                link["page"],
                link["position"],
            )
            graph.connect(Edge(link["first"], link["then"], link["kind"], "paper", [proof]))
    for explanation in explanations:
        _add_explanation(graph, explanation)
    for row in statuses:
        if row.key in graph.concepts:
            graph.concepts[row.key].status = row.status
    return graph, papers


def set_status(user_id: UUID, key: str, status: Status) -> None:
    """The only place that changes what a user knows."""
    find_concept(load(user_id)[0], key)
    with owner_session(user_id) as db:
        if status == "unknown":
            row = db.get(ConceptStatus, (user_id, key))
            if row:
                db.delete(row)
            return
        changed = {"status": status, "changed_at": func.now()}
        db.execute(
            insert(ConceptStatus)
            .values(owner_id=user_id, key=key, **changed)
            .on_conflict_do_update(index_elements=["owner_id", "key"], set_=changed)
        )


def find_concept(graph: Graph, key: str):
    if key not in graph.concepts:
        raise AppError(404, "CONCEPT_NOT_FOUND", "This concept is not in your graph.")
    return graph.concepts[key]


def find_links(user_id: UUID, paper_id: UUID) -> int:
    """Let the AI read sentences with two concepts. Each paper needs this only once."""
    paper, rows = get_article(user_id, paper_id)
    with gateway.one_at_a_time(user_id, "links", "Another paper is still being read."):
        found = next((row for p, row in _load_papers(user_id) if p.id == paper_id), None)
        if found is None:
            raise _paper_not_found()
        if found.links is not None:
            return len(found.links)
        gateway.check_allowed(user_id)
        keys = {item["key"] for item in found.concepts}
        sentences = finder.find_sentences([row[0] for row in rows], keys)
        links, model = [], None
        if sentences:
            answer, model = gateway.ask(
                user_id,
                "concept_links",
                prompt.INSTRUCTIONS,
                prompt.content(paper.title, sentences),
                prompt.Answer,
                timeout=TIMEOUT,
            )
            links = _check(answer, sentences)
        with owner_session(user_id) as db:
            row = db.get(PaperConcepts, paper_id)
            if row is None:  # The paper was deleted in the meantime.
                raise _paper_not_found()
            row.links, row.model, row.linked_at = links, model, func.now()
        return len(links)


def _check(answer: prompt.Answer, sentences: list[finder.Sentence]) -> list[dict]:
    """The AI only sorts sentences that we chose, so it cannot invent a concept or a quote."""
    relations = {link.number: link.relation for link in answer.links}
    links = []
    for number, sentence in enumerate(sentences, start=1):
        relation = relations.get(number, "none")
        if relation == "none":
            continue
        first, then = simplify(sentence.first), simplify(sentence.second)
        if relation == "a_needs_b":
            first, then = then, first
        # "The decoder uses attention" does not mean that you must learn attention first. If
        # our own list describes a concept, it already names everything the concept needs.
        known = known_concepts().get(then)
        is_needed = relation != "related" and not (known and known.meaning)
        links.append(
            {
                "first": first,
                "then": then,
                "kind": "needs" if is_needed else "related",
                "quote": sentence.quote,
                "section": sentence.section,
                "page": sentence.page,
                "position": sentence.position,
            }
        )
    return links


def _add_explanation(graph: Graph, explanation: Explanation) -> None:
    if len(explanation.term_key.split()) > MAX_WORDS:
        return
    concept = graph.add(explanation.term_key, explanation.term)
    if not concept.meaning:
        concept.meaning, concept.is_meaning_by_ai = explanation.definition, True
    for item in explanation.prerequisites:
        name = glossary().resolve(item["term"])
        key = simplify(name)
        if key and len(key.split()) <= MAX_WORDS:
            graph.add(key, name)
            proof = Proof(item["reason"], explanation.paper_id)
            graph.connect(Edge(key, concept.key, "needs", "ai", [proof]))


def _load_papers(user_id: UUID) -> list[tuple[Paper, PaperConcepts]]:
    """All readable papers. The concepts of a new paper are found and saved now."""
    query = (
        select(Paper, PaperConcepts)
        .outerjoin(PaperConcepts, PaperConcepts.paper_id == Paper.id)
        .where(Paper.owner_id == user_id, Paper.status.in_(("ready", "partial")))
        .order_by(Paper.created_at.desc())
    )
    with owner_session(user_id) as db:
        rows = [tuple(row) for row in db.execute(query)]
    is_new = {p.id for p, found in rows if found is None or found.version != finder.VERSION}
    if not is_new:
        return rows
    for paper_id in is_new:
        _find_and_save(user_id, paper_id)
    with owner_session(user_id) as db:
        return [tuple(row) for row in db.execute(query) if row[1] is not None]


def _find_and_save(user_id: UUID, paper_id: UUID) -> None:
    with owner_session(user_id) as db:
        blocks = db.scalars(
            select(Block)
            .where(Block.owner_id == user_id, Block.paper_id == paper_id)
            .order_by(Block.position)
        ).all()
    values = {
        "version": finder.VERSION,
        "concepts": [asdict(mention) for mention in finder.find_concepts(list(blocks))],
    }
    try:
        with owner_session(user_id) as db:
            db.execute(
                insert(PaperConcepts)
                .values(paper_id=paper_id, owner_id=user_id, **values)
                .on_conflict_do_update(index_elements=["paper_id"], set_=values)
            )
    except IntegrityError:
        pass  # The paper was deleted in the meantime.


def _paper_not_found() -> AppError:
    return AppError(404, "PAPER_NOT_FOUND", "This paper does not exist or was deleted.")
