"""Tank sounding / ullage calibration lookup with trim interpolation."""

from __future__ import annotations

from dataclasses import dataclass

TRIM_BREAKS = [-6, -4, -3, -2, -1, 0, 1, 2]

# Tanks with sounding calibration only (no ullage)
SOUNDING_ONLY_TANK_IDS = frozenset({"GOV1"})


def tank_supports_ullage(tank_id: str | None) -> bool:
    if not tank_id:
        return True
    return tank_id not in SOUNDING_ONLY_TANK_IDS


@dataclass
class SoundingRow:
    snd_cm: float
    ullage_cm: float
    volumes: list[float | None]  # length 8, aligned with TRIM_BREAKS


def _linear_interp(x: float, x0: float, x1: float, y0: float, y1: float) -> float:
    if x1 == x0:
        return y0
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0)


def _match_bracket(values: list[float], target: float) -> tuple[int, int]:
    """Return (i0, i1) bracket indices for linear interpolation (ascending keys)."""
    if not values:
        return 0, 0
    idx = 0
    for i, v in enumerate(values):
        if v <= target:
            idx = i
    i1 = min(idx + 1, len(values) - 1)
    return idx, i1


def _match_bracket_ullage(values: list[float], target: float) -> tuple[int, int]:
    """Bracket ullage readings stored in ascending-sounding / descending-ullage order."""
    if not values:
        return 0, 0
    if target >= values[0]:
        return 0, min(1, len(values) - 1)
    if target <= values[-1]:
        return max(0, len(values) - 2), len(values) - 1
    for i in range(len(values) - 1):
        if values[i] >= target >= values[i + 1]:
            return i, i + 1
    return max(0, len(values) - 2), len(values) - 1


def _interp_trim(volumes: list[float | None], trim: float) -> float | None:
    """Interpolate volume across trim columns."""
    pts = [(t, v) for t, v in zip(TRIM_BREAKS, volumes) if v is not None]
    if not pts:
        return None
    if trim <= pts[0][0]:
        return pts[0][1]
    if trim >= pts[-1][0]:
        return pts[-1][1]
    i0, i1 = _match_bracket([p[0] for p in pts], trim)
    t0, v0 = pts[i0]
    t1, v1 = pts[i1]
    return _linear_interp(trim, t0, t1, v0, v1)


def _volume_at_row(row: SoundingRow, trim: float) -> float | None:
    return _interp_trim(row.volumes, trim)


def volume_from_sounding(
    table: list[SoundingRow],
    reading_cm: float,
    trim: float,
    mode: str = "Sounding",
) -> float | None:
    """
    Bilinear interpolation matching Excel Tank Monitoring formulas.
    mode: 'Sounding' uses snd column; 'Ullage' uses ullage column.
    """
    if not table or reading_cm is None:
        return None

    use_ullage = mode.strip().lower() == "ullage"
    keys = [r.ullage_cm if use_ullage else r.snd_cm for r in table]
    trim_val = trim if trim is not None else 0.0

    i0, i1 = (
        _match_bracket_ullage(keys, reading_cm)
        if use_ullage
        else _match_bracket(keys, reading_cm)
    )
    r0, r1 = table[i0], table[i1]
    k0, k1 = keys[i0], keys[i1]

    v0 = _volume_at_row(r0, trim_val)
    v1 = _volume_at_row(r1, trim_val)
    if v0 is None and v1 is None:
        return None
    if v0 is None:
        return v1
    if v1 is None:
        return v0
    if k1 == k0:
        return v0
    vol_snd = _linear_interp(reading_cm, k0, k1, v0, v1)

    # Trim interpolation between adjacent trim bands (Excel second stage)
    i0t, i1t = _match_bracket(TRIM_BREAKS, trim_val)
    if i0t == i1t or TRIM_BREAKS[i0t] == TRIM_BREAKS[i1t]:
        return vol_snd

    def vol_at_trim(ti: int) -> float:
        v_a = _linear_interp(
            reading_cm,
            k0,
            k1,
            r0.volumes[ti] or 0,
            r1.volumes[ti] or 0,
        )
        return v_a

    va = vol_at_trim(i0t)
    vb = vol_at_trim(i1t)
    t0, t1 = TRIM_BREAKS[i0t], TRIM_BREAKS[i1t]
    return _linear_interp(trim_val, t0, t1, va, vb)


def sounding_from_volume(
    table: list[SoundingRow],
    target_m3: float,
    trim: float,
    mode: str = "Sounding",
) -> float | None:
    """Inverse lookup: find sounding/ullage cm for a target volume at trim."""
    if not table or target_m3 is None or target_m3 <= 0:
        return None

    use_ullage = mode.strip().lower() == "ullage"
    samples: list[tuple[float, float]] = []
    for row in table:
        key = row.ullage_cm if use_ullage else row.snd_cm
        vol = volume_from_sounding(table, key, trim, mode)
        if vol is not None:
            samples.append((key, vol))
    if not samples:
        return None

    samples.sort(key=lambda p: p[0])

    for i in range(len(samples) - 1):
        k0, v0 = samples[i]
        k1, v1 = samples[i + 1]
        lo_v, hi_v = min(v0, v1), max(v0, v1)
        if lo_v <= target_m3 <= hi_v:
            if v1 == v0:
                return k0
            return _linear_interp(target_m3, v0, v1, k0, k1)

    # Below/above table range — return nearest calibration point
    if target_m3 <= min(v for _, v in samples):
        return min(samples, key=lambda p: p[1])[0]
    if target_m3 >= max(v for _, v in samples):
        return max(samples, key=lambda p: p[1])[0]
    return None


def rows_from_db(db_rows) -> list[SoundingRow]:
    return [
        SoundingRow(
            snd_cm=r.snd_cm,
            ullage_cm=r.ullage_cm,
            volumes=r.volumes_by_trim(),
        )
        for r in db_rows
    ]
