"""The theme's problems, all of them (S1; review D2, owner decision 10). Pure.

v1 read only the first `user_problem`. A theme has 1 to 4 problems, and they are the theme's, not the
request's: the draft sees them numbered, as context, and names the one the story solves (or none); code checks
the number and stores the text, so the story does not silently mix several problems and grow.
"""

from collections.abc import Sequence

MAX_PROBLEMS = 4


def theme_problems(stored: Sequence[str]) -> tuple[str, ...]:
    """The problems as shown: stripped, blanks and duplicates dropped, at most `MAX_PROBLEMS`, in order."""
    shown: list[str] = []
    seen: set[str] = set()
    for problem in stored:
        text = " ".join(problem.split())
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            shown.append(text)
    return tuple(shown[:MAX_PROBLEMS])


def check_problem(index: int | None, count: int) -> int | None:
    """The number the model named, when it is one of the `count` shown (1-based), or None; `ValueError`
    (French, for the retry) otherwise. The draft's check and `chosen_problem` share it."""
    if index is None:
        return None
    if count == 0:
        raise ValueError("le thème n'a aucun problème numéroté : mets `problem` à null")
    if not 1 <= index <= count:
        raise ValueError(
            f"problème {index} inexistant : choisis un numéro entre 1 et {count}, "
            "ou null si la story ne résout aucun des problèmes du thème"
        )
    return index


def chosen_problem(index: int | None, problems: Sequence[str]) -> str | None:
    """The problem the model named (1-based), or None when it named none; `ValueError` (French, for the
    retry) on a number that is not shown."""
    checked = check_problem(index, len(problems))
    return None if checked is None else problems[checked - 1]


def problem_index(problem: str | None, problems: Sequence[str]) -> int | None:
    """The number a stored problem text has among the problems shown (a revision shows the story's choice
    under the same number); None when the story solves none, or its problem is no longer shown."""
    if problem is None:
        return None
    return next((n for n, text in enumerate(problems, start=1) if text == problem), None)
