r"""
Exclusões automáticas da triagem por título e abstract (PRISMA 2020, item 8).

Corre sobre as mesmas exportações do dedup_prisma.py (tem de estar na mesma pasta que este script)
e aplica duas regras aos registos únicos, por esta ordem:

    1. Front matter -> EXC_TYPE
       Índices de proceedings, prefácios, editoriais e semelhantes, detetados pela função
       is_frontmatter() do dedup_prisma.py. Não são estudos primários.

    2. Sem termos de LLM -> EXC_TECH
       Registos do ACM DL e do arXiv sem nenhum dos termos de LLM_TERMS no título, no abstract
       e nas keywords. Só se aplica a estas duas bases porque os motores de pesquisa delas devolvem
       muitos registos sem os termos da query (por exemplo, "agent" no sentido clássico). Os registos
       do Scopus e do IEEE Xplore são todos triados pelo revisor. A lista inclui termos que só
       talvez indiquem um LLM ("generative", "pre-trained", "natural language"): na dúvida,
       o registo segue para o revisor.

Todos os outros registos são triados pelo revisor, por título e abstract.

Saída:  auto_exclusions.csv, com Study_ID, Source, Title, Rule, Exclusion_Reason e Note.
Uso (a partir da pasta Thesis):
    python scripts\auto_exclusion.py --pasta raw_searches_v2 --saida screening
    python scripts\auto_exclusion.py --pasta raw_searches_v2 --saida screening --verificar PRISMA.xlsx
Com --verificar, compara o resultado com as decisões da folha Screening.
Requisitos: só o Python (3.8 ou mais recente).
"""
import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dedup_prisma as dd  # noqa: E402

LLM_TERMS = re.compile(
    r"\b(llms?|large[- ]language[- ]models?|language[- ]models?|foundation[- ]models?|chatgpt|gpt[-\w.]*|"
    r"generative|genai|agentic|ai[- ]agents?|llm[- ]agents?|language[- ]agents?|reasoning[- ]models?|"
    r"retrieval[- ]augmented|rag|pre-?train\w*|natural[- ]language)\b", re.I)
RULE_SOURCES = ("ACM DL", "arXiv")
NOTE_FM = "Índice de proceedings, prefácio ou editorial; não é estudo primário (regra automática)."
NOTE_NOLLM = "Sem nenhum termo relacionado com LLMs no título, no abstract e nas keywords (regra automática)."


def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def keyword_index(folder):
    """Keywords das exportações, indexadas por DOI e por título normalizado."""
    by_doi, by_title = {}, {}

    def add(doi, title, kws):
        kws = (kws or "").strip()
        if not kws:
            return
        doi = (doi or "").strip().lower().replace("https://doi.org/", "")
        if doi:
            by_doi.setdefault(doi, []).append(kws)
        if title:
            by_title.setdefault(norm_title(title), []).append(kws)

    for name, title_col, kw_cols in (("scopus_raw.csv", "Title", ("Author Keywords", "Index Keywords")),
                                     ("ieee_raw.csv", "Document Title", ("Author Keywords", "IEEE Terms"))):
        path = folder / name
        if path.exists():
            with open(path, encoding="utf-8-sig", newline="") as f:
                for e in csv.DictReader(f):
                    add(e.get("DOI"), e.get(title_col), "; ".join(e[c] for c in kw_cols if e.get(c)))
    for path in sorted(folder.glob("acm_*.bib")):
        for e in dd.read_bib(path):
            add(e.get("doi"), e.get("title"), e.get("keywords"))
    return by_doi, by_title


def attach_keywords(rows, folder):
    by_doi, by_title = keyword_index(folder)
    by_id = {r["id"]: r for r in rows}
    for r in rows:
        kw = by_doi.get(r["doi"], []) if r["doi"] else []
        r["kw"] = list(dict.fromkeys(kw or by_title.get(r["nt"], [])))
    for r in rows:                              # as keywords dos duplicados passam para o registo que fica
        if r["dup"] == "Yes" and r["dup_of"] in by_id:
            kept = by_id[r["dup_of"]]
            kept["kw"] += [k for k in r["kw"] if k not in kept["kw"]]


def classify(r):
    if dd.is_frontmatter(r):
        return "front matter", "EXC_TYPE", NOTE_FM
    text = " ".join([r["title"], r["abstract"]] + r["kw"])
    if r["source"] in RULE_SOURCES and not LLM_TERMS.search(text):
        return "no LLM term", "EXC_TECH", NOTE_NOLLM
    return None


def verify(flagged, prisma):
    """Compara as exclusões automáticas com as decisões da folha Screening (colunas A, F e H)."""
    sheet = dd.read_xlsx_sheet(prisma, "Screening")[1:]
    decided = {v.get("A"): (v.get("F"), v.get("H")) for v in sheet if v.get("A")}
    same = [i for i, (_, code) in flagged.items() if decided.get(i) == ("Excluded", code)]
    print(f"\nVerificação com {prisma}: {len(same)} de {len(flagged)} já estão excluídos com o mesmo código.")
    for i, (_, code) in sorted(flagged.items()):
        if decided.get(i) != ("Excluded", code):
            print(f"  {i}: regra -> Excluded {code}; Screening -> {decided.get(i)}")


def main():
    ap = argparse.ArgumentParser(description="Exclusões automáticas da triagem (PRISMA)")
    ap.add_argument("--pasta", default=".", help="pasta com os ficheiros raw (a mesma do dedup_prisma.py)")
    ap.add_argument("--saida", default=".", help="pasta onde gravar o auto_exclusions.csv")
    ap.add_argument("--verificar", help="PRISMA.xlsx com as decisões, para comparar")
    a = ap.parse_args()
    folder, out = Path(a.pasta), Path(a.saida)
    rows = dd.deduplicate(dd.load_all(folder))
    if not rows:
        sys.exit(f"Não encontrei ficheiros raw em {folder.resolve()}.")
    attach_keywords(rows, folder)
    unique = [r for r in rows if r["dup"] == "No"]
    flagged, rule_count, source_count = {}, Counter(), Counter()
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "auto_exclusions.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Study_ID", "Source", "Title", "Rule", "Exclusion_Reason", "Note"])
        for r in unique:
            c = classify(r)
            if c:
                rule, code, note = c
                w.writerow([r["id"], r["source"], r["title"], rule, code, note])
                flagged[r["id"]] = (rule, code)
                rule_count[rule] += 1
                source_count[(rule, r["source"])] += 1
    print(f"Registos únicos: {len(unique)}")
    for rule in ("front matter", "no LLM term"):
        by_src = ", ".join(f"{s} {n}" for (ru, s), n in sorted(source_count.items()) if ru == rule)
        print(f"  {rule}: {rule_count[rule]}" + (f" ({by_src})" if by_src else ""))
    print(f"Excluídos automaticamente: {len(flagged)}; para o revisor: {len(unique) - len(flagged)}")
    print(f"Criado: {(out / 'auto_exclusions.csv').resolve()}")
    if a.verificar:
        verify(flagged, a.verificar)


if __name__ == "__main__":
    main()
