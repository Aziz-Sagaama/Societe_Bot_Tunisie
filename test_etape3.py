from agentic import config
from agentic.context import RunContext
from agentic.tools import Tools

tools, context = Tools(config.create_model()), RunContext()

print("=== SQL ===")
print(tools.sql("Combien d'entreprises du secteur Agroalimentaire ?", context))
print("=== DOCUMENTS ===")
print(tools.documents("nombre maximum d'associés d'une SARL", context)[:700])
print("=== WEB ===")
print(tools.web("label startup Tunisie", context)[:700])