from credentials.models import Credential
from credentials.tests.factories import CredentialFactory
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from exchanges.tests.factories import ExchangeFactory
from freezegun import freeze_time
from rest_framework_api_key.models import APIKey
from robots.models import PaperVerification, Robot
from robots.paper_gate import LIVE_ENABLE_MESSAGE, LIVE_FLIP_MESSAGE, PAPER_MODE_MESSAGE
from strategies.tests.factories import StrategyFactory
from test_plus import APITestCase

from .factories import RobotFactory

User = get_user_model()


class PaperGateTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", password="password", email="admin@yufuquant.cc"
        )
        self.other = User.objects.create_superuser(
            username="other", password="password", email="other@yufuquant.cc"
        )
        self.binance = ExchangeFactory(name="Binance", code="binance")
        self.huobi = ExchangeFactory(name="Huobi", code="huobi")
        self.strategy = StrategyFactory()
        _, self.api_key = APIKey.objects.create_key(name="paper-gate")
        self.paper_credential = CredentialFactory(
            user=self.admin, exchange=self.binance, test_net=True
        )
        self.live_credential = CredentialFactory(
            user=self.admin, exchange=self.binance, test_net=False
        )

    def _robot_payload(self, credential, **overrides):
        data = {
            "name": "Gate",
            "pair": "BTCUSDT",
            "market_type": "linear_perpetual",
            "target_currency": "USDT",
            "credential": credential.pk,
            "strategy": self.strategy.pk,
        }
        data.update(overrides)
        return data

    def _enable_paper(self, credential, paper_mode="", name="Paper"):
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(
                credential, name=name, enabled=True, paper_mode=paper_mode
            ),
        )
        self.response_201(response)
        robot = Robot.objects.get(name=name)
        self.assertTrue(robot.enabled)
        self.assertIsNotNone(robot.start_time)
        return robot

    def _ping(self, robot):
        return self.post(
            "api:robot-ping",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )

    def _complete_paper(self, user=None):
        owner = user or self.admin
        credential = self.paper_credential
        if owner != self.admin:
            credential = CredentialFactory(
                user=owner, exchange=self.binance, test_net=True
            )
        demo = RobotFactory(
            name="Demo proof",
            credential=credential,
            strategy=self.strategy,
            enabled=True,
            paper_mode="",
        )
        mock_credential = credential
        mock = RobotFactory(
            name="Mock proof",
            credential=mock_credential,
            strategy=self.strategy,
            enabled=True,
            paper_mode="mock",
        )
        self._ping(demo)
        self._ping(mock)
        row = PaperVerification.objects.get(user=owner)
        self.assertIsNotNone(row.demo_completed_at)
        self.assertIsNotNone(row.mock_completed_at)
        return row

    def test_paper_robot_can_be_enabled_before_either_proof(self):
        robot = self._enable_paper(self.paper_credential, name="Paper start")
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())
        response = self.get(
            "api:robot-credential-key",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )
        self.response_200(response)
        self.assertEqual(response.data["api_key"], robot.credential.api_key)

    def test_non_binance_test_net_robot_can_be_enabled(self):
        credential = CredentialFactory(
            user=self.admin, exchange=self.huobi, test_net=True
        )
        robot = self._enable_paper(credential, name="Huobi paper")
        self.response_200(self._ping(robot))
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())

    def test_create_enabled_live_robot_is_rejected_and_not_stored(self):
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(self.live_credential, name="Live", enabled=True),
        )
        self.response_400(response)
        self.assertEqual(response.data["enabled"][0], LIVE_ENABLE_MESSAGE)
        self.assertFalse(Robot.objects.filter(name="Live").exists())

    def test_disabled_live_robot_can_be_created_and_renamed(self):
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(self.live_credential, name="Live", enabled=False),
        )
        self.response_201(response)
        robot = Robot.objects.get(name="Live")
        self.assertFalse(robot.enabled)
        self.assertIsNone(robot.start_time)
        response = self.patch(
            "api:robot-detail", pk=robot.pk, data={"name": "Live renamed"}
        )
        self.response_200(response)
        robot.refresh_from_db()
        self.assertEqual(robot.name, "Live renamed")
        self.assertFalse(robot.enabled)

    def test_patch_cannot_enable_or_start_live_robot(self):
        robot = RobotFactory(
            name="Live",
            credential=self.live_credential,
            strategy=self.strategy,
            enabled=False,
        )
        self.login(username=self.admin.username, password="password")
        response = self.patch(
            "api:robot-detail",
            pk=robot.pk,
            data={"enabled": True, "paper_gate_satisfied": True, "paper_mode": "mock"},
        )
        self.response_400(response)
        self.assertEqual(response.data["enabled"][0], LIVE_ENABLE_MESSAGE)
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)
        self.assertIsNone(robot.start_time)
        self.assertEqual(robot.paper_mode, "")
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())

    def test_disabling_live_robot_stays_allowed(self):
        robot = RobotFactory(
            credential=self.live_credential, strategy=self.strategy, enabled=False
        )
        Robot.objects.filter(pk=robot.pk).update(enabled=True)
        self.login(username=self.admin.username, password="password")
        response = self.patch("api:robot-detail", pk=robot.pk, data={"enabled": False})
        self.response_200(response)
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)

    def test_model_save_rejects_enabling_live_robot(self):
        robot = RobotFactory(
            credential=self.live_credential, strategy=self.strategy, enabled=False
        )
        robot.enabled = True
        with self.assertRaises(ValidationError):
            robot.save()
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)

        robot.start_time = timezone.now()
        with self.assertRaises(ValidationError):
            robot.save()
        robot.refresh_from_db()
        self.assertIsNone(robot.start_time)

    def test_live_paper_mode_cannot_launder_a_production_credential(self):
        robot = RobotFactory(
            credential=self.live_credential, strategy=self.strategy, enabled=False
        )
        robot.paper_mode = "mock"
        with self.assertRaises(ValidationError) as raised:
            robot.save()
        self.assertEqual(
            raised.exception.message_dict["paper_mode"][0], PAPER_MODE_MESSAGE
        )
        Robot.objects.filter(pk=robot.pk).update(paper_mode="mock", enabled=True)
        self.response_200(self._ping(robot))
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())

    def test_only_an_enabled_binance_test_net_ping_records_demo(self):
        disabled = self._enable_paper(self.paper_credential, name="Soon")
        disabled.enabled = False
        disabled.save(update_fields=["enabled"])
        self.response_200(self._ping(disabled))
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())

        demo = self._enable_paper(self.paper_credential, paper_mode="demo", name="Demo")
        with freeze_time("2020-10-18 03:21:34.456789"):
            self.response_200(self._ping(demo))
            first = PaperVerification.objects.get(user=self.admin)
            self.assertIsNotNone(first.demo_completed_at)
            self.assertIsNone(first.mock_completed_at)
        with freeze_time("2021-01-01 00:00:00"):
            self.response_200(self._ping(demo))
        second = PaperVerification.objects.get(user=self.admin)
        self.assertEqual(second.demo_completed_at, first.demo_completed_at)
        self.assertIsNone(second.mock_completed_at)

    def test_mock_ping_does_not_count_as_demo_and_one_proof_is_not_enough(self):
        mock = self._enable_paper(self.paper_credential, paper_mode="mock", name="Mock")
        self.response_200(self._ping(mock))
        row = PaperVerification.objects.get(user=self.admin)
        self.assertIsNotNone(row.mock_completed_at)
        self.assertIsNone(row.demo_completed_at)

        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(
                self.live_credential, name="Still live", enabled=True
            ),
        )
        self.response_400(response)
        self.assertFalse(Robot.objects.filter(name="Still live").exists())

    def test_live_robot_can_be_enabled_only_after_both_proofs(self):
        self._complete_paper()
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(
                self.live_credential, name="Live later", enabled=True
            ),
        )
        self.response_201(response)
        robot = Robot.objects.get(name="Live later")
        self.assertTrue(robot.enabled)
        self.assertIsNotNone(robot.start_time)
        detail = self.get("api:robot-detail", pk=robot.pk)
        self.response_200(detail)
        self.assertIs(detail.data["paper_gate_satisfied"], True)
        self.assertIs(detail.data["test_net"], False)
        keys = self.get(
            "api:robot-credential-key",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )
        self.response_200(keys)
        self.assertEqual(keys.data["api_key"], self.live_credential.api_key)

    def test_another_users_proof_does_not_open_this_gate(self):
        self._complete_paper(user=self.other)
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(
                self.live_credential, name="Not theirs", enabled=True
            ),
        )
        self.response_400(response)
        detail = self.get(
            "api:robot-detail",
            pk=RobotFactory(credential=self.live_credential, strategy=self.strategy).pk,
        )
        self.assertIs(detail.data["paper_gate_satisfied"], False)

    def test_forced_enable_still_withholds_live_credential_key(self):
        robot = RobotFactory(
            credential=self.live_credential, strategy=self.strategy, enabled=False
        )
        Robot.objects.filter(pk=robot.pk).update(
            enabled=True, start_time=timezone.now()
        )
        response = self.get(
            "api:robot-credential-key",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )
        self.response_403(response)
        self.assertIn(LIVE_ENABLE_MESSAGE, response.data)
        rendered = str(response.data)
        self.assertNotIn(self.live_credential.api_key, rendered)
        self.assertNotIn(self.live_credential.secret, rendered)

    def test_database_test_net_flip_does_not_hand_out_live_keys(self):
        robot = self._enable_paper(self.paper_credential, name="Was paper")
        Credential.objects.filter(pk=self.paper_credential.pk).update(test_net=False)
        response = self.get(
            "api:robot-credential-key",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )
        self.response_403(response)
        self.assertNotIn(self.paper_credential.secret, str(response.data))

    def test_enabled_test_net_credential_cannot_be_switched_to_live(self):
        self._enable_paper(self.paper_credential, name="Running paper")
        self.login(username=self.admin.username, password="password")
        response = self.patch(
            "api:credential-detail",
            pk=self.paper_credential.pk,
            data={"test_net": False},
        )
        self.response_400(response)
        self.assertEqual(response.data["test_net"][0], LIVE_FLIP_MESSAGE)
        self.paper_credential.refresh_from_db()
        self.assertTrue(self.paper_credential.test_net)

        self.paper_credential.test_net = False
        with self.assertRaises(ValidationError):
            self.paper_credential.save()
        self.paper_credential.refresh_from_db()
        self.assertTrue(self.paper_credential.test_net)

    def test_disabled_test_net_credential_can_become_live_and_then_stays_gated(self):
        robot = RobotFactory(
            name="Idle paper",
            credential=self.paper_credential,
            strategy=self.strategy,
            enabled=False,
        )
        self.login(username=self.admin.username, password="password")
        response = self.patch(
            "api:credential-detail",
            pk=self.paper_credential.pk,
            data={"test_net": False},
        )
        self.response_200(response)
        self.paper_credential.refresh_from_db()
        self.assertFalse(self.paper_credential.test_net)
        response = self.patch("api:robot-detail", pk=robot.pk, data={"enabled": True})
        self.response_400(response)
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)
