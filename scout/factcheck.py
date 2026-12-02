"""Trace every number in the answer back to the data the tools returned.

A language model can write a convincing figure that no tool ever produced.
This check finds each number in the answer and looks for it in the tool
results. Each number gets a status:

    found          the number appears in the tool data
    from_question  the user typed it, so it is not a claim
    not_found      the model wrote it, but no tool returned it
"""
import html
import re

NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
# A date or time is one claim, not several numbers: 2026-12-06, 2026-12-06T15:00:00+00:00, 15:00
DATETIME = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:[+-]\d{2}:\d{2}|Z)?)?"
                      r"|(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?(?![\d:])")
CONSTANTS = {90.0}  # "per 90" is a unit, not a claim
TOLERANCE = 0.005   # tools round to 2 decimal places


def numbers_in(value) -> set[float]:
    """Every number inside nested tool results, including numbers inside text such as "7.42"."""
    found = set()
    if isinstance(value, bool):
        return found
    if isinstance(value, (int, float)):
        found.add(float(value))
    elif isinstance(value, str):
        found.update(float(n) for n in NUMBER.findall(value))
    elif isinstance(value, dict):
        for v in value.values():
            found |= numbers_in(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            found |= numbers_in(v)
    return found


def strings_in(value) -> list[str]:
    """Every piece of text inside nested tool results."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in strings_in(v)]
    if isinstance(value, (list, tuple)):
        return [t for v in value for t in strings_in(v)]
    return []


def _is_list_marker(text: str, match: re.Match) -> bool:
    """'1. Kofi' or '2) Yaw' at the start of a line numbers a list; it is not a claim."""
    line_start = text.rfind("\n", 0, match.start()) + 1
    before = text[line_start:match.start()].strip(" *-")
    after = text[match.end():match.end() + 1]
    return before == "" and after in (".", ")")


def check(answer: str, steps: list[dict], question: str = "") -> dict:
    results = [s["result"] for s in steps]
    evidence = numbers_in(results)
    evidence_text = " ".join(strings_in(results))
    asked = {float(n) for n in NUMBER.findall(question)}
    claims, taken = [], []

    for m in DATETIME.finditer(answer):  # dates and times first, each as a single claim
        token = m.group()
        status = "found" if token in evidence_text or token[:10] in evidence_text else "not_found"
        claims.append({"text": token, "start": m.start(), "end": m.end(), "status": status})
        taken.append((m.start(), m.end()))

    for m in NUMBER.finditer(answer):
        if any(a <= m.start() < b for a, b in taken) or _is_list_marker(answer, m):
            continue
        value = float(m.group())
        if value in CONSTANTS:
            status = "constant"
        elif any(abs(value - e) <= TOLERANCE for e in evidence):
            status = "found"
        elif value in asked:
            status = "from_question"
        else:
            status = "not_found"
        claims.append({"text": m.group(), "start": m.start(), "end": m.end(), "status": status})

    claims.sort(key=lambda c: c["start"])
    checked = [c for c in claims if c["status"] in ("found", "not_found")]
    return {"claims": claims,
            "found": sum(c["status"] == "found" for c in checked),
            "not_found": sum(c["status"] == "not_found" for c in checked)}


def highlight(answer: str, result: dict) -> str:
    """The answer as safe Markdown, with each checked number wrapped in a coloured HTML mark."""
    out, last = [], 0
    for c in result["claims"]:
        if c["status"] not in ("found", "not_found"):
            continue
        out.append(html.escape(answer[last:c["start"]]))
        tip = "Found in the tool data" if c["status"] == "found" else "Not found in any tool result"
        out.append(f'<mark class="{c["status"]}" title="{tip}">{html.escape(c["text"])}</mark>')
        last = c["end"]
    out.append(html.escape(answer[last:]))
    return "".join(out)  # newlines kept, so Markdown lists and bold text still render
