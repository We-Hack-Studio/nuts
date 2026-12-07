from credentials.live_keys import LIVE_KEY_REUSE_MESSAGE
from credentials.models import Credential
from credentials.tests.factories import CredentialFactory
from django.contrib.auth import get_user_model
from exchanges.tests.factories import ExchangeFactory
from rest_framework_api_key.models import APIKey
from robots.models import PaperVerification, Robot
from robots.paper_gate import LIVE_ENABLE_MESSAGE
from strategies.tests.factories import StrategyFactory
from test_plus import APITestCase

from .factories import RobotFactory

User = get_user_model()


class LiveSafetyTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", password="password", email="admin@yufuquant.cc"
        )
        self.normal = self.make_user(username="normal", password="password")
        self.binance = ExchangeFactory(name="Binance", code="binance")
        self.strategy = StrategyFactory()
        _, self.api_key = APIKey.objects.create_key(name="live-safety")
        self.paper_credential = CredentialFactory(
            user=self.admin,
            exchange=self.binance,
            test_net=True,
            api_key="paper-key",
            secret="paper-secret",
        )
        self.live_credential = CredentialFactory(
            user=self.admin,
            exchange=self.binance,
            test_net=False,
            api_key="live-key",
            secret="live-secret",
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
        return Robot.objects.get(name=name)

    def _ping(self, robot):
        return self.post(
            "api:robot-ping",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )

    def _complete_paper(self):
        demo = RobotFactory(
            name="Demo proof",
            credential=self.paper_credential,
            strategy=self.strategy,
            enabled=True,
            paper_mode="",
        )
        mock = RobotFactory(
            name="Mock proof",
            credential=self.paper_credential,
            strategy=self.strategy,
            enabled=True,
            paper_mode="mock",
        )
        self._ping(demo)
        self._ping(mock)
        row = PaperVerification.objects.get(user=self.admin)
        self.assertIsNotNone(row.demo_completed_at)
        self.assertIsNotNone(row.mock_completed_at)
        return row

    def _plant_live_key_onto_paper_key(self):
        Credential.objects.filter(pk=self.live_credential.pk).update(
            api_key=self.paper_credential.api_key
        )
        self.live_credential.refresh_from_db()

    def test_proved_live_robot_cannot_enable_when_key_reuses_paper(self):
        self._complete_paper()
        self._plant_live_key_onto_paper_key()
        robot = RobotFactory(
            name="Live reused",
            credential=self.live_credential,
            strategy=self.strategy,
            enabled=False,
        )
        self.login(username=self.admin.username, password="password")
        response = self.patch("api:robot-detail", pk=robot.pk, data={"enabled": True})
        self.response_400(response)
        self.assertEqual(response.data["enabled"][0], LIVE_KEY_REUSE_MESSAGE)
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)

    def test_credential_key_refuses_a_live_key_that_reuses_paper(self):
        self._complete_paper()
        self._plant_live_key_onto_paper_key()
        robot = RobotFactory(
            name="Live reused",
            credential=self.live_credential,
            strategy=self.strategy,
            enabled=False,
        )
        response = self.get(
            "api:robot-credential-key",
            pk=robot.pk,
            extra={"HTTP_X_API_KEY": self.api_key},
        )
        self.response_403(response)
        self.assertIn(LIVE_KEY_REUSE_MESSAGE, response.data)
        self.assertNotIn(LIVE_ENABLE_MESSAGE, response.data)
        rendered = str(response.data)
        self.assertNotIn("secret", rendered)
        self.assertNotIn(self.live_credential.secret, rendered)
        self.assertNotIn(self.paper_credential.secret, rendered)

    def test_distinct_keys_still_enable_a_live_robot_after_proofs(self):
        self._complete_paper()
        Credential.objects.filter(pk=self.paper_credential.pk).update(
            api_key="paper-key"
        )
        Credential.objects.filter(pk=self.live_credential.pk).update(api_key="live-key")
        self.live_credential.refresh_from_db()
        self.login(username=self.admin.username, password="password")
        response = self.post(
            "api:robot-list",
            data=self._robot_payload(
                self.live_credential, name="Live distinct", enabled=True
            ),
        )
        self.response_201(response)
        robot = Robot.objects.get(name="Live distinct")
        self.assertTrue(robot.enabled)

    def test_emergency_stop_disables_paper_robot_and_is_idempotent(self):
        robot = self._enable_paper(self.paper_credential, name="Running paper")
        start_time = robot.start_time
        self.assertIsNotNone(start_time)
        response = self.post("api:robot-emergency-stop", pk=robot.pk)
        self.response_200(response)
        self.assertEqual(response.data, {"id": robot.pk, "enabled": False})
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)
        self.assertEqual(robot.start_time, start_time)
        again = self.post("api:robot-emergency-stop", pk=robot.pk)
        self.response_200(again)
        self.assertEqual(again.data, {"id": robot.pk, "enabled": False})
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)
        self.assertEqual(robot.start_time, start_time)

    def test_emergency_stop_disables_a_forced_live_robot_without_proofs(self):
        robot = RobotFactory(
            credential=self.live_credential,
            strategy=self.strategy,
            enabled=False,
        )
        Robot.objects.filter(pk=robot.pk).update(enabled=True)
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())
        self.login(username=self.admin.username, password="password")
        response = self.post("api:robot-emergency-stop", pk=robot.pk)
        self.response_200(response)
        self.assertIs(response.data["enabled"], False)
        robot.refresh_from_db()
        self.assertFalse(robot.enabled)
        self.assertFalse(PaperVerification.objects.filter(user=self.admin).exists())

    def test_emergency_stop_permission_and_missing_robot(self):
        robot = RobotFactory(
            credential=self.live_credential,
            strategy=self.strategy,
            enabled=False,
        )
        Robot.objects.filter(pk=robot.pk).update(enabled=True)
        response = self.post("api:robot-emergency-stop", pk=robot.pk)
        self.response_401(response)
        self.login(username=self.normal.username, password="password")
        response = self.post("api:robot-emergency-stop", pk=robot.pk)
        self.response_403(response)
        robot.refresh_from_db()
        self.assertTrue(robot.enabled)
        self.login(username=self.admin.username, password="password")
        missing = self.post("api:robot-emergency-stop", pk=999999)
        self.response_404(missing)
