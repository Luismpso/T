# LLM-based agents for resource allocation on shared cloud platforms: materials of the dissertation

This repository holds the data and code of the master's dissertation *Agent-Driven Resource Optimization for Heterogeneous Workloads in Azure ML* (Luís Miguel Pereira Silva, MSc in Artificial Intelligence, University of Minho, in preparation): the systematic literature review of Chapter 2 and the first results of Chapter 4.

## Systematic review (Chapter 2)

The reporting of the review is inspired by PRISMA 2020; the records were screened and the data extracted by a single reviewer, the author.

**Review question.** In machine learning pipelines and other workloads that run on shared cloud platforms (P), how do agents based on large language models (LLMs) (I), compared with classical, non-agentic methods (C), allocate and configure resources, and with what effect on cost, runtime and queue latency (O)?

**Sources.** Scopus, IEEE Xplore, the ACM Digital Library and arXiv, searched on 5 November 2026 (the queries are reproduced in Appendix A of the dissertation), and backward and forward citation searching from the included studies, run on 9 December 2026.

### Contents

| Path | What it is |
|---|---|
| `data/PRISMA.xlsx` | Screening record of the database search: one row per record, with the decision at each stage, the exclusion code and a note explaining the decision. Also holds the search log, the eligibility criteria and the counts of the flow diagram. |
| `data/PICO.xlsx` | Search matrix, data extraction form and extracted data of the included studies. |
| `data/Snowballing.xlsx` | Citation searching, in the same format as `PRISMA.xlsx` and `PICO.xlsx`: search log, screening record of every record found (with the included report it came from), counts of the flow diagram, criteria, and the data extracted from the new studies. |
| `data/auto_exclusions.csv` | Records flagged as probable exclusions by `auto_exclusion.py`; every flag was checked by the reviewer. |
| `data/agreement/Kappa_triagem.xlsx` | Form and computation of the agreement between two reviewers (Cohen's kappa) on a stratified sample of records, prepared for a second reviewer in case the review is published as an article (in Portuguese). |
| `scripts/screening/` | `dedup_prisma.py` removes duplicates across the database exports; `auto_exclusion.py` flags probable exclusions. Usage is described at the top of each script (in Portuguese). |
| `scripts/appendix_b/` | The same two scripts as they are printed in Appendix B of the dissertation: shorter, in English and with the rules only. They give the same result for each of the 1584 records. Usage: `python scripts/appendix_b/dedup_prisma.py FOLDER`, with the exports in `FOLDER`. |
| `scripts/agreement/kappa_files.py` | Draws the stratified sample for the second reviewer and builds the agreement workbook. |
| `scripts/snowballing/` | Citation-search pipeline (see below). |
| `preliminary/pai_trace/` | Scripts and results of the first results of Chapter 4, on the GPU trace of Alibaba PAI (see [Preliminary results](#preliminary-results-chapter-4)). |

Abstracts are not distributed: the columns that held them are empty. The exports of the databases and the full texts are not included either; the exports can be reproduced with the queries in Appendix A of the dissertation.

Appendix B of the dissertation gives the SHA-256 digest of the three workbooks `data/PRISMA.xlsx`, `data/PICO.xlsx` and `data/Snowballing.xlsx`, so that a reader can check that a copy is the one used there (`sha256sum data/*.xlsx`). They must therefore not be saved again without updating the appendix.

### Citation searching

Requirements: Python 3.10 or later, `pip install -r requirements.txt`, and `pdftotext` (Poppler) to extract the text of the full texts. Paths are set in `scripts/snowballing/config.py`; intermediate files, the cache of API responses and downloaded PDFs go to `work/`, which is not versioned. Run the scripts from `scripts/snowballing/`, in this order:

1. `snow_collect.py`: finds the reports of the included studies (the seeds) in OpenAlex.
2. `snow_fetch.py`: collects their references and the works that cite them from OpenAlex.
3. `snow_s2.py`: collects the works that cite them from Semantic Scholar.
4. `snow_pdfrefs.py`: parses the reference lists of the full texts (expects `pdftotext` output in `work/papers_txt`, named `<Study_ID>_*.txt`).
5. `snow_process.py`: merges the records, resolves the references found only in the PDFs and removes duplicates, including records already retrieved by the database search.
6. `snow_ta.py`: applies the keyword rules and the screening decisions recorded for the remaining records.
7. `snow_oa.py`: looks for open-access full texts of the records retained.
8. `snow_decisions.py`: the automatic rule on citation links, the full-text decisions, the scope of the citation search and the data extracted (data, imported by the next script).
9. `snow_workbook.py <private.xlsx> <public.xlsx>`: writes the workbook in the format of `PRISMA.xlsx` and `PICO.xlsx`, with and without abstracts.

The APIs change over time, so a new run may find a slightly different set of records; the record of what was found and decided is `data/Snowballing.xlsx`.

To keep the citation search small and automatic, only the records linked to at least two included studies (cited by or citing two or more of them, with the reports of the same study counted once) were screened. The others, 1918 of the 2072 new records, are coded `EXC_CIT_LINK` in the Screening sheet of `data/Snowballing.xlsx`; the threshold is `MIN_LINKS` in `snow_decisions.py`.

The citation search was also restricted to the core of the review question: studies of cloud data centres and clusters, that measure an effect on cost, runtime, latency, utilisation or SLO violations, and that were published in venues covered by the four databases searched. Reports that met the eligibility criteria but fell outside this scope are coded `EXC_CIT_EDGE`, `EXC_CIT_OUTCOME` or `EXC_CIT_VENUE`. Of the 154 records screened, 15 reports were assessed in full and 6 studies were included.

## Preliminary results (Chapter 4)

`preliminary/pai_trace/` reproduces the first results of Section 4.3, computed on the public GPU trace of Alibaba PAI, [cluster-trace-gpu-v2020](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-gpu-v2020), which is not redistributed here. From the root of the repository, with the requirements above:

1. `python preliminary/pai_trace/download_trace.py` downloads the task, sensor and group-tag tables of the trace (about 500 MB) to `work/pai_trace/`, checks them against the checksums published with the trace and extracts them (about 1.3 GB).
2. `python preliminary/pai_trace/pai_analysis.py` writes `preliminary/pai_trace/results/pai_results.json`, in about a minute: the resources used by the instances of the tasks that terminated normally against those they requested, how often jobs are run again, and the coverage and memory saving of the rule that recommends the largest peak memory of the last *k* finished runs of the same job, with a margin.

The file in `results/` is the one used in the dissertation. The authors of the trace ask those who use it to cite their paper: Q. Weng et al., *MLaaS in the Wild: Workload Analysis and Scheduling in Large-Scale Heterogeneous GPU Clusters*, NSDI 2022.

## Use of AI

The code in this repository was generated by AI. The reading was done by the author, who read the title and abstract of every record screened and then the full text of every report assessed, and who made all the decisions. The sources gave no abstract for 50 of the 1434 records screened (38 in the database search, 12 in the citation search); these were judged on the title and, where given, the keywords.

An AI assistant (Claude, Anthropic) also worked on the data:

- In the citation search, it proposed a decision for each record and the data of the new studies, and the author checked every proposal, as described in Section 2.1 of the dissertation. In the notes of `Snowballing.xlsx`, "revisto pelo título" (checked by title) describes how a proposal was made.
- In the database search, it filled in the `Code_*` columns of `PICO.xlsx`, which group the author's entries into categories, corrected the entries of one study and completed six screening notes. No decision was changed.

## Licence

Code: MIT (see `LICENSE`). Data in `data/`: CC BY 4.0 (see `LICENSE-DATA.md`).

## How to cite

Silva, L. M. P. *Agent-Driven Resource Optimization for Heterogeneous Workloads in Azure ML*. Master's dissertation, University of Minho, in preparation.
