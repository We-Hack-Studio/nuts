import json
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class DemoStrategySpecificationTest(SimpleTestCase):
    def test_direction_enum_items_use_value_and_display(self):
        path = (
            Path(str(settings.APPS_DIR))
            / "scripts"
            / "fake"
            / "strategy-specification.json"
        )
        specification = json.loads(path.read_text(encoding="utf-8"))
        direction = next(
            item for item in specification["parameters"] if item["code"] == "direction"
        )

        self.assertEqual(
            direction["items"],
            [
                {"value": 1, "display": "做多"},
                {"value": -1, "display": "做空"},
            ],
        )
