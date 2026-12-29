"""Questions about a whole paper, like "What are the main results?" (see ADR-043).

No single passage is similar to such a question, so the search finds something by chance, for
example "Results on All Tasks" in an appendix. The abstract and the conclusion answer it.
"""

import re

_WHOLE_PAPER = r"(?:this|the) (?:\w+ )?(?:paper|article|study|work|research)"
_POINTS = (
    r"(?:results?|findings?|ideas?|contributions?|points?|messages?|goals?|aims?|claims?"
    r"|conclusions?|insights?|outcomes?|achievements?)"
)
BROAD = re.compile(
    rf"\b(?:main|key|major|central|core|biggest|most important|overall) (?:\w+ )?{_POINTS}\b"
    r"|\b(?:takeaways?|summari[sz]e|summary|overview|in a nutshell|tl;?dr)\b"
    rf"|\bwhat (?:is|does|do|did) {_WHOLE_PAPER} "
    r"(?:about|do|show|find|found|propose|introduce|present|achieve|conclude|contribute|prove)\b"
    r"|\bwhat (?:do|did|have) (?:the authors|they) "
    r"(?:find|found|propose|achieved?|conclude|contribute|discover)\s*(?:\?|$)"
    rf"|\b(?:problem|question|gap)\b.{{0,20}}\b{_WHOLE_PAPER} (?:solve|address|tackle|answer)"
    rf"|\b(?:explain|describe|tell me about) {_WHOLE_PAPER}\s*(?:[.?!]|$|to|in|simply|briefly)"
    rf"|\bwhat (?:are|were) the (?:results|findings|contributions|conclusions) of {_WHOLE_PAPER}"
    rf"|\b(?:new|novel|special|important) (?:about|in) {_WHOLE_PAPER}\s*(?:\?|$)",
    re.I,
)
ABSTRACT = re.compile(r"^\W*abstract\b(?!ive)", re.I)
# With or without a number: "7 Conclusion", "VIII. Conclusions", "Summary and conclusion".
CONCLUSION = re.compile(
    r"^(?:[\dIVX]+[\d.]*\s+)?(?:(?:summary|discussion|limitations?) (?:and|&) )?conclu", re.I
)
DISCUSSION = re.compile(r"^(?:[\dIVX]+[\d.]*\s+)?(?:general )?discussion\b", re.I)


def is_broad(question: str) -> bool:
    return bool(BROAD.search(question))


def pick(passages: list) -> list:
    """The abstract and the conclusion, out of all passages in reading order."""
    abstract = next((p for p in passages if ABSTRACT.match(p.section)), None) or next(
        # Some papers have no heading for it, but start its text with the word.
        (p for p in passages[:5] if ABSTRACT.match(p.text)),
        None,
    )
    ending = next((p for p in passages if CONCLUSION.match(p.section)), None) or next(
        (p for p in passages if DISCUSSION.match(p.section)), None
    )
    return [passage for passage in (abstract, ending) if passage]
