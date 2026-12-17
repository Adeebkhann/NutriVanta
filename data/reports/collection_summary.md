# Collection summary and readiness

Date: 2026-12-14. Written for: the founder, before the product requirements are revised.

## Collected (files in `data/`)
- RAG: 15 original documents, extracted text, 428 chunks, source and rejection registries (`rag/`).
- Food: USDA Foundation 10/2026, USDA SR Legacy 04/2018 and CoFID 2021 downloads; 58 candidate and 49 approved records (`food/`).
- Recipes: 12 candidates, 3 independently checked (`recipes/`).
- Reports: `licence_audit.md` (URLs, licences, rejections), `data_quality_report.md` (food, recipes, gaps, risks), `rag_readiness_report.md` (documents, metadata, retrieval).
- `_scripts/`: the throwaway collection and checking scripts. They are not application code.

## Classification
| Class | RAG documents | Food records | Recipes |
|---|---|---|---|
| Approved for demonstration | 14 | 49 | 3 (not allergy cleared) |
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
