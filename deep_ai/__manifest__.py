{
    "name": "DeepOS IA",
    "summary": "Assistant IA DeepOS : clé du client (BYOK), assistants métier, "
    "actions d'écriture confirmées",
    "version": "18.0.1.0.0",
    "category": "Productivity/Discuss",
    "author": "DeepCode Systems",
    "website": "https://deeposapps.com",
    "license": "LGPL-3",
    "depends": [
        "llm_assistant",
        "llm_openai",
        "llm_anthropic",
        "llm_mistral",
        "llm_ollama",
    ],
    "data": [
        "security/deep_ai_security.xml",
        "data/llm_provider_data.xml",
        "data/llm_tool_data.xml",
        "data/llm_prompt_data.xml",
        "data/llm_assistant_data.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
    "application": False,
}
