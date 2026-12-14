from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user

from ..models.llm_tool import is_confirmation


@tagged("post_install", "-at_install")
class TestDeepAi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.writer = new_test_user(
            cls.env,
            login="deep_ai_writer",
            groups="base.group_user,deep_ai.group_deep_ai_write,base.group_partner_manager",
        )
        cls.reader = new_test_user(
            cls.env, login="deep_ai_reader", groups="base.group_user"
        )
        cls.provider = cls.env.ref("deep_ai.llm_provider_deepos")
        cls.updater = cls.env.ref("llm_tool.llm_tool_odoo_record_updater")
        cls.partner = cls.env["res.partner"].create({"name": "Client Test"})

    def _thread(self, user):
        return (
            self.env["llm.thread"]
            .with_user(user)
            .create(
                {
                    "name": "Test",
                    "provider_id": self.provider.id,
                    "model_id": self.env.ref("deep_ai.llm_model_deepos_default").id,
                    "tool_ids": [(6, 0, self.updater.ids)],
                }
            )
        )

    def _post_user(self, thread, body):
        return thread.message_post(
            body=body, llm_role="user", author_id=thread.env.user.partner_id.id
        )

    def _tool_msg(self, thread):
        return thread.message_post(body="", llm_role="tool", author_id=False)

    def _params(self):
        return {
            "model": "res.partner",
            "domain": [["id", "=", self.partner.id]],
            "values": {"name": "Client Modifié"},
        }

    def test_api_key_hidden_from_users(self):
        self.provider.api_key = "sk-secret"
        with self.assertRaises(AccessError):
            self.provider.with_user(self.reader).read(["api_key"])

    def test_confirmation_words(self):
        self.assertTrue(is_confirmation("<p>Oui</p>"))
        self.assertTrue(is_confirmation("Je confirme !"))
        self.assertFalse(is_confirmation("oui mais change aussi le téléphone"))
        self.assertFalse(is_confirmation("non"))

    def test_reader_cannot_write_via_ai(self):
        thread = self._thread(self.reader)
        msg = self._tool_msg(thread)
        with self.assertRaises(UserError):
            self.updater.with_user(self.reader).with_context(message=msg).execute(
                self._params()
            )

    def test_write_requires_confirmation(self):
        thread = self._thread(self.writer)
        self._post_user(thread, "Renomme le client Client Test")
        tool = self.updater.with_user(self.writer)
        # 1er appel : rien n'est exécuté, une confirmation est demandée.
        res = tool.with_context(message=self._tool_msg(thread)).execute(self._params())
        self.assertEqual(res["status"], "confirmation_requise")
        self.assertEqual(self.partner.name, "Client Test")
        # Le LLM rappelle sans confirmation de l'utilisateur : toujours rien.
        res = tool.with_context(message=self._tool_msg(thread)).execute(self._params())
        self.assertEqual(res["status"], "confirmation_requise")
        self.assertEqual(self.partner.name, "Client Test")
        # L'utilisateur confirme, mais le LLM change les arguments : refusé.
        self._post_user(thread, "oui")
        other = dict(self._params(), values={"name": "Autre"})
        res = tool.with_context(message=self._tool_msg(thread)).execute(other)
        self.assertEqual(res["status"], "confirmation_requise")
        self.assertEqual(self.partner.name, "Client Test")
        # Nouvelle confirmation pour l'appel présenté : exécuté.
        self._post_user(thread, "Oui, je confirme")
        tool.with_context(message=self._tool_msg(thread)).execute(other)
        self.assertEqual(self.partner.name, "Autre")
        self.assertFalse(thread.deep_ai_pending_signature)

    def test_unlinker_admin_only(self):
        thread = self._thread(self.writer)
        unlinker = self.env.ref("llm_tool.llm_tool_odoo_record_unlinker")
        with self.assertRaises(UserError):
            unlinker.with_user(self.writer).with_context(
                message=self._tool_msg(thread)
            ).execute(
                {"model": "res.partner", "domain": [["id", "=", self.partner.id]]}
            )
        self.assertTrue(self.partner.exists())

    def test_configure(self):
        res = self.env["llm.provider"].deep_ai_configure(
            "anthropic", api_key="sk-ant-test", model_name="claude-haiku-5-5"
        )
        self.assertEqual(self.provider.service, "anthropic")
        self.assertEqual(self.provider.api_key, "sk-ant-test")
        model = self.env["llm.model"].browse(res["model_id"])
        self.assertEqual(model.name, "claude-haiku-5-5")
        self.assertEqual(self.env.ref("deep_ai.assistant_sales").model_id, model)
        with self.assertRaises(UserError):
            self.env["llm.provider"].with_user(self.writer).deep_ai_configure("openai")
