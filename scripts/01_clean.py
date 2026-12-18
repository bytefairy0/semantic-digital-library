"""Phase 1 — clean the Goodreads CSV and select a meaningful subset.

Run from the repo root:   .venv/bin/python scripts/01_clean.py

Outputs
  data/clean/books_clean.csv    ~800 cleaned editions (the final subset)
  data/clean/pilot_50.csv       50-row pilot drawn from the subset (for Phases 2-5)
  data/clean/contributors.csv   one row per (edition, listed contributor) with a role column
  data/clean/cleaning_log.txt   counts for the report
"""
import re
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/books.csv")
OUT = Path("data/clean")
SEED = 42
TARGET_ROWS = 800
MIN_RATINGS = 100
PER_AUTHOR_CAP = 15

# Well-known authors with clear Wikidata items (helps Phase 4 linking).
ANCHOR_AUTHORS = [
    "J.K. Rowling", "J.R.R. Tolkien", "Jane Austen", "Charles Dickens", "George Orwell",
    "William Shakespeare", "Stephen King", "Agatha Christie", "Terry Pratchett", "Neil Gaiman",
    "Fyodor Dostoyevsky", "Leo Tolstoy", "Mark Twain", "Virginia Woolf", "Gabriel García Márquez",
    "Roald Dahl", "C.S. Lewis", "Haruki Murakami", "Toni Morrison", "Albert Camus",
    "Isabel Allende", "Umberto Eco", "José Saramago", "Kurt Vonnegut Jr.", "Douglas Adams",
    "Vladimir Nabokov", "Herman Melville", "Ernest Hemingway", "Paulo Coelho", "Franz Kafka",
]

# Editions whose co-listed people are genuine co-authors (checked by hand).
# Every other secondary contributor stays "unverified" (often illustrators/translators/editors).
VERIFIED_COAUTHOR_SETS = [
    {"Terry Pratchett", "Neil Gaiman"},
    {"Stephen King", "Peter Straub"},
    {"Steven D. Levitt", "Stephen J. Dubner"},
]

# Goodreads codes -> ISO 639-1 where one exists (else keep the 639-2/3 code).
LANG_MAP = {
    "eng": "en", "en-US": "en", "en-GB": "en", "en-CA": "en",
    "spa": "es", "fre": "fr", "ger": "de", "jpn": "ja", "zho": "zh", "por": "pt",
    "ita": "it", "lat": "la", "rus": "ru", "swe": "sv", "ara": "ar", "tur": "tr",
    "nl": "nl", "srp": "sr", "msa": "ms", "glg": "gl", "wel": "cy", "nor": "no",
    "gla": "gd", "grc": "grc", "enm": "enm", "ale": "ale", "mul": "mul",
}

# Rows excluded by hand because a field is clearly wrong in the source.
MANUAL_EXCLUDE = {
    "44012": "'Shield of Thunder' (David Gemmell, English novel) is tagged 'ale' (Aleut)",
}

# Same publisher written with/without a generic suffix (checked by hand; distinct
# imprints such as 'Bantam Press' vs 'Bantam' are deliberately NOT merged).
PUBLISHER_ALIASES = {
    "Anchor Books": "Anchor", "Berkley Books": "Berkley", "Del Rey Books": "Del Rey",
    "Doubleday Books": "Doubleday", "Mira Books": "Mira", "New Directions Publishing": "New Directions",
    "Plume Books": "Plume", "Schocken Books": "Schocken", "Spectra Books": "Spectra",
    "Vintage Books": "Vintage", "Scholastic Inc.": "Scholastic", "VIZ Media LLC": "VIZ Media",
    "Houghton Mifflin Company": "Houghton Mifflin", "Bloomsbury Publishing": "Bloomsbury",
    "Puffin Books": "Puffin", "Pocket": "Pocket Books", "HarperCollins Publishers": "HarperCollins",
    "Plaza & Janés Editores S.A.": "Plaza & Janés", "Plaza y Janés": "Plaza & Janés",
    "Plaza y Janes": "Plaza & Janés",
}

log_lines = []


def log(msg):
    print(msg)
    log_lines.append(msg)


def squash(s):
    """Collapse runs of whitespace (the source replaced ',' and '&' with spaces)."""
    return re.sub(r"\s+", " ", str(s)).strip()


def isbn10_ok(s):
    if not re.fullmatch(r"\d{9}[\dXx]", s):
        return False
    total = sum((10 - i) * (10 if c in "Xx" else int(c)) for i, c in enumerate(s))
    return total % 11 == 0


def isbn13_ok(s):
    if not re.fullmatch(r"\d{13}", s):
        return False
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(s))
    return total % 10 == 0


# ---------------------------------------------------------------- 1. load
bad_lines = []
df = pd.read_csv(RAW, dtype=str, engine="python",
                 on_bad_lines=lambda line: bad_lines.append(line) or None)
df.columns = [c.strip() for c in df.columns]
log(f"Raw data rows (excluding header): {len(df) + len(bad_lines)}")
log(f"Malformed rows skipped (extra comma in authors): {len(bad_lines)} "
    f"-> bookIDs {[b[0] for b in bad_lines]}")
log(f"Loaded rows: {len(df)}")

# ---------------------------------------------------------------- 2. clean fields
for col in ["title", "authors", "publisher"]:
    df[col] = df[col].map(squash)


def publisher_key(p):
    # Ignore '&' / 'and' entirely: the source often dropped the '&' ('Simon  Schuster').
    return re.sub(r"[^a-z0-9]", "", re.sub(r"&|\band\b", " ", p.lower()))


n_pub_before = df["publisher"].nunique()
df["publisher"] = df["publisher"].replace(PUBLISHER_ALIASES)
# Merge variants that differ only in case / spacing / punctuation / '&' vs 'and'.
# The source dropped '&' in many names, so prefer the spelling with '&', then the most frequent.
canonical = {}
for key, grp in df.groupby(df["publisher"].map(publisher_key))["publisher"]:
    counts = grp.value_counts()
    with_amp = [p for p in counts.index if "&" in p]
    canonical[key] = with_amp[0] if with_amp else counts.index[0]
df["publisher"] = df["publisher"].map(lambda p: canonical[publisher_key(p)])
log(f"Publisher names normalised: {n_pub_before} -> {df['publisher'].nunique()} distinct (full data)")

df["num_pages"] = pd.to_numeric(df["num_pages"], errors="coerce").astype("Int64")
df["ratings_count"] = pd.to_numeric(df["ratings_count"], errors="coerce").astype("Int64")
df["text_reviews_count"] = pd.to_numeric(df["text_reviews_count"], errors="coerce").astype("Int64")
df["average_rating"] = pd.to_numeric(df["average_rating"], errors="coerce").round(2)

dates = pd.to_datetime(df["publication_date"], format="%m/%d/%Y", errors="coerce")
log(f"Invalid publication dates (dropped): {df.loc[dates.isna(), 'publication_date'].tolist()}")
df["publication_date"] = dates.dt.strftime("%Y-%m-%d")

df["isbn"] = df["isbn"].str.strip()
df["isbn13"] = df["isbn13"].str.strip()
bad10 = ~df["isbn"].map(isbn10_ok)
log(f"Invalid ISBN-10 (blanked, edition kept): {int(bad10.sum())}")
df.loc[bad10, "isbn"] = pd.NA
bad13 = ~df["isbn13"].map(isbn13_ok)
log(f"Invalid ISBN-13 (row dropped): {int(bad13.sum())}")

df["language_raw"] = df["language_code"].str.strip()
df["language_code"] = df["language_raw"].map(LANG_MAP)
unknown = df.loc[df["language_code"].isna(), "language_raw"].unique().tolist()
assert not unknown, f"Add these language codes to LANG_MAP: {unknown}"

# ---------------------------------------------------------------- 3. base filter
before = len(df)
df = df[dates.notna() & ~bad13]
log(f"After dropping invalid dates / ISBN-13: {len(df)} (-{before - len(df)})")
for bid, why in MANUAL_EXCLUDE.items():
    log(f"Manually excluded bookID {bid}: {why}")
df = df[~df["bookID"].isin(MANUAL_EXCLUDE)]

dup_ids = df["bookID"].duplicated().sum()
df = df.drop_duplicates("bookID")
log(f"Duplicate bookIDs removed: {dup_ids}")
log(f"Editions sharing an ISBN-13 in full data: {int(df['isbn13'].duplicated(keep=False).sum())}")

base = df[(df["num_pages"] > 0) & (df["ratings_count"] >= MIN_RATINGS) & (df["language_code"] != "mul")]
log(f"Base pool (pages > 0, ratings_count >= {MIN_RATINGS}, language != mul): {len(base)}")

# ---------------------------------------------------------------- 4. subset selection
first_author = base["authors"].str.split("/").str[0]
parts = []

anchors = (base[first_author.isin(ANCHOR_AUTHORS)]
           .sort_values("ratings_count", ascending=False)
           .groupby(first_author, group_keys=False).head(PER_AUTHOR_CAP))
parts.append(anchors)
log(f"Selected anchor-author editions: {len(anchors)} "
    f"({anchors['authors'].str.split('/').str[0].nunique()} authors, cap {PER_AUTHOR_CAP} each)")

coauth_mask = base["authors"].map(lambda a: any(s <= set(a.split("/")) for s in VERIFIED_COAUTHOR_SETS))
parts.append(base[coauth_mask])
non_en = base[base["language_code"] != "en"]
parts.append(non_en)
log(f"Selected verified co-authored editions: {int(coauth_mask.sum())}; non-English editions: {len(non_en)}")

chosen = pd.concat(parts).drop_duplicates("bookID")
remaining = base[~base["bookID"].isin(chosen["bookID"])]
fill = remaining.sample(n=max(0, TARGET_ROWS - len(chosen)), random_state=SEED)
subset = pd.concat([chosen, fill]).drop_duplicates("bookID")
subset = subset.assign(_id=subset["bookID"].astype(int)).sort_values("_id").drop(columns="_id")
log(f"Random fill (seed {SEED}): {len(fill)}  ->  final subset: {len(subset)}")

# ---------------------------------------------------------------- 5. authors / contributors
rows = []
for _, r in subset.iterrows():
    names = [n.strip() for n in r["authors"].split("/") if n.strip()]
    verified = any(s <= set(names) for s in VERIFIED_COAUTHOR_SETS)
    for pos, name in enumerate(names, start=1):
        role = "author" if pos == 1 or verified else "unverified"
        rows.append({"bookID": r["bookID"], "position": pos, "name": name, "role": role})
contrib = pd.DataFrame(rows)
subset["primary_author"] = subset["authors"].str.split("/").str[0].str.strip()
subset["verified_authors"] = subset["bookID"].map(
    contrib[contrib["role"] == "author"].groupby("bookID")["name"].agg("/".join))
log(f"Contributor rows: {len(contrib)}; verified authors: {(contrib.role == 'author').sum()}; "
    f"unverified secondary contributors (to review): {(contrib.role == 'unverified').sum()}")
log(f"Editions with >= 2 verified authors: {(subset['verified_authors'].str.count('/') >= 1).sum()}")

# ---------------------------------------------------------------- 6. summary + save
pages = subset["num_pages"]
log(f"Page bands: short (<200) {int((pages < 200).sum())}, medium (200-499) "
    f"{int(((pages >= 200) & (pages < 500)).sum())}, long (>=500) {int((pages >= 500).sum())}")
log(f"Highly rated (>=4.0): {int((subset.average_rating >= 4.0).sum())}; popular (>=1000 ratings): "
    f"{int((subset.ratings_count >= 1000).sum())}; both: "
    f"{int(((subset.average_rating >= 4.0) & (subset.ratings_count >= 1000)).sum())}")
log(f"Languages: {subset['language_code'].value_counts().to_dict()}")
log(f"Distinct primary authors: {subset['primary_author'].nunique()}; distinct publishers: "
    f"{subset['publisher'].nunique()}")

cols = ["bookID", "title", "authors", "primary_author", "verified_authors", "average_rating",
        "isbn", "isbn13", "language_code", "language_raw", "num_pages", "ratings_count",
        "text_reviews_count", "publication_date", "publisher"]
subset = subset[cols]
OUT.mkdir(parents=True, exist_ok=True)
subset.to_csv(OUT / "books_clean.csv", index=False)
contrib.to_csv(OUT / "contributors.csv", index=False)

# Pilot: hand-picked edge cases + random rows, so every derived class has members.
pilot_ids = set(subset[subset["verified_authors"].str.contains("/", na=False)]["bookID"].head(3))
pilot_ids |= set(subset[subset["language_code"] != "en"]["bookID"].sample(5, random_state=SEED))
pilot_ids |= set(subset[subset["num_pages"] >= 500]["bookID"].sample(5, random_state=SEED))
pilot_ids |= set(subset[subset["primary_author"].isin(["J.K. Rowling", "J.R.R. Tolkien"])]["bookID"].head(6))
rest = subset[~subset["bookID"].isin(pilot_ids)].sample(50 - len(pilot_ids), random_state=SEED)
pilot = subset[subset["bookID"].isin(pilot_ids | set(rest["bookID"]))]
pilot.to_csv(OUT / "pilot_50.csv", index=False)
log(f"Pilot rows: {len(pilot)}")

(OUT / "cleaning_log.txt").write_text("\n".join(log_lines) + "\n")
