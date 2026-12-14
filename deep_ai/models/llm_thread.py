from odoo import fields, models

from .llm_tool import is_confirmation


class LLMThread(models.Model):
    _inherit = "llm.thread"

    deep_ai_pending_signature = fields.Text(copy=False, readonly=True)
    deep_ai_pending_after_id = fields.Integer(copy=False, readonly=True)

    def _deep_ai_last_message_id(self):
        self.ensure_one()
        last = (
            self.env["mail.message"]
            .sudo()
            .search(
                [("model", "=", self._name), ("res_id", "=", self.id)],
                order="id desc",
                limit=1,
            )
        )
        return last.id

    def _deep_ai_set_pending(self, signature):
        self.ensure_one()
        self.sudo().write(
            {
                "deep_ai_pending_signature": signature,
                "deep_ai_pending_after_id": self._deep_ai_last_message_id(),
            }
        )

    def _deep_ai_clear_pending(self):
        self.sudo().write(
            {"deep_ai_pending_signature": False, "deep_ai_pending_after_id": 0}
        )

    def _deep_ai_is_confirmed(self, signature):
        """Vrai si l'appel en attente est celui-ci et que le dernier message
        de l'utilisateur, posté après la demande, est une confirmation."""
        self.ensure_one()
        if (
            not self.deep_ai_pending_signature
            or self.deep_ai_pending_signature != signature
        ):
            return False
        last_user_msg = (
            self.env["mail.message"]
            .sudo()
            .search(
                [
                    ("model", "=", self._name),
                    ("res_id", "=", self.id),
                    ("llm_role", "=", "user"),
                ],
                order="id desc",
                limit=1,
            )
        )
        return bool(
            last_user_msg
            and last_user_msg.id > self.deep_ai_pending_after_id
            and is_confirmation(last_user_msg.body)
        )
