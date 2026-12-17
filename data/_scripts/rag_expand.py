"""Adds CC BY 4.0 PMC articles to the RAG library. Usage: python -X utf8 rag_expand.py PMC123 PMC456 ...

For each article: download the JATS XML unchanged from the PMC cloud bucket, require CC BY 4.0 in BOTH the article's own licence element and
PMC's metadata, extract text with the same code used for the first 10 articles, chunk it, write chunks and a registry record.
Articles that fail any check are skipped and listed. Existing sources are not touched.
"""
import hashlib, json, os, re, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "rag_process.py"), encoding="utf-8").read().split("# ---------- source definitions ----------")[0]
G = {"__file__": os.path.join(HERE, "rag_process.py")}
exec(src, G)
ws, wc, jats, chunk, flags, RAG = G["ws"], G["wc"], G["jats"], G["chunk"], G["flags"], G["RAG"]
S3 = "https://pmc-oa-opendata.s3.amazonaws.com/"
TODAY = time.strftime("%Y-%m-%d")
SKIP_HEAD = re.compile(r"(conflicts? of interest|funding|acknowledge?ments?|authors?.? contributions?|data availability|institutional review|informed consent|ethic|abbreviations|supplementary|references)", re.I)


def fetch(url):
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edu-research-fetch/1.0"}), timeout=120).read()
        except Exception:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("download failed: " + url)


def meta_for(root, pid, topic_tags):
    am = root.find(".//article-meta")
    names = []
    for c in am.findall('.//contrib[@contrib-type="author"]'):
        sn, gn = c.findtext(".//surname"), c.findtext(".//given-names")
        if sn:
            names.append(ws("%s %s" % (gn or "", sn)))
    dates = {}
    for d in am.findall("pub-date"):
        k = d.get("pub-type") or d.get("date-type")
        y, m, dd = d.findtext("year"), d.findtext("month"), d.findtext("day")
        dates[k] = "-".join([y] + ([m.zfill(2)] if m else []) + ([dd.zfill(2)] if m and dd else []))
    date = dates.get("epub") or dates.get("pub") or next(iter(dates.values()), None)
    lic = am.find(".//permissions/license")
    lp = ws("".join(lic.find("license-p").itertext()))
    ref = next((e.text for e in lic.iter() if e.tag.endswith("license_ref")), None) or next((v for k, v in lic.attrib.items() if k.endswith("href")), None)
    assert ref and ref.rstrip("/").endswith("/by/4.0"), (pid, ref)
    journal, vol, doi = root.findtext(".//journal-title"), am.findtext("volume"), am.findtext('article-id[@pub-id-type="doi"]')
    title = ws("".join(am.find(".//article-title").itertext()))
    return dict(
        title=title, author=", ".join(names), publisher=root.findtext(".//publisher-name"), publication_date=date,
        edition_or_version="PMC%s.1; %s %s; doi:%s" % (pid, journal, vol or "", doi),
        licence_name="CC BY 4.0", licence_url=ref, licence_statement_quoted=lp,
        reuse_permissions="Share and adapt for any purpose, including commercial, with attribution and indication of changes. Third-party material within the article may carry other terms; tables and figures were not extracted.",
        commercial_use_allowed=True,
        attribution_requirements="%s. %s. %s. doi:%s. CC BY 4.0; indicate changes (text extracted and chunked)." % (", ".join(names), title, journal, doi),
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC%s/" % pid, document_type="peer-reviewed journal article (JATS XML)",
        jurisdiction=None, applicable_population="not restricted by the article; may describe a specific population or region in its text",
        topic_tags=topic_tags, currency_status=None,
        verification_status="verified: CC BY 4.0 in the article licence element and in PMC cloud metadata (license_code); checked by the collecting agent only. Scientific content is the authors', not independently reviewed.",
    )


def main(ids):
    reg_path = os.path.join(RAG, "source_registry", "sources.json")
    registry = json.load(open(reg_path, encoding="utf-8"))
    have = {s["source_id"] for s in registry}
    skipped = []
    for pid in ids:
        pid = pid.replace("PMC", "")
        sid = "pmc" + pid
        if sid in have:
            continue
        try:
            info = json.loads(fetch(f"{S3}PMC{pid}.1/PMC{pid}.1.json"))
            assert info.get("license_code") == "CC BY" and not info.get("is_retracted"), ("metadata licence", info.get("license_code"))
            raw = fetch(f"{S3}PMC{pid}.1/PMC{pid}.1.xml")
            d = os.path.join(RAG, "original_documents", sid)
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, f"PMC{pid}.1.xml")
            open(path, "wb").write(raw)
            full, units, root = jats(path)
            m = meta_for(root, pid, [])
            units = [x for x in units if not SKIP_HEAD.match((x[1] or "").split(" > ")[-1].lstrip("0123456789. ").strip())]
            units = [(x[0], "Abstract", x[2] + " (" + x[1].split(" > ")[-1].rstrip(":") + ")", x[3]) if (x[1] or "").startswith("Abstract > ") else x for x in units]
            ch = chunk(units, False)
            if len(ch) < 5:
                raise AssertionError("too little text extracted")
            method = "JATS XML parse (abstract and body paragraphs; tables, figures, references and back matter excluded)"
            open(os.path.join(RAG, "extracted_text", sid + ".txt"), "w", encoding="utf-8", newline="").write(full)
            with open(os.path.join(RAG, "chunks", sid + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
                for i, c in enumerate(ch, 1):
                    f.write(json.dumps(dict(document_id=sid, chunk_id="%s-c%04d" % (sid, i), source_id=sid, page_number=c["page"], section_heading=c["head"],
                                            paragraph_reference="; ".join(c["refs"]), original_text=c["text"], extraction_method=method,
                                            scope_flag=flags(c["text"], c["head"]), citable=True, not_citable_reason=None), ensure_ascii=False) + "\n")
            registry.append(dict(source_id=sid, **m, download_url=f"{S3}PMC{pid}.1/PMC{pid}.1.xml", retrieval_date=TODAY, page_count=None,
                                 checksum="sha256:" + hashlib.sha256(raw).hexdigest(), original_file=f"original_documents/{sid}/PMC{pid}.1.xml",
                                 chunk_count=len(ch), collection_status="approved_for_demonstration"))
            print("ok  ", sid, m["publication_date"], len(ch), "chunks |", m["title"][:90], flush=True)
            time.sleep(1)
        except Exception as e:
            skipped.append((sid, repr(e)[:150]))
            print("SKIP", sid, repr(e)[:150], flush=True)
    json.dump(registry, open(reg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("registry now", len(registry), "sources; skipped", len(skipped))


if __name__ == "__main__":
    main(sys.argv[1:])
