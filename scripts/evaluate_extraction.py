"""Automatic quality check of the LLM skill extraction (runs after extract_offers.py).

Two metrics, computed on every extracted skill, no manual reading needed:

  1. GROUNDING  share of extracted skills that actually appear in the offer text
                (exact phrase, or at least half of its words). A low value would mean
                the model invents skills (hallucination).
  2. RECALL     I keep a reference list of common tech skills. Each time one of them is
                written in an offer, does the model return it? A low value would mean
                the model misses skills.

What these two cannot see: a word that is in the text but is not a requirement
(e.g. "GPU" listed under what the company provides). Those context errors are logged
in data/quality/critique_log.csv.

Only aggregates are written to docs/data/extraction_eval.json (no offer text).
"""
import html
import json
import os
import re
from collections import Counter

STRUCTURED = "data/offers/structured_offers.json"
MERGED = "data/offers/merged_offers.json"
OUT = "docs/data/extraction_eval.json"

REFERENCE = [
    "python", "sql", "java", "javascript", "typescript", "react", "angular", "node", "docker",
    "kubernetes", "git", "linux", "aws", "azure", "gcp", "spark", "pyspark", "pandas", "numpy",
    "scikit", "tensorflow", "pytorch", "power bi", "tableau", "excel", "c++", "c#", "rust",
    "machine learning", "deep learning", "nlp", "llm", "mongodb", "postgresql", "airflow", "dbt",
    "terraform", "graphql", "kotlin", "swift", "php", "scala",
]


def norm(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or "")).lower()
    return re.sub(r"[^a-z0-9+#.]+", " ", text)


def has(term, text):
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9+#])", text) is not None


def main():
    if not (os.path.exists(STRUCTURED) and os.path.exists(MERGED)):
        print("No extraction to evaluate yet.")
        return
    data = json.load(open(STRUCTURED, encoding="utf-8"))
    texts = {o["id"]: o for o in json.load(open(MERGED, encoding="utf-8"))["offers"]}

    n_skills = grounded = ref_total = ref_found = 0
    missed = Counter()
    for o in data["offers"]:
        src = texts.get(o["id"], {})
        text = " " + norm(src.get("description", "")) + " " + norm(o.get("title")) + " "
        skills = o.get("required_skills") or []
        for s in skills:
            n = norm(s).strip()
            words = [w for w in n.split() if len(w) > 1]
            n_skills += 1
            if n and n in text:
                grounded += 1
            elif words and sum(w in text for w in words) / len(words) >= 0.5:
                grounded += 1
        extracted = " " + " ".join(norm(s) for s in skills) + " "
        for term in REFERENCE:
            if has(term, text):
                ref_total += 1
                if has(term, extracted):
                    ref_found += 1
                else:
                    missed[term] += 1

    out = {
        "model": data.get("model"),
        "generated_at": data.get("generated_at"),
        "n_offers": len(data["offers"]),
        "n_skills": n_skills,
        "n_grounded": grounded,
        "grounding_rate": round(grounded / n_skills, 3) if n_skills else None,
        "reference_size": len(REFERENCE),
        "reference_in_text": ref_total,
        "reference_extracted": ref_found,
        "recall": round(ref_found / ref_total, 3) if ref_total else None,
        "most_missed": [{"skill": k, "count": c} for k, c in missed.most_common(5)],
    }
    os.makedirs("docs/data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Grounding {out['grounding_rate']:.1%} ({grounded}/{n_skills})  |  "
          f"recall {out['recall']:.1%} ({ref_found}/{ref_total})  ->  {OUT}")


if __name__ == "__main__":
    main()
