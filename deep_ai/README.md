# DeepOS IA (`deep_ai`)

Couche DeepOS au-dessus des modules `llm_*` :

- **Clé du client (BYOK)** : un seul fournisseur « DeepOS IA » par instance. Le client
  choisit OpenAI (ou API compatible), Anthropic, Mistral ou Ollama dans
  *Paramètres > DeepOS IA* et colle sa clé. DeepOS ne paie aucun token.
- **Clé protégée** : `llm.provider.api_key` n'est lisible que par les administrateurs
  (le module d'origine la laissait lisible par tous les employés).
- **Confirmation imposée côté serveur** pour les outils d'écriture
  (`requires_user_consent`) : l'outil renvoie d'abord « confirmation requise »,
  puis ne s'exécute que si le dernier message de l'utilisateur est « oui » et que
  l'appel est identique (mêmes arguments). Il faut aussi le groupe
  « IA : actions d'écriture ». Suppression et exécution de méthode : admin seulement,
  méthodes privées toujours interdites.
- **3 assistants métier en français** : Assistant DeepOS (général), Assistant
  commercial, Assistant comptable (lecture seule).

## Configuration automatique (odoo-saas-manager)

Avec un compte administrateur de l'instance, par XML-RPC :

```python
models.execute_kw(
    db,
    uid,
    pwd,
    "llm.provider",
    "deep_ai_configure",
    ["anthropic"],
    {"api_key": "sk-ant-...", "model_name": "claude-haiku-5-5"},
)
```

`service` : `openai`, `anthropic`, `mistral`, `ollama`. `api_base` facultatif
(Ollama : `http://localhost:11434` par défaut).

## Dépendances Python

`openai anthropic mistralai ollama pydantic>=2 mcp emoji markdown2 jinja2 pyyaml jsonschema`
