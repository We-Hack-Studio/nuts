from credentials.live_keys import LIVE_KEY_REUSE_MESSAGE
from credentials.models import Credential
from credentials.tests.factories import CredentialFactory
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from exchanges.tests.factories import ExchangeFactory
from robots.paper_gate import LIVE_FLIP_MESSAGE
from robots.tests.factories import RobotFactory
from test_plus import APITestCase

User = get_user_model()


class LiveKeyReuseTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", password="password", email="admin@yufuquant.cc"
        )
        self.other = User.objects.create_superuser(
            username="other", password="password", email="other@yufuquant.cc"
        )
        self.exchange = ExchangeFactory(name="Binance", code="binance")
        self.login(username=self.admin.username, password="password")

    def _payload(self, **overrides):
        data = {
            "note": "key",
            "api_key": "paper-key",
            "secret": "paper-secret",
            "test_net": True,
            "exchange": self.exchange.pk,
        }
        data.update(overrides)
        return data

    def test_create_live_reusing_paper_key_is_rejected(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(note="paper", api_key="shared-key"),
            )
        )
        before = Credential.objects.count()
        response = self.post(
            "api:credential-list",
            data=self._payload(
                note="live",
                api_key="shared-key",
                secret="live-secret",
                test_net=False,
            ),
        )
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        self.assertEqual(Credential.objects.count(), before)
        self.assertFalse(Credential.objects.filter(note="live").exists())

    def test_create_omitted_test_net_reusing_paper_key_is_rejected(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(note="paper", api_key="shared-key"),
            )
        )
        payload = self._payload(note="live-default", api_key="shared-key")
        payload.pop("test_net")
        before = Credential.objects.count()
        response = self.post("api:credential-list", data=payload)
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        self.assertEqual(Credential.objects.count(), before)

    def test_create_paper_reusing_live_key_is_rejected(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(
                    note="live",
                    api_key="shared-key",
                    secret="live-secret",
                    test_net=False,
                ),
            )
        )
        before = Credential.objects.count()
        response = self.post(
            "api:credential-list",
            data=self._payload(note="paper", api_key="shared-key", test_net=True),
        )
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        self.assertEqual(Credential.objects.count(), before)
        self.assertFalse(Credential.objects.filter(note="paper").exists())

    def test_two_paper_credentials_may_share_an_api_key(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(note="paper-a", api_key="paper-key"),
            )
        )
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(
                    note="paper-b", api_key="paper-key", secret="other-secret"
                ),
            )
        )
        self.assertEqual(
            Credential.objects.filter(user=self.admin, test_net=True).count(),
            2,
        )

    def test_two_live_credentials_may_share_an_api_key(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(
                    note="live-a",
                    api_key="live-key",
                    secret="live-secret",
                    test_net=False,
                ),
            )
        )
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(
                    note="live-b",
                    api_key="live-key",
                    secret="other-secret",
                    test_net=False,
                ),
            )
        )
        self.assertEqual(
            Credential.objects.filter(user=self.admin, test_net=False).count(),
            2,
        )

    def test_patch_live_api_key_onto_paper_key_keeps_the_stored_key(self):
        paper = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=True,
            api_key="paper-key",
            secret="paper-secret",
        )
        live = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=False,
            api_key="live-key",
            secret="live-secret",
        )
        response = self.patch(
            "api:credential-detail",
            pk=live.pk,
            data={"api_key": paper.api_key},
        )
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        live.refresh_from_db()
        self.assertEqual(live.api_key, "live-key")

    def test_patch_paper_api_key_onto_live_key_keeps_the_stored_key(self):
        CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=False,
            api_key="live-key",
            secret="live-secret",
        )
        paper = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=True,
            api_key="paper-key",
            secret="paper-secret",
        )
        response = self.patch(
            "api:credential-detail",
            pk=paper.pk,
            data={"api_key": "live-key"},
        )
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        paper.refresh_from_db()
        self.assertEqual(paper.api_key, "paper-key")

    def test_another_user_may_store_the_same_live_api_key(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(note="paper", api_key="shared-key"),
            )
        )
        self.login(username=self.other.username, password="password")
        response = self.post(
            "api:credential-list",
            data=self._payload(
                note="other-live",
                api_key="shared-key",
                secret="live-secret",
                test_net=False,
            ),
        )
        self.response_201(response)
        stored = Credential.objects.get(user=self.other, note="other-live")
        self.assertEqual(stored.api_key, "shared-key")
        self.assertFalse(stored.test_net)

    def test_save_rejects_a_conflicting_key_and_keeps_the_stored_key(self):
        paper = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=True,
            api_key="paper-key",
            secret="paper-secret",
        )
        live = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=False,
            api_key="live-key",
            secret="live-secret",
        )
        Credential.objects.filter(pk=paper.pk).update(api_key="planted-paper-key")
        live.api_key = "planted-paper-key"
        with self.assertRaises(ValidationError) as raised:
            live.clean()
        self.assertEqual(
            raised.exception.message_dict["api_key"],
            [LIVE_KEY_REUSE_MESSAGE],
        )
        with self.assertRaises(ValidationError) as raised:
            live.save()
        self.assertEqual(
            raised.exception.message_dict["api_key"],
            [LIVE_KEY_REUSE_MESSAGE],
        )
        live.refresh_from_db()
        self.assertEqual(live.api_key, "live-key")

    def test_enabled_paper_flip_still_reports_flip_message(self):
        paper = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=True,
            api_key="paper-key",
            secret="paper-secret",
        )
        RobotFactory(credential=paper, enabled=True)
        response = self.patch(
            "api:credential-detail",
            pk=paper.pk,
            data={"test_net": False},
        )
        self.response_400(response)
        self.assertEqual(response.data["test_net"][0], LIVE_FLIP_MESSAGE)
        paper.refresh_from_db()
        self.assertTrue(paper.test_net)

    def test_flip_to_live_fails_when_another_paper_row_keeps_the_key(self):
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(note="paper-a", api_key="paper-key"),
            )
        )
        self.response_201(
            self.post(
                "api:credential-list",
                data=self._payload(
                    note="paper-b", api_key="paper-key", secret="other-secret"
                ),
            )
        )
        paper = Credential.objects.get(note="paper-a")
        response = self.patch(
            "api:credential-detail",
            pk=paper.pk,
            data={"test_net": False},
        )
        self.response_400(response)
        self.assertEqual(response.data["api_key"][0], LIVE_KEY_REUSE_MESSAGE)
        paper.refresh_from_db()
        self.assertTrue(paper.test_net)

    def test_note_only_patch_of_a_non_conflicting_credential(self):
        credential = CredentialFactory(
            user=self.admin,
            exchange=self.exchange,
            test_net=False,
            api_key="live-key",
            secret="live-secret",
            note="before",
        )
        response = self.patch(
            "api:credential-detail",
            pk=credential.pk,
            data={"note": "after"},
        )
        self.response_200(response)
        credential.refresh_from_db()
        self.assertEqual(credential.note, "after")
        self.assertEqual(credential.api_key, "live-key")
