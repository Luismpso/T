"""Flags the records that are probable exclusions, which the reviewer then confirms.

Usage: python auto_exclusion.py FOLDER, with the same folder as dedup_prisma.py.
"""
import re
import sys
from collections import Counter
from pathlib import Path

from dedup_prisma import deduplicate, load

LLM_TERMS = re.compile(
    r"\b(llms?|large[- ]language[- ]models?|language[- ]models?|foundation[- ]models?|"
    r"chatgpt|gpt[-\w.]*|generative|genai|agentic|ai[- ]agents?|llm[- ]agents?|"
    r"language[- ]agents?|reasoning[- ]models?|retrieval[- ]augmented|rag|pre-?train\w*|"
    r"natural[- ]language)\b", re.I)

def flag(record):
    """The exclusion code that the rules propose for a record, if any."""
    if record["front matter"]:
        return "EXC_TYPE"
    if record["source"] in ("ACM DL", "arXiv") and not LLM_TERMS.search(record["text"]):
        return "EXC_TECH"
    return None

if __name__ == "__main__":
    unique = [r for r in deduplicate(load(Path(sys.argv[1]))) if not r["duplicate of"]]
    flags = [flag(r) for r in unique if flag(r)]
    print(f"Flagged: {len(flags)} of {len(unique)}", dict(Counter(flags)))
