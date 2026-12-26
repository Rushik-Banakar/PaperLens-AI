"""Finding terms and useful passages. These tests need no database."""

import pytest

from app.concepts.passages import PASSAGE_LENGTH, find_passages
from app.concepts.terms import glossary, lexicon_for, mark_terms
from app.papers.models import Block


def article(*blocks) -> list[Block]:
    """Blocks from (kind, text) pairs."""
    return [
        Block(position=position, kind=kind, text=text, caption="", page=1)
        for position, (kind, text) in enumerate(blocks)
    ]


def found(text: str) -> list[tuple[str, str]]:
    return [(item.term, text[item.start : item.end]) for item in glossary().find(text)]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Multi-Head Attention works", [("multi-head attention", "Multi-Head Attention")]),
        ("multi head\nattentions", [("multi-head attention", "multi head\nattentions")]),
        (
            "RNNs and an LSTM",
            [("recurrent neural network", "RNNs"), ("long short-term memory", "LSTM")],
        ),
        ("the Adam optimizer", [("Adam", "Adam optimizer")]),
        ("LSTM-based", [("long short-term memory", "LSTM")]),
        ("adam ate a gan", []),  # Short forms need their capital letters.
        ("co-attention", []),  # Not the same as attention.
        ("attention. Mechanism", [("attention mechanism", "attention")]),
        ("inattention", []),
        ("", []),
    ],
)
def test_terms_are_found(text, expected):
    assert found(text) == expected


def test_offsets_count_characters_like_the_reader():
    # The first letter takes two places in JavaScript, but one here.
    assert [(f.start, f.end) for f in glossary().find("\U0001d465 softmax")] == [(2, 9)]


def test_short_forms_from_the_paper_are_used():
    blocks = article(
        ("paragraph", "We use a Gated Fusion Unit (GFU) and Evidence Maps (EM)."),
        ("paragraph", "The GFU is fast. The European Union (UN) is not. EM works."),
    )
    lexicon = lexicon_for(blocks)
    terms = [item.term for item in lexicon.find(blocks[1].text)]
    # In this paper EM is not "exact match", the meaning in the glossary.
    assert terms == ["Gated Fusion Unit", "Evidence Maps"]
    assert lexicon.resolve("gfu") == "Gated Fusion Unit"
    assert lexicon.resolve("Self attention") == "self-attention"
    assert lexicon.resolve("  something \n else ") == "something else"
    assert [f.term for f in glossary().find("EM")] == ["exact match"]  # Unchanged.


def test_each_term_is_marked_once_per_section():
    blocks = article(
        ("heading", "1 Softmax"),
        ("paragraph", "A softmax and a softmax."),
        ("list_item", "softmax with dropout"),
        ("heading", "2 More"),
        ("paragraph", "softmax"),
        ("footnote", "beam search"),
        ("heading", "References"),
        ("list_item", "[1] A paper about dropout"),
        ("heading", "A Appendix"),
        ("paragraph", "perplexity"),
    )
    marks = [(m.term, m.position) for m in mark_terms(blocks, glossary(), hidden=set())]
    assert marks == [("softmax", 1), ("dropout", 2), ("softmax", 4), ("perplexity", 9)]
    hidden = mark_terms(blocks, glossary(), hidden={"softmax"})
    assert [m.term for m in hidden] == ["dropout", "perplexity"]


def test_the_most_useful_passages_are_chosen():
    mentions = [("paragraph", f"Number {n} mentions dropout.") for n in range(8)]
    blocks = article(
        ("heading", "1 Introduction"),
        *mentions,
        ("heading", "2 Dropout"),
        ("paragraph", "Dropout is a way to prevent overfitting."),
        ("paragraph", "Nothing here."),
        ("heading", "References"),
        ("list_item", "[1] Dropout: a simple way"),
    )
    passages = find_passages(blocks, glossary(), "dropout", position=8)
    positions = [p.position for p in passages]
    assert len(positions) == 5
    assert positions == sorted(positions)
    assert {8, 10} <= set(positions)  # What the user is reading, and the definition.
    assert 13 not in positions
    assert passages[-1].section == "2 Dropout"
    assert find_passages(blocks, glossary(), "quantization", position=None) == []


def test_long_passages_are_cut_around_the_term():
    text = "word " * 400 + "dropout " + "word " * 400
    [passage] = find_passages(article(("paragraph", text)), glossary(), "dropout", None)
    assert "dropout" in passage.text
    assert len(passage.text) <= PASSAGE_LENGTH + 2
