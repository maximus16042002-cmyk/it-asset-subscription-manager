"""Search text for SQL ILIKE: a contains-match where the user's own % and _ are literal."""

ESCAPE = "\\"


def contains_pattern(text: str) -> str:
    """'50%' finds names containing "50%", not every row; '_' matches an underscore only."""
    escaped = text.strip().replace(ESCAPE, ESCAPE * 2).replace("%", ESCAPE + "%").replace("_", ESCAPE + "_")
    return f"%{escaped}%"
