import pandas as pd
from pathlib import Path

# ---------- File paths you will run locally ----------
scopus_path = "scopus.csv"          # <-- change if needed
wos_path    = "webofscience.xls"   # <-- change if needed (.xls/.xlsx)

# ---------- Minimal readers ----------
def read_scopus_csv(path):
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            df = pd.read_csv(path, dtype=str, encoding=enc)
            break
        except Exception:
            df = None
    if df is None:
        raise RuntimeError(f"Could not read Scopus CSV: {path}")
    df.columns = [c.strip() for c in df.columns]
    df["__source"] = "Scopus"
    return df

def read_wos_excel(path):
    df = pd.read_excel(path, dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df["__source"] = "Web of Science"
    return df

# ---------- Shared schema (unified_name -> [Scopus candidates, WoS candidates]) ----------
SCHEMA = {
    "authors":            (["Authors"],                               ["Authors"]),
    "title":              (["Title"],                                  ["Article Title"]),
    "year":               (["Year"],                                   ["Publication Year"]),
    "source_title":       (["Source title"],                           ["Source Title"]),
    "doi":                (["DOI"],                                    ["DOI"]),
    "abstract":           (["Abstract"],                               ["Abstract"]),
    "author_keywords":    (["Author Keywords"],                        ["Author Keywords"]),
    "index_keywords":     (["Index Keywords"],                         ["Keywords Plus", "Index Keywords"]),
    "times_cited":        (["Cited by"],                               ["Times Cited, WoS Core", "Times Cited, All Databases"]),
}

def pick_first_existing(df, candidates):
    for c in candidates:
        for col in df.columns:
            if col.strip().lower() == c.strip().lower():
                return col
    return None

def harmonize(df, source):
    out = {}
    for unified, (scopus_cols, wos_cols) in SCHEMA.items():
        candidates = scopus_cols if source == "Scopus" else wos_cols
        col = pick_first_existing(df, candidates)
        out[unified] = df[col] if col is not None else pd.Series([pd.NA] * len(df))
    out_df = pd.DataFrame(out)
    out_df["__source"] = source
    return out_df

# ---------- Load ----------
scopus_raw = read_scopus_csv(scopus_path)
wos_raw    = read_wos_excel(wos_path)

scopus_h = harmonize(scopus_raw, "Scopus")
wos_h    = harmonize(wos_raw,    "Web of Science")

# Keep only columns that are present in BOTH exports based on the schema
shared_cols = []
for unified, (sc, wc) in SCHEMA.items():
    sc_present = pick_first_existing(scopus_raw, sc) is not None
    wc_present = pick_first_existing(wos_raw, wc) is not None
    if sc_present and wc_present:
        shared_cols.append(unified)

# Make sure we keep title/year even if not in shared_cols (for de-dup)
for must in ("title", "year"):
    if must not in shared_cols:
        shared_cols.append(must)

scopus_keep = scopus_h[shared_cols + ["__source"]]
wos_keep    = wos_h[shared_cols + ["__source"]]

# ---------- Merge and simple de-dup (title + year) ----------
combined = pd.concat([scopus_keep, wos_keep], ignore_index=True)

# Simple drop_duplicates on exact Title + Year (as requested)
final = combined.drop_duplicates(subset=["title", "year"], keep="first")

# Optional: order columns
preferred_order = [
    "title", "authors", "year", "source_title",
    "doi", "abstract", "author_keywords", "index_keywords", "times_cited",
]
cols = [c for c in preferred_order if c in final.columns] + [c for c in final.columns if c not in preferred_order]
final = final[cols]

# ---------- Save ----------
final.to_csv("merged_bibliography.csv", index=False, encoding="utf-8-sig")

print(f"Done. Rows in merged (deduped): {len(final)}")
print("Saved → merged_bibliography.csv")
