"""Produit les tableaux et graphiques comparatifs à partir de resultats.csv."""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "resultats"
data = pd.read_csv(folder / "resultats.csv", sep=";", encoding="utf-8-sig")
# Excel en français enregistre les décimales avec une virgule.
NUMERIC = ["duree_s", "couverture_faits", "note_exactitude", "note_pertinence", "hallucination_0_1"]
for column in NUMERIC:
    data[column] = pd.to_numeric(data[column].astype(str).str.replace(",", "."), errors="coerce")

METRICS = {
    "duree_s": ("mean", "Temps moyen (s)"),
    "tokens_entree": ("sum", "Tokens en entrée (total)"),
    "tokens_sortie": ("sum", "Tokens en sortie (total)"),
    "appels_llm": ("sum", "Appels LLM (total)"),
    "couverture_faits": ("mean", "Couverture des faits attendus"),
    "outils_corrects": ("mean", "Outils attendus utilisés"),
    "refus_correct": ("mean", "Refus corrects"),
    "citations_invalides": ("sum", "Citations invalides"),
    "note_exactitude": ("mean", "Exactitude (0-2, manuel)"),
    "note_pertinence": ("mean", "Pertinence (0-2, manuel)"),
    "hallucination_0_1": ("mean", "Taux d'hallucination (manuel)"),
}


def table(frame):
    result = frame.groupby("mode").agg(**{label: (col, how) for col, (how, label) in METRICS.items()})
    # Une colonne sans aucune note reste vide au lieu d'afficher zéro.
    return result.dropna(axis=1, how="all").round(2)


def markdown(frame):
    lines = ["| Mesure | " + " | ".join(frame.index) + " |", "|---" * (len(frame.index) + 1) + "|"]
    for column in frame.columns:
        lines.append(f"| {column} | " + " | ".join(str(v) for v in frame[column]) + " |")
    return "\n".join(lines)


documents_only = data[data["categorie"].isin(["documents", "memoire"])
                      & data["mode"].isin(["classique", "agentic_documents"])]
sections = [("Toutes les questions", table(data))]
if not documents_only.empty:
    sections.append(("Sources identiques (documents seuls)", table(documents_only)))
text = "\n\n".join(f"## {title}\n\n{markdown(frame)}" for title, frame in sections)
for column in ("couverture_faits", "outils_corrects", "duree_s"):
    pivot = data.pivot_table(index="categorie", columns="mode", values=column).round(2)
    text += f"\n\n## {METRICS[column][1]} par catégorie\n\n{markdown(pivot.T)}"
(folder / "tableaux.md").write_text(text + "\n", encoding="utf-8")

overall = table(data)
for column, filename in (("duree_s", "temps"), ("tokens_entree", "tokens_entree"),
                         ("appels_llm", "appels_llm"), ("couverture_faits", "couverture")):
    label = METRICS[column][1]
    axis = overall[label].plot(kind="bar", title=label, rot=0, figsize=(7, 4))
    axis.set_xlabel("")
    plt.tight_layout()
    plt.savefig(folder / f"{filename}.png", dpi=150)
    plt.close()
data.pivot_table(index="categorie", columns="mode", values="couverture_faits").plot(
    kind="bar", title="Couverture des faits par catégorie", figsize=(10, 5))
plt.tight_layout()
plt.savefig(folder / "couverture_categories.png", dpi=150)
print(f"Tableaux et graphiques créés dans {folder}")
