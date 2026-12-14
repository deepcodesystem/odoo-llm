import json
import logging
import re
import unicodedata

from odoo import _, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# Réponses de l'utilisateur acceptées comme confirmation explicite.
CONFIRM_WORDS = {
    "oui",
    "ok",
    "okay",
    "yes",
    "confirme",
    "je confirme",
    "oui je confirme",
    "oui confirme",
    "valide",
    "je valide",
    "oui vas y",
    "vas y",
    "d accord",
    "go",
}
# Outils réservés aux administrateurs, même avec confirmation.
ADMIN_ONLY_IMPLEMENTATIONS = {
    "odoo_record_unlinker",
    "odoo_model_method_executor",
}


def _normalize(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def is_confirmation(text):
    return _normalize(text) in CONFIRM_WORDS


class LLMTool(models.Model):
    _inherit = "llm.tool"

    def execute(self, parameters):
        """Impose côté serveur la confirmation des outils sensibles.

        Dans le module d'origine, le « consentement » n'est qu'une consigne
        donnée au LLM. Ici, un outil marqué requires_user_consent ne s'exécute
        que si :
        1. l'utilisateur a le droit « IA : actions d'écriture » ;
        2. le même appel (même outil, mêmes arguments) a déjà été présenté ;
        3. le dernier message de l'utilisateur, écrit après cette présentation,
           est une confirmation explicite (« oui », « je confirme »...).
        """
        self.ensure_one()
        if self.implementation == "odoo_model_method_executor":
            parameters = dict(parameters or {}, allow_private=False)
        if not self.requires_user_consent:
            return super().execute(parameters)

        user = self.env.user
        if self.implementation in ADMIN_ONLY_IMPLEMENTATIONS:
            if not user.has_group("base.group_system"):
                raise UserError(
                    _("L'outil %s est réservé aux administrateurs.", self.name)
                )
        elif not user.has_group("deep_ai.group_deep_ai_write"):
            raise UserError(
                _(
                    "Vous n'avez pas le droit de laisser l'IA modifier les données. "
                    "Demandez à votre administrateur le droit "
                    "« IA : actions d'écriture »."
                )
            )

        thread = self._deep_ai_get_thread()
        if not thread:
            raise UserError(
                _("L'outil %s doit être confirmé dans un chat IA.", self.name)
            )
        signature = self._deep_ai_signature(parameters)
        if thread._deep_ai_is_confirmed(signature):
            thread._deep_ai_clear_pending()
            _logger.info(
                "deep_ai: outil %s confirmé par l'utilisateur %s (thread %s)",
                self.name,
                user.id,
                thread.id,
            )
            return super().execute(parameters)

        thread._deep_ai_set_pending(signature)
        return {
            "status": "confirmation_requise",
            "action_non_executee": True,
            "message": (
                "Action NON exécutée. Décris précisément à l'utilisateur ce qui va "
                "être fait (outil, modèle, enregistrements, valeurs), puis "
                "demande-lui de répondre « oui » pour confirmer. Après sa "
                "confirmation, rappelle exactement le même outil avec exactement "
                "les mêmes arguments."
            ),
            "outil": self.name,
            "arguments": parameters,
        }

    def _deep_ai_signature(self, parameters):
        return f"{self.name}:{json.dumps(parameters or {}, sort_keys=True, default=str)}"

    def _deep_ai_get_thread(self):
        message = self.env.context.get("message")
        if not message or message.model != "llm.thread" or not message.res_id:
            return self.env["llm.thread"]
        return self.env["llm.thread"].browse(message.res_id).exists()
