from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Modèle proposé par défaut pour chaque service (modifiable dans les réglages).
DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-haiku-5-5",
    "mistral": "mistral-small-latest",
    "ollama": "llama3.1",
}
DEFAULT_API_BASE = {
    "ollama": "http://localhost:11434",
}
DEEPOS_ASSISTANTS = (
    "deep_ai.assistant_general",
    "deep_ai.assistant_sales",
    "deep_ai.assistant_accounting",
)


class LLMProvider(models.Model):
    _inherit = "llm.provider"

    # La clé appartient au client : seuls les administrateurs la voient.
    # Les appels au LLM passent par sudo() dans llm_assistant.
    api_key = fields.Char(groups="base.group_system")

    @api.model
    def deep_ai_configure(self, service, api_key=None, model_name=None, api_base=None):
        """Configure le fournisseur IA DeepOS de l'instance.

        Appelable depuis les réglages ou par XML-RPC (odoo-saas-manager)
        avec un compte administrateur. Une clé vide laisse la clé actuelle.
        """
        if not self.env.user.has_group("base.group_system"):
            raise UserError(_("Seul un administrateur peut configurer l'IA."))
        if service not in DEFAULT_MODELS:
            raise UserError(_("Service IA inconnu : %s", service))
        provider = self.env.ref("deep_ai.llm_provider_deepos").sudo()
        vals = {
            "service": service,
            "api_base": api_base or DEFAULT_API_BASE.get(service) or False,
        }
        if api_key:
            vals["api_key"] = api_key.strip()
        if provider.service != service and not api_key:
            # Changement de fournisseur : l'ancienne clé ne vaut plus rien.
            vals["api_key"] = False
        provider.write(vals)

        model_name = (model_name or DEFAULT_MODELS[service]).strip()
        Model = self.env["llm.model"].sudo().with_context(active_test=False)
        model = Model.search(
            [("provider_id", "=", provider.id), ("name", "=", model_name)], limit=1
        )
        if model:
            model.write({"active": True, "model_use": "chat", "default": True})
        else:
            model = Model.create(
                {
                    "name": model_name,
                    "provider_id": provider.id,
                    "model_use": "chat",
                    "default": True,
                }
            )
        for xmlid in DEEPOS_ASSISTANTS:
            assistant = self.env.ref(xmlid, raise_if_not_found=False)
            if assistant:
                assistant.sudo().write(
                    {"provider_id": provider.id, "model_id": model.id}
                )
        return {"provider_id": provider.id, "model_id": model.id}
