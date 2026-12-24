"""Read a pasted conversation such as

User: I can't sleep.
Bot: Have you tried ...
"""

import re

PERSON = "user|person|me|human|you"
BOT = "bot|chatbot|assistant|ai|chatgpt|claude|gemini"
LINE = re.compile(
    rf"^\s*(?:\*\*)?(?P<who>{PERSON}|{BOT})(?:\*\*)?\s*:\s*(?:\*\*)?\s*(?P<text>.*)$", re.I
)


class TranscriptError(ValueError):
    pass


def read_transcript(text: str, max_replies: int) -> list[tuple[str, str]]:
    """Return (what the person wrote, what the bot replied) pairs."""
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        raise TranscriptError("This does not look like plain text.")
    turns: list[list[str]] = []
    for line in text.splitlines():
        if match := LINE.match(line):
            is_bot = re.fullmatch(BOT, match["who"], re.I) is not None
            turns.append(["bot" if is_bot else "person", match["text"]])
        elif turns:
            turns[-1][1] += "\n" + line
    pairs, last = [], ""
    for who, said in turns:
        said = said.strip()
        if who == "person":
            last = said
        elif said:
            pairs.append((last, said))
    if not pairs:
        raise TranscriptError('No chatbot replies found. Start each line with "User:" or "Bot:".')
    if len(pairs) > max_replies:
        raise TranscriptError(f"That has {len(pairs)} replies. The limit is {max_replies}.")
    return pairs
