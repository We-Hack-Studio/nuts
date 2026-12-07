import django.db.models.deletion
import django.utils.timezone
import model_utils.fields
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("robots", "0006_auto_20210320_1701"),
    ]

    operations = [
        migrations.AddField(
            model_name="robot",
            name="paper_mode",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "unspecified"),
                    ("mock", "mock"),
                    ("demo", "demo"),
                ],
                default="",
                max_length=8,
                verbose_name="paper mode",
            ),
        ),
        migrations.CreateModel(
            name="PaperVerification",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "created_at",
                    model_utils.fields.AutoCreatedField(
                        default=django.utils.timezone.now,
                        editable=False,
                        verbose_name="created_at",
                    ),
                ),
                (
                    "modified_at",
                    model_utils.fields.AutoLastModifiedField(
                        default=django.utils.timezone.now,
                        editable=False,
                        verbose_name="modified_at",
                    ),
                ),
                (
                    "mock_completed_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="mock completed at"
                    ),
                ),
                (
                    "demo_completed_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="demo completed at"
                    ),
                ),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="paper_verification",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="user",
                    ),
                ),
            ],
            options={
                "verbose_name": "paper verification",
                "verbose_name_plural": "paper verifications",
            },
        ),
    ]
