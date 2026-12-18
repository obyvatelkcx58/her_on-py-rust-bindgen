"""A submodule that only an import of its own loads."""

LOUDEST = "!!!"


def shout(word: str) -> str:
    """Returns word in capital letters."""
    return word.upper() + "!"
