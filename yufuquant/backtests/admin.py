from django.contrib import admin

from .models import Backtest


@admin.register(Backtest)
class BacktestAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "strategy",
        "pair",
        "status",
        "initial_capital",
        "created_at",
    ]
    list_filter = ["status", "pair"]
