r"""
Remoção de duplicados para a revisão sistemática (PRISMA).

Lê as exportações das bases de dados numa pasta:
    scopus_raw.csv        (Scopus, CSV; se não existir, usa scopus_raw.ris)
    acm_p*_raw.bib        (ACM DL, um ou mais ficheiros BibTeX)
    ieee_raw.csv          (IEEE Xplore, CSV "Search Results")
    arxiv_raw.bib         (arXiv, BibTeX)

Regras de duplicado (por esta ordem):
    1. mesmo DOI;
    2. mesmo título normalizado (só letras e números, minúsculas);
    3. título quase igual (semelhança >= 0.92) com os mesmos números no título.
    As regras 2 e 3 não se aplicam a índices de proceedings / prefácios,
    nem a dois registos com DOIs diferentes (ficam assinalados como
    "possível mesmo estudo" para decidir no full-text).
Em cada grupo de duplicados fica o registo da base com maior prioridade:
    Scopus > IEEE Xplore > ACM DL > arXiv  (versão publicada antes do preprint).

Saídas (na pasta atual, ou na indicada com --saida):
    screening_all.xlsx    todos os registos, com as colunas da folha Screening (A a O)
    screening_unique.ris    só os registos únicos, para importar no Zotero
    PRISMA.xlsx             (opcional, --prisma) preenche a folha Screening

Requisitos:  só o Python (3.8 ou mais recente). Não precisa de instalar nada com pip.
             Opcional: com o openpyxl instalado, o --prisma preenche o PRISMA.xlsx
             diretamente; sem ele, copia-se o screening_all.xlsx para a folha Screening.
Uso (a partir da pasta Thesis):
    python scripts\dedup_prisma.py --pasta raw_searches_v2 --saida screening --anterior PRISMA.xlsx
A folha Screening só é substituída se ainda não tiver decisões (ou com --forcar).
"""
import argparse
import copy
import csv
import difflib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

PRIORITY = {"Scopus": 0, "IEEE Xplore": 1, "ACM DL": 2, "arXiv": 3}
ORDER = {"Scopus": 0, "ACM DL": 1, "IEEE Xplore": 2, "arXiv": 3}
PREFIX = {"Scopus": "SCO", "ACM DL": "ACM", "IEEE Xplore": "IEE", "arXiv": "ARX"}
FUZZY_THRESHOLD = 0.92


# ---------------------------------------------------------------- leitura
def read_ris(path):
    records, cur = [], {}
    for line in open(path, encoding="utf-8-sig"):
        m = re.match(r"^([A-Z][A-Z0-9])  - ?(.*)$", line.rstrip("\n"))
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if key == "ER":
            records.append(cur)
            cur = {}
        else:
            cur.setdefault(key, []).append(val)
    return records


def _read_value(text, k):
    """Lê um valor BibTeX a partir da posição k: {…} com chavetas aninhadas, "…" ou palavra simples."""
    n = len(text)
    if text[k] == "{":
        depth, start = 1, k + 1
        k += 1
        while k < n and depth:
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
            k += 1
        return text[start:k - 1], k
    if text[k] == '"':
        depth, start = 0, k + 1
        k += 1
        while k < n and not (text[k] == '"' and depth == 0 and text[k - 1] != "\\"):
            depth += {"{": 1, "}": -1}.get(text[k], 0)
            k += 1
        return text[start:k], k + 1
    m = re.match(r"[^,\s}]*", text[k:])
    return m.group(0), k + m.end()


def read_bib(path):
    """Leitor BibTeX simples (sem dependências): devolve uma lista de dicionários."""
    text = Path(path).read_text(encoding="utf-8-sig")
    entries, i, n = [], 0, len(text)
    while True:
        at = text.find("@", i)
        if at < 0:
            break
        m = re.match(r"@\s*(\w+)\s*\{", text[at:])
        if not m:
            i = at + 1
            continue
        etype, k = m.group(1).lower(), at + m.end()
        depth, start = 1, k
        while k < n and depth:                      # fim da entrada (chaveta correspondente)
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
            k += 1
        body, i = text[start:k - 1], k
        if etype in ("comment", "string", "preamble"):
            continue
        key, _, rest = body.partition(",")
        entry, p = {"ID": key.strip(), "ENTRYTYPE": etype}, 0
        while True:
            fm = re.compile(r"\s*([\w\-:.]+)\s*=\s*").match(rest, p)
            if not fm:
                break
            value, p = _read_value(rest, fm.end())
            entry[fm.group(1).lower()] = value.strip()
            cm = re.compile(r"\s*,").match(rest, p)
            if cm:
                p = cm.end()
        entries.append(entry)
    return entries


def first(rec, *keys):
    for k in keys:
        if rec.get(k):
            return rec[k][0]
    return ""


def load_all(folder):
    rows = []
    scopus_csv = folder / "scopus_raw.csv"
    if scopus_csv.exists():                      # exportação CSV do Scopus
        with open(scopus_csv, encoding="utf-8-sig", newline="") as f:
            for e in csv.DictReader(f):
                rows.append(dict(source="Scopus", title=e.get("Title", ""), year=(e.get("Year") or "")[:4],
                                 authors=e.get("Authors", "").replace(",", ";") if ";" not in e.get("Authors", "")
                                 else e.get("Authors", ""), doi=e.get("DOI", ""), abstract=e.get("Abstract", ""),
                                 venue=e.get("Source title", ""), type=e.get("Document Type", ""), url=e.get("Link", "")))
    scopus = folder / "scopus_raw.ris"
    if scopus.exists() and not scopus_csv.exists():
        for r in read_ris(scopus):
            rows.append(dict(source="Scopus", title=first(r, "TI", "T1"), year=first(r, "PY", "Y1")[:4],
                             authors="; ".join(r.get("AU", [])), doi=first(r, "DO"), abstract=first(r, "AB"),
                             venue=first(r, "T2", "JO"), type=first(r, "TY"), url=first(r, "UR")))
    seen_acm = set()
    bibs = [(p, "ACM DL") for p in sorted(folder.glob("acm_*.bib"))]
    if (folder / "arxiv_raw.bib").exists():
        bibs.append((folder / "arxiv_raw.bib", "arXiv"))
    for path, src in bibs:
        for e in read_bib(path):
            if src == "ACM DL":
                if e["ID"] in seen_acm:      # mesmo registo exportado em duas páginas
                    continue
                seen_acm.add(e["ID"])
            rows.append(dict(source=src, title=re.sub(r"[{}]", "", e.get("title", "")), year=e.get("year", "")[:4],
                             authors=e.get("author", "").replace(" and ", "; "), doi=e.get("doi", ""),
                             abstract=e.get("abstract", ""), type=e.get("ENTRYTYPE", ""), url=e.get("url", ""),
                             venue=e.get("booktitle", e.get("journal", e.get("note", "")))))
    ieee = folder / "ieee_raw.csv"
    if ieee.exists():
        with open(ieee, encoding="utf-8-sig", newline="") as f:
            for e in csv.DictReader(f):
                rows.append(dict(source="IEEE Xplore", title=e.get("Document Title", ""),
                                 year=(e.get("Publication Year") or "")[:4], authors=e.get("Authors", ""),
                                 doi=e.get("DOI", ""), abstract=e.get("Abstract", ""),
                                 venue=e.get("Publication Title", ""), type=e.get("Document Identifier", ""),
                                 url=e.get("PDF Link", "")))
    for r in rows:
        r["title"] = re.sub(r"\s+", " ", r["title"]).strip()
        r["doi"] = r["doi"].strip().lower().replace("https://doi.org/", "")
        if r["abstract"].strip().lower() in ("[no abstract available]", "no abstract available"):
            r["abstract"] = ""
        r["note"] = ""
        r["ta"] = r["reason"] = ""
    rows.sort(key=lambda r: ORDER[r["source"]])
    count = Counter()
    for r in rows:
        count[r["source"]] += 1
        r["id"] = f'{PREFIX[r["source"]]}_{count[r["source"]]:03d}'
        r["nt"] = re.sub(r"[^a-z0-9]", "", r["title"].lower())
    return rows


# ---------------------------------------------------------- duplicados
def is_frontmatter(r):
    """Índices de proceedings, prefácios e semelhantes: não são estudos."""
    t = r["type"].lower().replace("_", " ")
    if "conference review" in t or t in ("proceedings", "editorial", "erratum"):
        return True
    if re.match(r"^(preface|foreword|introduction to the|proceedings of|front matter)", r["title"], re.I):
        return True
    return r["source"] == "Scopus" and not r["doi"] and bool(
        re.search(r"\b(conference|proceedings|symposium|workshop)\b", r["title"], re.I))


def deduplicate(rows):
    parent = list(range(len(rows)))
    flagged = set()

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b, rule):
        ra, rb = rows[a], rows[b]
        if rule != "doi":
            if is_frontmatter(ra) or is_frontmatter(rb):
                return
            if ra["doi"] and rb["doi"] and ra["doi"] != rb["doi"]:
                flagged.add(tuple(sorted((a, b))))
                return
            if rule == "fuzzy" and re.findall(r"\d+", ra["title"]) != re.findall(r"\d+", rb["title"]):
                return
        x, y = find(a), find(b)
        if x != y:
            parent[y] = x

    buckets = defaultdict(list)
    for i, r in enumerate(rows):
        if r["doi"]:
            buckets[("doi", r["doi"])].append(i)
        if len(r["nt"]) > 15:
            buckets[("title", r["nt"])].append(i)
    for (rule, _), idx in buckets.items():
        for x in range(len(idx)):
            for y in range(x + 1, len(idx)):
                union(idx[x], idx[y], rule)

    long_titles = [i for i, r in enumerate(rows) if len(r["nt"]) > 25]
    for a in range(len(long_titles)):
        for b in range(a + 1, len(long_titles)):
            i, j = long_titles[a], long_titles[b]
            if find(i) == find(j):
                continue
            ti, tj = rows[i]["nt"], rows[j]["nt"]
            if abs(len(ti) - len(tj)) > 0.15 * max(len(ti), len(tj)):
                continue
            sm = difflib.SequenceMatcher(None, ti, tj, autojunk=False)
            if sm.real_quick_ratio() >= FUZZY_THRESHOLD and sm.quick_ratio() >= FUZZY_THRESHOLD \
                    and sm.ratio() >= FUZZY_THRESHOLD:
                union(i, j, "fuzzy")

    groups = defaultdict(list)
    for i in range(len(rows)):
        groups[find(i)].append(i)
    for members in groups.values():
        keep = min(members, key=lambda i: (PRIORITY[rows[i]["source"]], i))
        by_doi = defaultdict(list)          # DOIs diferentes nunca se fundem
        for i in members:
            by_doi[rows[i]["doi"] or rows[keep]["doi"] or "_"].append(i)
        for sub in by_doi.values():
            k = keep if keep in sub else min(sub, key=lambda i: (PRIORITY[rows[i]["source"]], i))
            for i in sub:
                rows[i]["dup"] = "No" if i == k else "Yes"
                rows[i]["dup_of"] = "" if i == k else rows[k]["id"]

    for a, b in flagged:
        rows[a]["note"] += f"Mesmo título que {rows[b]['id']} (DOI diferente): possível mesmo estudo. "
        rows[b]["note"] += f"Mesmo título que {rows[a]['id']} (DOI diferente): possível mesmo estudo. "
    for r in rows:
        if is_frontmatter(r):
            r["note"] = "Índice de proceedings / prefácio: não é um estudo primário. " + r["note"]
        if not r["abstract"].strip():
            r["note"] += "Sem abstract no export. "
        r["note"] = r["note"].strip()
    return rows


# ---------------------------------------------------------------- saídas
SCREENING_HEADER = ["Study_ID", "Source", "Title", "Year", "Duplicate?", "Screen: Title/Abs", "Screen: Full-Text",
                    "Exclusion_Reason", "Final_Eligibility", "Duplicate_of", "DOI", "Authors", "Venue",
                    "Abstract", "Notes"]


def screening_row(r):
    """Uma linha com as mesmas colunas (A a O) da folha Screening do PRISMA.xlsx."""
    year = int(r["year"]) if r["year"].isdigit() else r["year"]
    return [r["id"], r["source"], r["title"], year, r["dup"], r.get("ta") or None, None, r.get("reason") or None, None,
            r["dup_of"] or None, r["doi"] or None, r["authors"] or None, r["venue"] or None,
            r["abstract"] or None, r["note"] or None]


def read_xlsx_sheet(path, sheet_name):
    """Lê uma folha de um .xlsx só com a biblioteca padrão. Devolve uma lista de linhas (listas de valores)."""
    import zipfile
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
          "p": "http://schemas.openxmlformats.org/package/2006/relationships"}
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).findall("p:Relationship", ns)}
    target = None
    for s in wb.find("m:sheets", ns).findall("m:sheet", ns):
        if s.get("name") == sheet_name:
            target = rels[s.get("{%s}id" % ns["r"])]
    if target is None:
        sys.exit(f"Não encontrei a folha {sheet_name} em {path}.")
    target = target.lstrip("/")
    target = target if target.startswith("xl/") else "xl/" + target
    out = []
    for row in ET.fromstring(z.read(target)).iter("{%s}row" % ns["m"]):
        vals = {}
        for c in row.findall("m:c", ns):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            t, v = c.get("t"), c.find("m:v", ns)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
            else:
                val = v.text if v is not None else None
            vals[col] = val
        out.append(vals)
    return out


def carry_over(rows, previous_xlsx):
    """Copia as decisões de título/abstract de um PRISMA.xlsx anterior, ligando os registos por DOI ou título."""
    prev = read_xlsx_sheet(previous_xlsx, "Screening")[1:]
    by_doi, by_title = {}, {}
    for v in prev:
        if not v.get("F"):
            continue
        d = (v.get("K") or "").strip().lower()
        t = re.sub(r"[^a-z0-9]", "", (v.get("C") or "").lower())
        rec = (v.get("A"), v.get("F"), v.get("H") or "", v.get("O") or "")
        if d:
            by_doi[d] = rec
        if len(t) > 15:
            by_title[t] = rec
    n = 0
    for r in rows:
        if r["dup"] != "No":
            continue
        rec = by_doi.get(r["doi"]) if r["doi"] else None
        rec = rec or by_title.get(r["nt"])
        if rec:
            old_id, ta, reason, note = rec
            r["ta"], r["reason"] = ta, reason
            r["note"] = (note + " " if note else "") + f"[Decisão anterior: {old_id}]"
            n += 1
    return n


def write_xlsx(rows, path):
    """Escreve um .xlsx simples sem bibliotecas externas (só a biblioteca padrão do Python)."""
    import zipfile
    from xml.sax.saxutils import escape

    def col(n):
        s = ""
        while n:
            n, rem = divmod(n - 1, 26)
            s = chr(65 + rem) + s
        return s

    def cell(ref, v):
        if v is None or v == "":
            return ""
        if isinstance(v, int):
            return f'<c r="{ref}"><v>{v}</v></c>'
        v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v))[:32000]
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>'

    data = [SCREENING_HEADER] + [screening_row(r) for r in rows]
    sheet_rows = []
    for i, values in enumerate(data, start=1):
        cells = "".join(cell(f"{col(j)}{i}", v) for j, v in enumerate(values, start=1))
        sheet_rows.append(f'<row r="{i}">{cells}</row>')
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
             'state="frozen"/></sheetView></sheetViews>'
             f'<sheetData>{"".join(sheet_rows)}</sheetData>'
             f'<autoFilter ref="A1:O{len(data)}"/></worksheet>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Screening" sheetId="1" r:id="rId1"/></sheets>'
            '<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">'
            f"Screening!$A$1:$O${len(data)}</definedName></definedNames></workbook>",
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)


def ris_type(r):
    t = r["type"].upper()
    if r["source"] == "arXiv":
        return "UNPB"
    if "JOUR" in t or t == "ARTICLE" or "JOURNAL" in t:
        return "JOUR"
    if "CHAP" in t or t == "INBOOK":
        return "CHAP"
    if t == "BOOK":
        return "BOOK"
    if "THESIS" in t:
        return "THES"
    if "CONF" in t or "PROCEEDINGS" in t:
        return "CONF"
    return "GEN"


def write_ris(rows, path):
    out = []
    for r in rows:
        if r["dup"] != "No":
            continue
        lines = [f"TY  - {ris_type(r)}", f"TI  - {r['title']}"]
        lines += [f"AU  - {a.strip()}" for a in r["authors"].split(";") if a.strip()]
        for key, tag in (("year", "PY"), ("venue", "T2"), ("doi", "DO")):
            if r[key]:
                lines.append(f"{tag}  - {r[key]}")
        if r["abstract"]:
            lines.append("AB  - " + re.sub(r"\s+", " ", r["abstract"]))
        if r["url"]:
            lines.append(f"UR  - {r['url']}")
        lines += [f"CN  - {r['id']}", f"KW  - fonte: {r['source']}"]   # CN = Call Number no Zotero
        if is_frontmatter(r):
            lines.append("KW  - nota: índice de proceedings")
        if "possível mesmo estudo" in r["note"]:
            lines.append("KW  - nota: possível mesmo estudo")
        if not r["abstract"].strip():
            lines.append("KW  - nota: sem abstract")
        lines.append("ER  - ")
        out.append("\n".join(lines))
    Path(path).write_text("\n\n".join(out) + "\n", encoding="utf-8")


def fill_prisma(rows, path, force=False):
    try:
        import openpyxl
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError:
        print("Aviso: o openpyxl não está instalado, por isso não preenchi o PRISMA.xlsx diretamente.\n"
              "  Abre o screening_all.xlsx, copia as linhas a partir da A2 e cola na folha Screening (célula A2).\n"
              "  No Flowchart, substitui 500 por 2000 nas fórmulas (Ctrl+H, procurar em: Fórmulas).")
        return False
    wb = openpyxl.load_workbook(path)
    sc = wb["Screening"]
    decided = sum(1 for r in range(2, sc.max_row + 1) for c in range(6, 10) if sc.cell(r, c).value not in (None, ""))
    if decided and not force:
        sys.exit(f"A folha Screening já tem {decided} decisões de screening (colunas F a I). "
                 "Não a vou apagar. Se quiseres mesmo substituir, corre outra vez com --forcar.")
    if sc.max_row > 1:
        sc.delete_rows(2, sc.max_row)
    extra = ["Duplicate_of", "DOI", "Authors", "Venue", "Abstract", "Notes"]
    for j, h in enumerate(extra, start=10):
        sc.cell(1, j, h).font = copy.copy(sc["I1"].font)
    for i, r in enumerate(rows, start=2):
        for j, v in enumerate(screening_row(r), start=1):
            sc.cell(i, j, v)
    sc.freeze_panes = "B2"
    sc.auto_filter.ref = f"A1:O{len(rows) + 1}"
    sc.data_validations.dataValidation = []
    for col, opts in [("E", "Yes,No"), ("F", "Included,Excluded"), ("G", "Included,Excluded"),
                      ("H", "EXC_ENV,EXC_TECH,EXC_WORKLOAD,EXC_METRICS,EXC_NOFULL"), ("I", "INCLUDED,EXCLUDED")]:
        dv = DataValidation(type="list", formula1=f'"{opts}"', allow_blank=True)
        dv.add(f"{col}2:{col}2000")
        sc.add_data_validation(dv)
    fc = wb["Flowchart"]
    for line in fc.iter_rows():
        for c in line:
            if isinstance(c.value, str) and c.value.startswith("="):
                c.value = re.sub(r"(Screening![A-Z]2:[A-Z])500\b", r"\g<1>2000", c.value)
    wb.save(path)
    return True


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description="Remoção de duplicados para PRISMA")
    ap.add_argument("--pasta", default=".", help="pasta com os ficheiros raw")
    ap.add_argument("--prisma", help="PRISMA.xlsx a preencher (folha Screening)")
    ap.add_argument("--saida", default=".", help="pasta onde gravar o XLSX e o RIS (por omissão, a pasta atual)")
    ap.add_argument("--forcar", action="store_true", help="substituir a folha Screening mesmo que já tenha decisões")
    ap.add_argument("--anterior", help="PRISMA.xlsx de uma pesquisa anterior, para reaproveitar as decisões de screening")
    args = ap.parse_args()
    folder = Path(args.pasta)

    rows = load_all(folder)
    if not rows:
        sys.exit(f"Não encontrei ficheiros raw em {folder.resolve()}. "
                 "Corre o script a partir da pasta Thesis e indica a pasta com --pasta.")
    print("Registos lidos por base:", dict(Counter(r["source"] for r in rows)), "| total:", len(rows))
    print("A procurar duplicados (pode demorar um minuto)...")
    rows = deduplicate(rows)

    dups = sum(r["dup"] == "Yes" for r in rows)
    print(f"Duplicados: {dups} | Únicos para screening: {len(rows) - dups}")
    print("Únicos por base:", dict(Counter(r["source"] for r in rows if r["dup"] == "No")))
    if args.anterior:
        n = carry_over(rows, args.anterior)
        print(f"Decisões reaproveitadas de {args.anterior}: {n} | Registos novos por decidir: {len(rows) - dups - n}")

    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)
    try:
        write_xlsx(rows, out / "screening_all.xlsx")
    except PermissionError:
        sys.exit("Não consegui gravar o screening_all.xlsx. Se estiver aberto no Excel, fecha-o e corre outra vez.")
    write_ris(rows, out / "screening_unique.ris")
    print(f"Criados em {out.resolve()}: screening_all.xlsx e screening_unique.ris")
    if args.prisma:
        try:
            done = fill_prisma(rows, args.prisma, args.forcar)
        except PermissionError:
            sys.exit(f"Não consegui gravar {args.prisma}. Fecha o ficheiro no Excel e corre outra vez.")
        if done:
            print(f"Folha Screening preenchida em {args.prisma} (abre no Excel para recalcular o Flowchart)")


if __name__ == "__main__":
    main()