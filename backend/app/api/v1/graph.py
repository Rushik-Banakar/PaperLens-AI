"""The concept graph of all papers of a user."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies import SignedInUser
from app.graph import service, taxonomy
from app.graph.building import Concept, Edge, Graph, Status
from app.graph.schemas import (
    ConceptResponse,
    Connection,
    GraphPaper,
    GraphResponse,
    Key,
    LinksRequest,
    LinksResponse,
    MentionResponse,
    NamedConcept,
    PathResponse,
    ProofResponse,
    ShownConcept,
    ShownEdge,
    StatusRequest,
    StepResponse,
)

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("")
def get_graph(
    user: SignedInUser,
    around: Annotated[Key | None, Query()] = None,
    paper_id: UUID | None = None,
    subject: Annotated[str | None, Query(max_length=100)] = None,
    status: Status | None = None,
) -> GraphResponse:
    """The concepts around one concept, or the most important ones that match the filters."""
    graph, papers = service.load(user.id)

    def is_wanted(concept: Concept) -> bool:
        return (
            (paper_id is None or any(paper.paper_id == paper_id for paper in concept.papers))
            and subject in (None, concept.subject)
            and status in (None, concept.status)
        )

    if around is not None:
        service.find_concept(graph, around)
        keys, total = graph.around(around)
    else:
        keys, total = graph.overview(is_wanted)
    shown = [graph.concepts[key] for key in keys]
    return GraphResponse(
        concepts=[
            ShownConcept(
                key=c.key,
                name=c.name,
                status=c.status,
                needs_review=c.needs_review,
                subject=c.subject,
                is_in_papers=bool(c.papers),
            )
            for c in shown
        ],
        edges=[ShownEdge.model_validate(edge) for edge in graph.edges_between(keys)],
        total=total,
        papers=[
            GraphPaper(paper_id=paper.id, title=paper.title, can_link=found.links is None)
            for paper, found in papers
        ],
        subjects=taxonomy.subjects(),
        names=sorted(
            (NamedConcept.model_validate(c) for c in graph.concepts.values()),
            key=lambda concept: concept.name.lower(),
        ),
    )


@router.get("/concept")
def get_concept(user: SignedInUser, key: Annotated[Key, Query()]) -> ConceptResponse:
    """Opening a concept never changes its status."""
    graph, _ = service.load(user.id)
    return _to_response(graph, service.find_concept(graph, key))


@router.put("/status", status_code=status.HTTP_204_NO_CONTENT)
def set_status(user: SignedInUser, request: StatusRequest) -> None:
    service.set_status(user.id, request.key, request.status)


@router.post("/links")
def find_links(user: SignedInUser, request: LinksRequest) -> LinksResponse:
    """Asks the AI model once for each paper how its concepts are connected."""
    return LinksResponse(found=service.find_links(user.id, request.paper_id))


def _to_response(graph: Graph, concept: Concept) -> ConceptResponse:
    def name(key: str) -> NamedConcept:
        return NamedConcept.model_validate(graph.concepts[key])

    def connections(edges: list[Edge]) -> list[Connection]:
        return [
            Connection(
                concept=name(edge.then if edge.first == concept.key else edge.first),
                origin=edge.origin,
                proofs=[ProofResponse.model_validate(proof) for proof in edge.proofs],
            )
            for edge in edges
        ]

    path = graph.path_to(concept.key)
    papers = sorted(concept.papers, key=lambda paper: -paper.count)
    return ConceptResponse(
        key=concept.key,
        name=concept.name,
        status=concept.status,
        needs_review=concept.needs_review,
        subject=concept.subject,
        meaning=concept.meaning,
        is_meaning_by_ai=concept.is_meaning_by_ai,
        needs=connections(graph.needs(concept.key)),
        leads_to=connections(graph.leads_to(concept.key)),
        related=connections(graph.related(concept.key)),
        papers=[MentionResponse.model_validate(paper) for paper in papers],
        path=PathResponse(
            steps=[
                StepResponse(
                    concept=name(step.key),
                    reason=step.reason and graph.concepts[step.reason].name,
                    is_certain=step.is_certain,
                )
                for step in path.steps
            ],
            skipped=[graph.concepts[key].name for key in path.skipped],
            loops=[tuple(graph.concepts[key].name for key in loop) for loop in path.loops],
        ),
    )
