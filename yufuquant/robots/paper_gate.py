from typing import Optional

from credentials.live_keys import LIVE_KEY_REUSE_MESSAGE, credential_reuses_other_mode
from django.core.exceptions import ValidationError
from django.utils import timezone

LIVE_ENABLE_MESSAGE = "实盘机器人需先完成模拟和币安模拟盘验证"
LIVE_FLIP_MESSAGE = "已启用的测试网机器人不能直接改成实盘。"
PAPER_MODE_MESSAGE = "只有测试网机器人可以标记模拟或币安模拟盘。"
PAPER_MOCK = "mock"
PAPER_DEMO = "demo"
PAPER_MODE_CHOICES = (
    ("", "unspecified"),
    (PAPER_MOCK, "mock"),
    (PAPER_DEMO, "demo"),
)


def gate_satisfied(user_id) -> bool:
    if not user_id:
        return False
    from robots.models import PaperVerification

    row = (
        PaperVerification.objects.filter(user_id=user_id)
        .only("mock_completed_at", "demo_completed_at")
        .first()
    )
    return bool(row and row.mock_completed_at and row.demo_completed_at)


def live_key_denial(robot) -> Optional[str]:
    credential = robot.credential
    if credential.test_net:
        return None
    if credential_reuses_other_mode(
        credential.user_id,
        credential.test_net,
        credential.api_key,
        exclude_pk=credential.pk,
    ):
        return LIVE_KEY_REUSE_MESSAGE
    if not gate_satisfied(credential.user_id):
        return LIVE_ENABLE_MESSAGE
    return None


def previous_robot_state(robot_id):
    if not robot_id:
        return None
    from robots.models import Robot

    return (
        Robot.objects.filter(pk=robot_id)
        .values("enabled", "start_time", "paper_mode", "credential__test_net")
        .first()
    )


def rejection_errors(credential, enabled, paper_mode, start_time, previous):
    errors = {}
    mode = paper_mode or ""
    if mode not in dict(PAPER_MODE_CHOICES):
        errors["paper_mode"] = "纸面类型只能是模拟或币安模拟盘。"
        return errors
    stored_mode = (previous or {}).get("paper_mode") or ""
    if not credential.test_net and mode and mode != stored_mode:
        errors["paper_mode"] = PAPER_MODE_MESSAGE
    live = not credential.test_net
    already_live = bool(
        previous and previous["enabled"] and previous["credential__test_net"] is False
    )
    enabling = bool(enabled) and not already_live
    if (
        live
        and enabling
        and credential_reuses_other_mode(
            credential.user_id,
            credential.test_net,
            credential.api_key,
            exclude_pk=credential.pk,
        )
    ):
        errors["enabled"] = LIVE_KEY_REUSE_MESSAGE
    elif live and not gate_satisfied(credential.user_id):
        starting = bool(start_time) and not (previous and previous["start_time"])
        if enabling or starting:
            errors["enabled"] = LIVE_ENABLE_MESSAGE
    return errors


def enforce_model_save(robot):
    if not robot.credential_id:
        return
    errors = rejection_errors(
        robot.credential,
        robot.enabled,
        robot.paper_mode,
        robot.start_time,
        previous_robot_state(robot.pk),
    )
    if errors:
        raise ValidationError(errors)


def stamp_start_time(robot, update_fields=None):
    previous = previous_robot_state(robot.pk)
    if (
        robot.enabled
        and not (previous and previous["enabled"])
        and robot.start_time is None
    ):
        robot.start_time = timezone.now()
        if update_fields is not None:
            update_fields = set(update_fields)
            update_fields.add("start_time")
    return update_fields


def record_paper_progress(robot) -> None:
    if not robot.enabled or not robot.credential_id:
        return
    credential = robot.credential
    if not credential.test_net:
        return
    mode = robot.paper_mode or ""
    exchange_code = (credential.exchange.code or "").lower()
    demo_proof = mode in ("", PAPER_DEMO) and exchange_code == "binance"
    if mode == PAPER_MOCK:
        field = "mock_completed_at"
    elif demo_proof:
        field = "demo_completed_at"
    else:
        return
    from robots.models import PaperVerification

    row, _created = PaperVerification.objects.get_or_create(user_id=credential.user_id)
    if getattr(row, field) is not None:
        return
    setattr(row, field, timezone.now())
    row.save(update_fields=[field, "modified_at"])
