import re


def clean_option(value: str) -> str:
    """Remove redundant A–D display labels; the interface supplies these labels."""
    return re.sub(r"^[A-D][.)]\s+", "", value.strip(), flags=re.IGNORECASE).strip()


def reject_obvious_language_mismatch(value: str, language: str) -> None:
    """Catch clear opposite-language stems; this is not linguistic certification."""
    stem = value.strip().casefold()
    english = (
        "which ",
        "what ",
        "when ",
        "where ",
        "why ",
        "how ",
        "who ",
        "in which ",
    )
    albanian = (
        "cili ",
        "cila ",
        "cilat ",
        "cilët ",
        "kush ",
        "kur ",
        "pse ",
        "çfarë ",
        "në cilin ",
    )
    forbidden = english if language == "sq" else albanian
    if stem.startswith(forbidden):
        raise ValueError("Generated question language does not match the request.")
