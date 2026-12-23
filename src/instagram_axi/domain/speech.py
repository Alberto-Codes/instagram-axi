"""The rule that finds a false segment: a known phrase that the model is not sure of.

docs/explanation/transcription.md ("No speech") gives the rule and its
evidence. For sound without speech, the Whisper models write a short known
phrase, for example ``You`` or ``Thank you.``. The voice activity filter
does not stop it, and ``no_speech_prob`` of such a segment was 1e-10 in the
measured runs, so the rule of ``openai-whisper`` keeps it. A segment is
false when its text is one of ``FALSE_PHRASES`` and its ``avg_logprob`` is
below ``LOGPROB_LIMIT``. Both conditions are necessary: a true ``Thank you.``
that the model is sure of stays, and a short true utterance that is not a
known phrase, for example ``Yes.``, always stays.
"""

LOGPROB_LIMIT = -0.5
FALSE_PHRASES = frozenset(
    {
        "you",
        "i",
        "bye",
        "thank you",
        "thanks",
        "thank you very much",
        "thank you so much",
        "thanks for watching",
        "thank you for watching",
        "thanks for listening",
        "thank you for listening",
    }
)


def phrase(text: str) -> str:
    """Give the text in lower case, without punctuation and extra spaces.

    Args:
        text: The text of a segment.

    Returns:
        The words, separated by one space.
    """
    kept = "".join(c if c.isalnum() or c == "'" else " " for c in text.lower())
    return " ".join(kept.split())


def false_segment(text: str, logprob: object) -> bool:
    """Tell whether a segment is a false result of sound without speech.

    Args:
        text: The text of the segment.
        logprob: ``avg_logprob`` of the segment; a value that is not a number
            keeps the segment.

    Returns:
        True when the text is a known false phrase and ``avg_logprob`` is
        below ``LOGPROB_LIMIT``.
    """
    if isinstance(logprob, bool) or not isinstance(logprob, int | float):
        return False
    return logprob < LOGPROB_LIMIT and phrase(text) in FALSE_PHRASES
