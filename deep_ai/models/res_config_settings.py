from odoo import api, fields, models

from .llm_provider import DEFAULT_MODELS

SERVICES = [
    ("openai", "OpenAI (ou API compatible OpenAI)"),
    ("anthropic", "Anthropic (Claude)"),
    ("mistral", "Mistral AI"),
    ("ollama", "Ollama (modèle local)"),
]


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    deep_ai_service = fields.Selection(SERVICES, string="Fournisseur IA")
    deep_ai_model_name = fields.Char(string="Modèle")
    deep_ai_api_base = fields.Char(string="URL de l'API")
    deep_ai_api_key = fields.Char(string="Nouvelle clé API")
    deep_ai_key_set = fields.Boolean(string="Clé enregistrée", readonly=True)

    @api.model
    def get_values(self):
        res = super().get_values()
        provider = self.env.ref("deep_ai.llm_provider_deepos", raise_if_not_found=False)
        if provider:
            provider = provider.sudo()
            model = (
                self.env["llm.model"]
                .sudo()
                .search(
                    [
                        ("provider_id", "=", provider.id),
                        ("model_use", "=", "chat"),
                        ("default", "=", True),
                    ],
                    limit=1,
                )
            )
            service = provider.service if provider.service in DEFAULT_MODELS else False
            res.update(
                deep_ai_service=service,
                deep_ai_model_name=model.name or (service and DEFAULT_MODELS[service]),
                deep_ai_api_base=provider.api_base,
                deep_ai_key_set=bool(provider.api_key),
            )
        return res

    def set_values(self):
        super().set_values()
        for settings in self:
            if settings.deep_ai_service:
                self.env["llm.provider"].deep_ai_configure(
                    settings.deep_ai_service,
                    api_key=settings.deep_ai_api_key,
                    model_name=settings.deep_ai_model_name,
                    api_base=settings.deep_ai_api_base,
                )

    @api.onchange("deep_ai_service")
    def _onchange_deep_ai_service(self):
        if self.deep_ai_service:
            self.deep_ai_model_name = DEFAULT_MODELS[self.deep_ai_service]
            self.deep_ai_api_base = (
                "http://localhost:11434" if self.deep_ai_service == "ollama" else False
            )
