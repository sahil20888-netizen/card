"""Checks on what an AI (or a person) read from filings, before any of it reaches the arithmetic."""
import pathlib
import re

METRICS = {"revenue", "revenue_growth", "ebitda", "ebitda_margin", "other"}
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def check(c, folder=None):
    """Mark guidance as rejected, with the reason, when it cannot be traced or placed. Returns the problems found."""
    r, problems = c.get("reading", {}), []
    texts = {}
    if folder:
        for f in sorted(pathlib.Path(folder).glob("*.txt")):
            texts[f.name] = norm(f.read_text(errors="replace"))
        if not texts:
            problems.append(f"No .txt documents in {folder}; quotes were not checked.")

    def found(q):
        parts = [norm(x) for x in re.split(r"\.\.\.|…", q)]
        return any(all(p in t for p in parts if p) for t in texts.values())
    for name in ("guidance", "promises", "refused"):
        for g in r.get(name, []):
            why = None
            g.pop("rejected", None)
            if not g.get("quote"):
                why = "no quote"
            elif texts and not found(g["quote"]):
                why = "quote not found in the documents"
            elif name == "guidance":
                if g.get("metric") not in METRICS:
                    why = f"unknown metric {g.get('metric')}"
                elif g["metric"] in ("revenue_growth", "ebitda_margin") and g.get("value") is not None:
                    v = g["value"] if isinstance(g["value"], list) else [g["value"]]
                    if any(abs(x) > 1.5 for x in v):
                        why = "a rate must be a fraction (20% is 0.20)"
            if why:
                g["rejected"] = why
                problems.append(f"{name}: {why}: {(g.get('quote') or g.get('label') or '?')[:80]}")
    if any(p.get("rejected") for p in r.get("promises", [])):
        r["promises"] = [p for p in r["promises"] if not p.get("rejected")]
    return problems


def reason(g):
    if g.get("rejected"):
        return "Not used: " + g["rejected"]
    if g["metric"] == "other":
        return "Not used: shown for reference; the valuation is not built from this figure."
    if not g.get("company_wide"):
        return "Not used: covers one part of the business only."
    if not g.get("firm"):
        return "Not used: an aspiration, not guidance."
    if g.get("value") is None:
        return "Not used: no figure given."
    if not g.get("fy"):
        return "Not used: no year is given for it."
    return "Not used: the year is already reported or the amount cannot be placed."
