import sys, pypdf
r = pypdf.PdfReader(sys.argv[1])
print("encrypted:", r.is_encrypted, "| pages:", len(r.pages))
for i, pg in enumerate(r.pages, 1):
    res = pg["/Resources"] if "/Resources" in pg else {}
    fonts = res["/Font"] if "/Font" in res else {}
    print("page", i, "| text chars:", len(pg.extract_text() or ""), "| fonts:", len(fonts))
