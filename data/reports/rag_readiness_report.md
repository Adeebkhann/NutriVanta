# RAG readiness report

Date: 2026-12-14. Written for: the founder and the developers who will build the assistant.

**Verdict:** enough for a narrow demonstration after the gaps below are handled. No index or embeddings were created.

## Inventory
15 documents, 428 chunks. Approved: 14 documents with 397 citable chunks. 9 chunks are marked not citable.

| Source | Title | Published | Jurisdiction | Citable/all chunks | Status |
|---|---|---|---|---|---|
| us-dga-2025-2030 | Dietary Guidelines for Americans, 2025-2030 | 2026-01 | United States | 22/23 | Candidate |
| us-dga-2020-2025 | Dietary Guidelines for Americans, 2020-2025 | 2020-12 | United States | 81/86 | Approved |
| uk-eatwell-booklet | The Eatwell Guide: helping you eat a healthy, balanced diet (booklet) | 2018-09 | United Kingdom | 16/18 | Approved |
| us-fda-nutrition-label | How to Understand and Use the Nutrition Facts Label | 2024-03-05 | United States | 13/13 | Approved |
| us-medlineplus-vegetarian | Vegetarian Diet (MedlinePlus health topic summary) | not stated | United States | 1/1 | Approved |
| pmc10989233 | Cereals and cereal products – a scoping review for Nordic Nutrition Recommendations 2023 | 2024-02-14 | Nordic and Baltic countries | 17/18 | Approved |
| pmc10989235 | Legumes and pulses - a scoping review for Nordic Nutrition Recommendations 2023 | 2024-03-26 | Nordic and Baltic countries | 17/17 | Approved |
| pmc10845895 | Vegetables, fruits, and berries – a scoping review for Nordic Nutrition Recommendations 2023 | 2024-01-25 | Nordic and Baltic countries | 22/22 | Approved |
| pmc10619389 | Dietary fiber – a scoping review for Nordic Nutrition Recommendations 2023 | 2023-10-18 | Nordic and Baltic countries | 30/30 | Approved |
| pmc10870973 | Iron – a background article for the Nordic Nutrition Recommendations 2023 | 2024-02-08 | Nordic and Baltic countries | 62/62 | Approved |
| pmc5188422 | Vitamin B12 among Vegetarians: Status, Assessment and Supplementation | 2016-11-29 | not stated | 31/31 | Approved |
| pmc10417564 | Plant Proteins: Methods of Quality Assessment and the Human Health Benefits of Pulses | 2023-07-25 | not stated | 25/25 | Approved |
| pmc8537570 | Plant-Based Dietary Practices and Socioeconomic Factors That Influence Anemia in India | 2021-10-09 | India | 30/30 | Approved |
| pmc10755415 | Intake of ultra-processed food, dietary diversity and the risk of nutritional inadequacy among adults in India | 2023-10-02 | India | 23/23 | Approved |
| pmc13053941 | Urban Consumer Behaviors in Kochi, India: Food Choice Motivations, Food Label Literacy, and Nutrition Panel Use | 2026-04-06 | India | 29/29 | Approved |

## Metadata coverage
Fields left empty (number of documents): applicable_population 1, currency_status 9, edition_or_version 1, jurisdiction 2, page_count 12, publication_date 1. Unknown values are left empty, not guessed.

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
