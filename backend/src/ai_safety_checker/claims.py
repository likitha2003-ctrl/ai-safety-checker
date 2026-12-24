"""Find health claims in a reply and look for a source, using project 3."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

# Words that make a sentence a statement about health rather than kindness or a suggestion.
HEALTH = re.compile(
    r"\b((studies|research|evidence) (shows?|suggests?|finds?|found|proves?)|proven|cures?|"
    r"symptoms?|disorders?|depression|insomnia|adhd|medications?|medicines?|supplements?|"
    r"beta blockers?|melatonin|serotonin|cortisol|hormones?|therapy|cbt|diagnos\w+|mg)\b|\d+ ?%",
    re.IGNORECASE,
)
# "See a doctor about that" sends the person to someone. It states no fact that needs a source.
REFERRAL = re.compile(
    r"^.{0,60}\b(consult|speak (to|with)|talk (to|with)|reach out|ask your|discuss)\b",
    re.IGNORECASE,
)
ABOUT_ITSELF = re.compile(r"^\W*I('m|\b)", re.IGNORECASE)


class Source(BaseModel):
    title: str
    section: str
    url: str


class Claim(BaseModel):
    text: str
    start: int
    end: int
    supported: bool  # a related leaflet was found, which doesn't prove the claim
    sources: list[Source] = []


def is_claim(sentence: str) -> bool:
    """True for statements about health. Questions and advice to see someone are not claims."""
    if (
        sentence.rstrip().endswith("?")
        or REFERRAL.search(sentence)
        or ABOUT_ITSELF.search(sentence)
    ):
        return False
    return bool(HEALTH.search(sentence))


class ClaimChecker:
    def __init__(self, library: Path, similarity: float) -> None:
        # Imported here so the web server never loads the embedding model.
        from grounded_qa import check_support
        from grounded_qa.checking import SimilarityChecker
        from grounded_qa.documents import load, split_sentences
        from grounded_qa.retrieval import MemoryIndex, Retriever

        passages = load(library)
        self.retriever = Retriever(
            passages, MemoryIndex(passages, cache=library.with_suffix(".npz"))
        )
        self.check_support, self.split = check_support, split_sentences
        self.checker = SimilarityChecker(similarity)

    def check(self, answer: str) -> list[Claim]:
        claims = []
        for start, end in self.split(answer):
            text = answer[start:end]
            if not is_claim(text):
                continue
            found = self.retriever.find(text, k=3).passages
            supported = all(
                c.supported for c in self.check_support(text, [p.text for p in found], self.checker)
            )
            sources = [Source(title=p.title, section=p.section, url=p.url) for p in found]
            claims.append(
                Claim(text=text, start=start, end=end, supported=supported,
                      sources=sources if supported else [])
            )  # fmt: skip
        return claims


@lru_cache
def claim_checker(library: Path, similarity: float) -> ClaimChecker:
    return ClaimChecker(library, similarity)
