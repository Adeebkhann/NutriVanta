"""Adds review flags to chunk and source records (text unchanged) and writes the last two reports. Stdlib only."""
import json, pathlib
D=pathlib.Path(__file__).resolve().parents[1]
bad={'us-dga-2020-2025':{'0005':'starts mid-sentence','0008':'figure/table debris and footer','0018':'two columns interleaved','0031':'footnote splits a sentence','0035':'table debris'},
     'uk-eatwell-booklet':{'0004':'image labels corrupt text','0006':'image labels corrupt text'},
     'us-dga-2025-2030':{'0002':'signatures and broken footnote links'},'pmc10989233':{'0005':'commissioning boilerplate'}}
P=D/'rag/source_registry/sources.json'
raw=json.loads(P.read_text(encoding='utf-8')); S=raw if isinstance(raw,list) else raw['sources']
stats={}; marked=0
for s in S:
    i=s['source_id']; p=D/f'rag/chunks/{i}.jsonl'
    rows=[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
    for r in rows:
        why=next((v for k,v in bad.get(i,{}).items() if r['chunk_id'].endswith(k)),None)
        r['citable']=why is None; r['not_citable_reason']=why; marked+=why is not None
    p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    s['collection_status']='candidate_requires_review' if i=='us-dga-2025-2030' else 'approved_for_demonstration'
    stats[i]=(len(rows),sum(r['citable'] for r in rows))
P.write_text(json.dumps(raw,indent=1,ensure_ascii=False),encoding='utf-8')
ok=[s for s in S if s['collection_status']=='approved_for_demonstration']
usable=sum(stats[s['source_id']][1] for s in ok); total=sum(a for a,b in stats.values())
inv='\n'.join(f"| {s['source_id']} | {s['title']} | {s['publication_date'] or 'not stated'} | {s['jurisdiction'] or 'not stated'} | {stats[s['source_id']][1]}/{stats[s['source_id']][0]} | {'Approved' if s in ok else 'Candidate'} |" for s in S)
nulls={}
for s in S:
    for k,v in s.items():
        if v in (None,'',[]): nulls[k]=nulls.get(k,0)+1
(D/'reports/rag_readiness_report.md').write_text(f"""# RAG readiness report

Date: 2026-12-14. Written for: the founder and the developers who will build the assistant.

**Verdict:** enough for a narrow demonstration after the gaps below are handled. No index or embeddings were created.

## Inventory
{len(S)} documents, {total} chunks. Approved: {len(ok)} documents with {usable} citable chunks. {marked} chunks are marked not citable.

| Source | Title | Published | Jurisdiction | Citable/all chunks | Status |
|---|---|---|---|---|---|
{inv}

## Metadata coverage
Fields left empty (number of documents): {', '.join(f'{k} {v}' for k,v in sorted(nulls.items()))}. Unknown values are left empty, not guessed.

Missing before build:
- `supersedes` / `superseded_by`; `currency_status` is free text and mostly empty.
- Version, population, jurisdiction and diet fields are on sources, not chunks. Join them at retrieval.
- Chunk IDs are sequential and would shift on re-chunking. Tie them to the source checksum and edition.
- DGA page numbers are PDF page positions, not printed page numbers. DGA 2020 headings are chapter level only.
- `scope_flag` is keyword-based: it over-flags and also misses passages (an Eatwell dose passage is not flagged as supplement dosing). Do not use it as the safety control.

## Retrieval recommendation
| Method | Verdict |
|---|---|
| Document metadata filter (current, adult) | Required, first |
| Paragraph or section chunks | Keep |
| Keyword (BM25, for example SQLite FTS5) with a short synonym list | Start here: simple and inspectable |
| Vector | Add only on the trigger below |
| Hybrid with rank fusion | The form to add it in |

**Change when** a 50-question test set shows recall@5 below 85%, or paraphrased or Hinglish questions still miss after synonyms. Both thresholds are starting assumptions.

## Citations
The model returns a chunk ID and an exact quote. Code checks that the chunk was retrieved, the quote matches, and any number in the answer appears in it. Claim support is then checked; retry once, else refuse. Show title, edition, section, locator and country.

## Outdated sources
Never overwrite; add the new edition and mark the old one superseded. US DGA 2020-2025 is superseded and should be used only for labelled history questions. The 2016 B12 review and 2018 Eatwell Guide are old.

## Refusal
Before retrieval: disease treatment, pregnancy, children, weight-loss plans, supplement doses. After retrieval: refuse when evidence is weak. The assistant never decides food eligibility and never changes a plan.

## Limits of the evidence
- No Indian dietary guideline and no FSSAI label guidance. Guidance is mostly US, UK and Nordic; answers must name the country.
- Indian evidence is three articles: one narrative review and two cross-sectional studies.
- US 2025-2030 (higher protein, animal foods, full-fat dairy) conflicts with US 2020-2025 and Eatwell. Do not merge them; decide which position applies.
- Thin on calcium, vitamin D, iodine, zinc, omega-3 and millets. NIH fact sheets could not be accessed.
- Tables and figures are not chunked.
""",encoding='utf-8')
(D/'reports/collection_summary.md').write_text(f"""# Collection summary and readiness

Date: 2026-12-14. Written for: the founder, before the product requirements are revised.

## Collected (files in `data/`)
- RAG: {len(S)} original documents, extracted text, {total} chunks, source and rejection registries (`rag/`).
- Food: USDA Foundation 10/2026, USDA SR Legacy 04/2018 and CoFID 2021 downloads; 58 candidate and 49 approved records (`food/`).
- Recipes: 12 candidates, 3 independently checked (`recipes/`).
- Reports: `licence_audit.md` (URLs, licences, rejections), `data_quality_report.md` (food, recipes, gaps, risks), `rag_readiness_report.md` (documents, metadata, retrieval).
- `_scripts/`: the throwaway collection and checking scripts. They are not application code.

## Classification
| Class | RAG documents | Food records | Recipes |
|---|---|---|---|
| Approved for demonstration | {len(ok)} | 49 | 3 (not allergy cleared) |
| Candidate, needs review | 1 | none | 9 |
| Excluded: permissions, access or provenance | see licence audit | Katori | Katori and namesake |
| Excluded: data quality | none | 6 proxy, 3 unusable | none |

## What was verified, and by whom
- Food licences and values, and three recipes: a second AI agent against the raw files.
- RAG licences: the collecting agent only, from publisher pages or the article licence element. File checksums were rechecked.
- No person, lawyer or nutrition reviewer has checked anything.

## Agent views
| Agent | Position |
|---|---|
| Mary (evidence) | Usable corpus; Indian evidence weak; US editions conflict |
| Amelia (data) | Records traceable; many old or missing values; Katori not usable |
| Checker | Three recipes pass without allergy clearance; energy definitions were mixed (since separated) |
| Winston (RAG) | Demonstrable after chunk fixes; keyword retrieval first; metadata needs versioning |
| John (product) | Enough to write requirements, not enough to build the demo as described |

Disagreements and open choices:
- John would cut nutrient totals, "Like" ranking and two personas. The existing PRD includes them.
- Mary collected the supplement and iron material; John would have the assistant refuse supplement and deficiency answers.

## Readiness
**Sufficient to revise the PRD: yes. Sufficient to build the demonstration: no.**

Before building:
1. Decide how allergies are shown. With current data any allergy filter removes every checked recipe.
2. Reach enough checked recipes for swaps: at least three per meal slot.
3. Cook and weigh the dishes shown, or label them untested.
4. Fix the metadata gaps and write the 50-question test set.

## Effect on the existing documents
`_bmad-output/` already holds a PRD, UX documents and architecture that exclude AI and RAG and allow no free text. This brief adds an assistant, so they need revision. They were not changed here.
""",encoding='utf-8')
print(len(S),len(ok),total,usable,marked,nulls)
