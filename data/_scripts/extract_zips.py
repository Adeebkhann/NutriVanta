"""Safely extract the downloaded FDC zips into raw_sources/<dataset>/extracted/ (flat names, csv/pdf only)."""
import sys, zipfile, os, pathlib, shutil
base = pathlib.Path(__file__).resolve().parent.parent / "food" / "raw_sources"
for z in base.glob("*/*.zip"):
    out = z.parent / "extracted"; out.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as f:
        for i in f.infolist():
            name = os.path.basename(i.filename)
            if not name or not name.lower().endswith((".csv", ".pdf")) or i.file_size > 500_000_000:
                continue
            with f.open(i) as src, open(out / name, "wb") as dst:
                shutil.copyfileobj(src, dst)
    print(z.name, sorted((p.name, p.stat().st_size) for p in out.iterdir()))
