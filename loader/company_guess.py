"""Best guess at the company to show for a site (OPEN_QUESTIONS #51, #53).

Starting value for the "Company to show" field on the Research page; researchers can change it.
Order of preference:
  1. A sponsor or representative that matches a firm on the ENR Top 400 Contractors list
     (loader/reference/enr_top400_2024.csv)  -> why = "ENR Top 400 (#rank)"
  2. The first sponsor whose name looks like a company (LLC, Inc, Corp, Department…)
                                              -> why = "Sponsor name"
  3. Nothing. Names that look like a private person are never used.
"""
import csv
import re
from pathlib import Path

ENR_FILE = Path(__file__).parent / "reference" / "enr_top400_2024.csv"

# Words that make a name a company (not a person)
COMPANY_WORDS = {
    "llc", "inc", "corp", "corporation", "co", "company", "cos", "companies", "ltd", "lp", "llp", "plc",
    "group", "partners", "partnership", "holdings", "trust", "association", "authority", "department",
    "dept", "district", "city", "county", "state", "university", "college", "school", "hospital",
    "energy", "power", "electric", "utilities", "utility", "communications", "wireless", "towers", "tower",
    "telecom", "construction", "constructors", "contractors", "builders", "development", "developers",
    "properties", "realty", "infrastructure", "services", "solutions", "systems", "engineering",
    "industries", "operating", "oil", "gas", "resources", "transportation", "airport", "port", "navy",
    "army", "air", "force", "federal", "national", "church", "foundation", "center", "bank", "capital",
    "reit", "dba", "the", "of", "us", "usa", "america", "american",
}
# Words dropped before comparing names with the ENR list
STOP = {"co", "cos", "inc", "corp", "llc", "the", "group", "of", "construction", "companies", "company",
        "constructors", "contractors", "corporation", "and", "ltd", "lp", "us", "usa", "industries",
        "builders", "services", "holdings"}


def _key(name):
    return " ".join(w for w in re.sub(r"[^a-z0-9 ]", " ", name.lower()).split() if w not in STOP)


def _clean(name):
    return re.sub(r"^[^A-Za-z0-9]+", "", (name or "").strip())


def looks_like_company(name):
    words = re.sub(r"[^a-z0-9& ]", " ", name.lower()).split()
    return bool(words) and (any(w in COMPANY_WORDS for w in words) or "&" in name or any(c.isdigit() for c in name))


def load_enr():
    if not ENR_FILE.exists():
        return {}
    with open(ENR_FILE, newline="") as f:
        return {_key(r["firm"]): (r["firm"], int(r["rank_2024"])) for r in csv.DictReader(f) if _key(r["firm"])}


def guess(sponsors, representatives, enr):
    """Return (company, why) or (None, None)."""
    names = [_clean(n) for n in (sponsors or []) + (representatives or []) if _clean(n)]
    for n in names:
        hit = enr.get(_key(n))
        if hit:
            return hit[0], f"ENR Top 400 (#{hit[1]})"
    for n in (_clean(s) for s in (sponsors or [])):
        if n and looks_like_company(n):
            return n, "Sponsor name"
    return None, None
