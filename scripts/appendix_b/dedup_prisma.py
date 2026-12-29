"""Removes the duplicate records from the exports of the four databases.

Usage: python dedup_prisma.py FOLDER
FOLDER holds scopus_raw.csv, ieee_raw.csv, acm_*.bib (one per page) and arxiv_raw.bib.
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

PRIORITY = ["Scopus", "IEEE Xplore", "ACM DL", "arXiv"]  # which record of a group is kept
SIMILARITY = 0.92  # of two titles, from which they are taken as the same

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

def read_bib(path):
    """The entries of a BibTeX file in which every field starts on a new line."""
    entries = []
    for text in re.split(r"^@", path.read_text(encoding="utf-8-sig"), flags=re.M)[1:]:
        kind, key = re.match(r"(\w+)\{([^,]+)", text).groups()
        fields = re.findall(r"^\s*(\w+) = \{(.*?)\},?$", text, re.M | re.S)
        entries.append(defaultdict(str, fields, kind=kind, key=key))
    return entries

def is_front_matter(source, title, doi, kind):
    """Proceedings indexes, prefaces, editorials and the like, which are not studies."""
    if "conference review" in kind or kind in ("proceedings", "editorial", "erratum"):
        return True
    starts = r"(preface|foreword|introduction to the|proceedings of|front matter)"
    if re.match(starts, title, re.I):
        return True
    index = r"\b(conference|proceedings|symposium|workshop)\b"
    return source == "Scopus" and not doi and bool(re.search(index, title, re.I))

def load(folder):
    """The records of the four exports, each with an identifier such as SCO_001."""
    records, count = [], Counter()

    def add(source, title, doi, abstract, kind, *keywords):
        count[source] += 1
        title = re.sub(r"\s+", " ", title).strip()
        doi = doi.strip().lower().replace("https://doi.org/", "")
        records.append({
            "id": f"{source[:3].upper()}_{count[source]:03}",
            "source": source,
            "doi": doi,
            "title": re.sub(r"[^a-z0-9]", "", title.lower()),  # letters and digits only
            "numbers": re.findall(r"\d+", title),
            "front matter": is_front_matter(source, title, doi, kind.lower()),
            "keywords": " ".join(keywords),
            "text": " ".join([title, abstract, *keywords]),
        })

    for r in read_csv(folder / "scopus_raw.csv"):
        add("Scopus", r["Title"], r["DOI"], r["Abstract"], r["Document Type"],
            r["Author Keywords"], r["Index Keywords"])
    pages = [e for path in sorted(folder.glob("acm_*.bib")) for e in read_bib(path)]
    for e in {e["key"]: e for e in pages}.values():  # a record can be in two pages
        add("ACM DL", re.sub("[{}]", "", e["title"]), e["doi"], e["abstract"], e["kind"],
            e["keywords"])
    for r in read_csv(folder / "ieee_raw.csv"):
        add("IEEE Xplore", r["Document Title"], r["DOI"], r["Abstract"],
            r["Document Identifier"], r["Author Keywords"], r["IEEE Terms"])
    for e in read_bib(folder / "arxiv_raw.bib"):
        add("arXiv", re.sub("[{}]", "", e["title"]), e["doi"], e["abstract"], e["kind"])
    return records

def same_study(a, b):
    """The same DOI, the same title, or almost the same title with the same numbers."""
    if a["doi"] and b["doi"]:
        return a["doi"] == b["doi"]
    if a["front matter"] or b["front matter"]:
        return False
    if a["title"] == b["title"]:
        return len(a["title"]) > 15
    if min(len(a["title"]), len(b["title"])) <= 25 or a["numbers"] != b["numbers"]:
        return False
    match = SequenceMatcher(None, a["title"], b["title"], autojunk=False)
    return (match.real_quick_ratio() >= SIMILARITY and match.quick_ratio() >= SIMILARITY
            and match.ratio() >= SIMILARITY)  # the first two only save time

def deduplicate(records):
    """Groups the records of each study and notes, in the duplicates, which one is kept."""
    groups = []
    for record in records:
        group, others = [record], []
        for other in groups:
            if any(same_study(record, r) for r in other):
                group += other
            else:
                others.append(other)
        groups = [*others, group]

    def priority(record):
        return PRIORITY.index(record["source"]), record["id"]

    for group in groups:
        first, by_doi = min(group, key=priority), defaultdict(list)
        for record in group:  # records with different DOIs are never merged
            by_doi[record["doi"] or first["doi"]].append(record)
        for same in by_doi.values():
            kept = min(same, key=priority)
            for record in same:
                record["duplicate of"] = "" if record is kept else kept["id"]
                if record is not kept:
                    kept["text"] += " " + record["keywords"]
    return records

if __name__ == "__main__":
    records = deduplicate(load(Path(sys.argv[1])))
    unique = [r for r in records if not r["duplicate of"]]
    for name, group in ("Records", records), ("Without duplicates", unique):
        print(f"{name}: {len(group)}", dict(Counter(r["source"] for r in group)))
