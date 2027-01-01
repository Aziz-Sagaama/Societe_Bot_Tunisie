"""Interface en ligne de commande de l'Agentic RAG."""
import sys
import uuid

from agentic.assistant import MODES, Assistant

mode = sys.argv[1] if len(sys.argv) > 1 else "single"
if mode not in MODES:
    sys.exit(f"Mode inconnu. Choix : {', '.join(MODES)}")
assistant, thread = Assistant(mode), uuid.uuid4().hex
while True:
    question = input("\nQuestion (exit pour quitter) : ").strip()
    if question.lower() == "exit":
        break
    result = assistant.ask(question, thread)
    print(f"\n{result['answer']}\n")
    for source in result["sources"]:
        print(f"[{source['id']}] {source['label']} {source['url'] or ''}")
    print(f"\n{result['duration_s']} s | {result['llm_calls']} appels LLM | "
          f"{result['input_tokens']} + {result['output_tokens']} tokens")