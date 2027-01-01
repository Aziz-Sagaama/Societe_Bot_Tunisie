"""Exécute les mêmes questions sur chaque système et enregistre les mesures.

    python -m evaluation.run_eval
    python -m evaluation.run_eval --modes classique single --repetitions 3
"""
import argparse
import csv
import json
import platform
import time
from pathlib import Path

from agentic import config
from agentic.assistant import MODES, Assistant
from agentic.guardrails import CITATION, REFUSALS

FOLDER = Path(__file__).resolve().parent


def score(item, result):
    """Indicateurs automatiques approximatifs ; la notation manuelle reste nécessaire."""
    answer = result["answer"].lower()
    facts = item["faits_attendus"]
    coverage = (sum(any(v.lower() in answer for v in group) for group in facts) / len(facts)
                if facts else "")
    refused = bool(result["refused"])
    known = {source["id"] for source in result["sources"]}
    return {
        "couverture_faits": coverage,
        "outils_corrects": int(set(item["outils_attendus"]) <= set(result["tools_used"])),
        "refus_correct": int(refused == item["refus_attendu"]),
        "citations_invalides": sum(
            len(e.get("citations_invalides", [])) for e in result["trace"]
        ) + sum(c not in known for c in CITATION.findall(result["answer"])
                if result["mode"] == "classique"),
        "reflexions": sum(e["step"] == "reflexion" and e["verdict"].upper().startswith("CORRIGER")
                          for e in result["trace"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--modes", nargs="+", default=list(MODES), choices=list(MODES))
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--sortie", default=str(FOLDER / "resultats"))
    args = parser.parse_args()
    questions = json.loads((FOLDER / "questions.json").read_text(encoding="utf-8"))
    output = Path(args.sortie)
    output.mkdir(exist_ok=True)

    model = config.create_model()
    print("Préchauffage du modèle et de l'index…")
    Assistant("classique", model=model, save_traces=False).ask("Qu'est-ce qu'une SARL ?")

    rows, details = [], []
    for repetition in range(1, args.repetitions + 1):
        for mode in args.modes:
            assistant = Assistant(mode, model=model, save_traces=False)
            for item in questions:
                result = assistant.ask(item["question"], thread_id=f"{item['thread']}-{repetition}")
                print(f"[{repetition}] {mode:18} {item['id']:4} {result['duration_s']:7.1f} s "
                      f"{result['error']}")
                rows.append({
                    "repetition": repetition, "mode": mode, "id": item["id"],
                    "categorie": item["categorie"], "question": item["question"],
                    "reponse": result["answer"], "outils": "+".join(result["tools_used"]),
                    "duree_s": result["duration_s"], "appels_llm": result["llm_calls"],
                    "tokens_entree": result["input_tokens"], "tokens_sortie": result["output_tokens"],
                    "erreur": result["error"], **score(item, result),
                    # À remplir à la main : 0 (faux), 1 (partiel), 2 (correct).
                    "note_exactitude": "", "note_pertinence": "", "hallucination_0_1": "",
                })
                details.append(result)

    with open(output / "resultats.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    (output / "details.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (output / "conditions.json").write_text(json.dumps({
        "date": time.strftime("%Y-%m-%d %H:%M"), "modele": config.MODEL, "num_ctx": config.NUM_CTX,
        "temperature": 0, "repetitions": args.repetitions, "machine": platform.platform(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Résultats : {output}. Remplissez les notes puis lancez : python -m evaluation.report")


if __name__ == "__main__":
    main()
