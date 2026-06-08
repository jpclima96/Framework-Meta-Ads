"""Gerador de eventos de conversão sintéticos para o tracking em dry-run.

Produz objetos `ConversionEvent` atribuídos a Google (gclid) ou Meta (fbc/fbp).
O volume pode ser derivado das conversões reais carregadas (para a reconciliação
fazer sentido: o server-side captura ~70-90% do que a plataforma reporta).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta

import numpy as np

from ads_framework.config import Settings, get_settings
from ads_framework.tracking.schemas import ConversionEvent, UserData

_FIRST_NAMES = ["ana", "bruno", "carla", "diego", "elena", "felipe", "gabi", "hugo"]
_DOMAINS = ["example.com", "mail.com", "test.org"]


def _random_event_time(d: date, rng: np.random.Generator) -> int:
    """Timestamp (epoch) num horário plausível do dia."""
    seconds = int(rng.integers(8 * 3600, 23 * 3600))  # entre 08h e 23h
    dt = datetime.combine(d, time(0)) + timedelta(seconds=seconds)
    return int(dt.timestamp())


def _make_event(channel: str, d: date, rng: np.random.Generator, currency: str) -> ConversionEvent:
    is_google = channel == "google"
    name = str(rng.choice(_FIRST_NAMES))
    value = round(float(rng.lognormal(mean=5.6, sigma=0.4)), 2)  # ~270 médio
    user = UserData(
        email=f"{name}{int(rng.integers(1, 9999))}@{rng.choice(_DOMAINS)}",
        first_name=name,
        country="br",
        gclid=f"gclid_{uuid.uuid4().hex[:16]}" if is_google else None,
        fbc=None if is_google else f"fb.1.{uuid.uuid4().hex[:12]}",
        fbp=None if is_google else f"fb.1.{uuid.uuid4().hex[:12]}",
    )
    return ConversionEvent(
        event_name="Purchase",
        event_id=uuid.uuid4().hex,
        event_time=_random_event_time(d, rng),
        value=value,
        currency=currency,
        user_data=user,
    )


def generate_events(
    days: int = 30,
    settings: Settings | None = None,
    counts_by_channel: dict[str, int] | None = None,
    n_per_day: int = 6,
) -> list[ConversionEvent]:
    """Gera eventos de conversão espalhados pelos últimos `days` dias.

    - `counts_by_channel`: total de eventos por canal (ex.: derivado das
      conversões reais × taxa de captura). Se None, usa `n_per_day` por dia
      dividido igualmente entre google e meta.
    """
    settings = settings or get_settings()
    rng = np.random.default_rng(settings.mock_seed + 7)
    end = date.today() - timedelta(days=1)

    if counts_by_channel is None:
        half = (n_per_day * days) // 2
        counts_by_channel = {"google": half, "meta": (n_per_day * days) - half}

    events: list[ConversionEvent] = []
    for channel, total in counts_by_channel.items():
        for _ in range(int(total)):
            day_offset = int(rng.integers(0, days))
            d = end - timedelta(days=day_offset)
            events.append(_make_event(channel, d, rng, settings.mock_currency))
    return events


def capture_targets(
    conversions_by_channel: dict[str, float],
    settings: Settings | None = None,
    capture_rate: float = 0.78,
) -> dict[str, int]:
    """Converte conversões da plataforma em metas de eventos server-side.

    Aplica uma taxa de captura (< 1) com ruído leve, para a reconciliação
    mostrar uma diferença realista entre server-side e plataforma.
    """
    settings = settings or get_settings()
    rng = np.random.default_rng(settings.mock_seed + 11)
    targets: dict[str, int] = {}
    for channel, conv in conversions_by_channel.items():
        noisy = capture_rate * float(rng.uniform(0.95, 1.05))
        targets[channel] = max(0, int(round(conv * noisy)))
    return targets
