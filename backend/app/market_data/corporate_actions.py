"""Decimal corporate-action adjustment engine and position-continuity mathematics.

Explicit ratio conventions:
- Stock split (`action_type == 'split'`):
  `ratio_numerator` = new shares issued per `ratio_denominator` existing shares.
  Example: `2:1` split -> `ratio_numerator=2, ratio_denominator=1` -> `share_factor = 2`,
  pre-ex prices adjust by `1/2`, pre-ex volumes scale by `2`.
- Bonus issue (`action_type == 'bonus'`):
  Indian NSE/BSE convention where `ratio_numerator` = bonus shares granted per
  `ratio_denominator` shares held.
  Example: `1:1` bonus (`1` free share per `1` held) -> `share_factor = (1 + 1) / 1 = 2`,
  pre-ex prices adjust by `1/2`, pre-ex volumes scale by `2`.
  Example: `1:2` bonus (`1` bonus share per `2` held) -> `share_factor = (2 + 1) / 2 = 1.5`.
- Cash dividend (`action_type == 'dividend'`):
  Only applied to price series when `mode == 'split_bonus_dividend'`.
  Factor per ex-date uses immediately preceding raw close `C_prev`:
  `price_factor = (C_prev - cash_amount) / C_prev` (share count and volume remain `1x`).

All raw OHLCV data stays immutable. Future corporate actions (`ex_date > as_of_date`)
never adjust historical slices prior to their effective ex-date, and already-adjusted
bars fail closed against double adjustment.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any, Literal

from app.core.money import money, price, to_decimal
from app.market_data.bars import Bar
from app.market_data.calendar import MARKET_TZ
from app.market_data.quality import parse_timestamp

AdjustmentMode = Literal["unadjusted", "split_bonus", "split_bonus_dividend"]
SUPPORTED_ADJUSTMENT_MODES = frozenset({"unadjusted", "split_bonus", "split_bonus_dividend"})
FRACTION_SCALE = Decimal("0.000001")


class CorporateActionError(ValueError):
    """Base error for invalid, conflicting, or duplicate corporate action processing."""


class CorporateActionValidationError(CorporateActionError):
    """Raised when corporate action ratios or cash amounts are missing or non-positive."""


class CorporateActionConflictError(CorporateActionError):
    """Raised when conflicting corporate actions exist for the same type and ex-date."""


class DoubleAdjustmentError(CorporateActionError):
    """Raised if caller attempts to adjust an already corporate-action-adjusted bar series."""


@dataclass(frozen=True)
class CorporateActionInput:
    action_id: str
    action_type: str
    ex_date: date
    ratio_numerator: Decimal | None = None
    ratio_denominator: Decimal | None = None
    cash_amount: Decimal | None = None
    source: str = ""
    notes: str = ""


@dataclass(frozen=True)
class AppliedAdjustmentRecord:
    action_id: str
    action_type: str
    ex_date: date
    share_factor: Decimal
    price_factor: Decimal
    cash_amount: Decimal | None
    source: str
    bars_affected: int
    notes: str


@dataclass(frozen=True)
class AdjustedSeriesResult:
    mode: AdjustmentMode
    raw_bars: tuple[Bar, ...]
    adjusted_bars: list[Bar]
    applied_actions: list[AppliedAdjustmentRecord]
    warnings: list[str]


@dataclass(frozen=True)
class PositionContinuityCalc:
    action_id: str
    action_type: str
    ex_date: date
    share_factor: Decimal
    before_quantity: int
    after_quantity: int
    before_fractional_entitlement: Decimal
    after_fractional_entitlement: Decimal
    fractional_delta: Decimal
    before_average_price: Decimal
    after_average_price: Decimal
    before_stop_price: Decimal
    after_stop_price: Decimal
    before_target_price: Decimal | None
    after_target_price: Decimal | None
    notes: str


def to_corporate_action_inputs(records: Sequence[Any]) -> list[CorporateActionInput]:
    """Normalize SQLAlchemy `CorporateAction`, provider `CorporateActionRecord`, or dicts."""
    out: list[CorporateActionInput] = []
    for item in records:
        if isinstance(item, CorporateActionInput):
            out.append(item)
            continue
        if isinstance(item, dict):
            atype = str(item["action_type"]).strip().lower()
            ex_dt = item["ex_date"]
            src = str(item.get("source") or "historical_import").strip()
            aid = str(item.get("id") or item.get("action_id") or f"{atype}|{ex_dt.isoformat()}|{src}")
            num = item.get("ratio_numerator")
            den = item.get("ratio_denominator")
            cash = item.get("cash_amount")
            notes = str(item.get("notes") or "").strip()
        else:
            atype = str(item.action_type).strip().lower()
            ex_dt = item.ex_date
            src = str(getattr(item, "source", "") or "historical_import").strip()
            raw_id = getattr(item, "id", None) or getattr(item, "action_id", None)
            aid = str(raw_id) if raw_id else f"{atype}|{ex_dt.isoformat()}|{src}"
            num = getattr(item, "ratio_numerator", None)
            den = getattr(item, "ratio_denominator", None)
            cash = getattr(item, "cash_amount", None)
            notes = str(getattr(item, "notes", "") or "").strip()

        out.append(
            CorporateActionInput(
                action_id=aid,
                action_type=atype,
                ex_date=ex_dt,
                ratio_numerator=to_decimal(num, name="ratio_numerator") if num is not None else None,
                ratio_denominator=(
                    to_decimal(den, name="ratio_denominator") if den is not None else None
                ),
                cash_amount=(
                    to_decimal(cash, name="cash_amount") if cash is not None else None
                ),
                source=src,
                notes=notes,
            )
        )
    return out


def compute_action_factors(
    action: CorporateActionInput,
    *,
    mode: AdjustmentMode,
    prev_raw_close: Decimal | None = None,
) -> tuple[Decimal, Decimal, str | None]:
    """Return exact Decimal `(price_factor, share_factor, optional_warning)` for one action.

    `price_factor` multiplies historical pre-ex prices (`< 1` for forward splits/bonuses/dividends).
    `share_factor` multiplies pre-ex share quantities & historical volume (`> 1` for forward splits/bonuses).
    """
    if mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise CorporateActionValidationError(f"Unsupported adjustment mode: {mode!r}")

    atype = action.action_type.strip().lower()
    if atype == "split":
        if action.ratio_numerator is None or action.ratio_denominator is None:
            raise CorporateActionValidationError(
                f"Split action on {action.ex_date} is missing ratio_numerator/ratio_denominator."
            )
        num = to_decimal(action.ratio_numerator, name="ratio_numerator")
        den = to_decimal(action.ratio_denominator, name="ratio_denominator")
        if num <= Decimal("0") or den <= Decimal("0"):
            raise CorporateActionValidationError(
                f"Split ratios must be strictly positive (got {num}:{den} on {action.ex_date})."
            )
        share_factor = num / den
        price_factor = den / num
        return price_factor, share_factor, None

    if atype == "bonus":
        if action.ratio_numerator is None or action.ratio_denominator is None:
            raise CorporateActionValidationError(
                f"Bonus action on {action.ex_date} is missing ratio_numerator/ratio_denominator."
            )
        bonus_shares = to_decimal(action.ratio_numerator, name="ratio_numerator")
        held_shares = to_decimal(action.ratio_denominator, name="ratio_denominator")
        if bonus_shares <= Decimal("0") or held_shares <= Decimal("0"):
            raise CorporateActionValidationError(
                f"Bonus ratios must be strictly positive (got {bonus_shares}:{held_shares} on {action.ex_date})."
            )
        share_factor = (held_shares + bonus_shares) / held_shares
        price_factor = held_shares / (held_shares + bonus_shares)
        return price_factor, share_factor, None

    if atype == "dividend":
        if mode != "split_bonus_dividend":
            return (
                Decimal("1"),
                Decimal("1"),
                f"dividend_unadjusted:{action.ex_date.isoformat()} (mode={mode})",
            )
        if action.cash_amount is None:
            raise CorporateActionValidationError(
                f"Dividend action on {action.ex_date} is missing cash_amount."
            )
        cash = to_decimal(action.cash_amount, name="cash_amount")
        if cash <= Decimal("0"):
            raise CorporateActionValidationError(
                f"Dividend cash_amount must be positive (got {cash} on {action.ex_date})."
            )
        if prev_raw_close is None or prev_raw_close <= Decimal("0"):
            raise CorporateActionValidationError(
                f"Cannot compute dividend factor on {action.ex_date}: missing positive pre-ex close."
            )
        if cash >= prev_raw_close:
            raise CorporateActionValidationError(
                f"Dividend cash_amount ({cash}) >= pre-ex close ({prev_raw_close}) on {action.ex_date}."
            )
        price_factor = (prev_raw_close - cash) / prev_raw_close
        return price_factor, Decimal("1"), None

    return (
        Decimal("1"),
        Decimal("1"),
        f"unadjusted_non_ratio_action:{atype}:{action.ex_date.isoformat()} (manual review required)",
    )


def deduplicate_corporate_actions(
    actions: Sequence[CorporateActionInput],
) -> tuple[list[CorporateActionInput], list[str]]:
    """Deduplicate identical actions across sources; fail closed on conflicting definitions."""
    by_key: dict[tuple[str, date], CorporateActionInput] = {}
    warnings: list[str] = []
    ordered = sorted(actions, key=lambda a: (a.ex_date, a.action_type, a.source, a.action_id))
    for act in ordered:
        key = (act.action_type.strip().lower(), act.ex_date)
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = act
            continue
        same_params = (
            existing.ratio_numerator == act.ratio_numerator
            and existing.ratio_denominator == act.ratio_denominator
            and existing.cash_amount == act.cash_amount
        )
        if not same_params:
            raise CorporateActionConflictError(
                f"Conflicting {key[0]} definitions on ex_date={key[1].isoformat()} between "
                f"source='{existing.source}' and source='{act.source}'."
            )
        warnings.append(
            f"deduplicated_corporate_action:{key[0]}:{key[1].isoformat()} (kept={existing.source}, skipped={act.source})"
        )
    deduped = sorted(by_key.values(), key=lambda a: (a.ex_date, a.action_type, a.action_id))
    return deduped, warnings


def _market_date(bar: Bar) -> date:
    return parse_timestamp(bar.bar_time).astimezone(MARKET_TZ).date()


def adjust_bars_for_corporate_actions(
    raw_bars: Sequence[Bar],
    actions: Sequence[CorporateActionInput],
    *,
    mode: AdjustmentMode = "split_bonus",
    as_of_date: date | None = None,
    already_applied_action_ids: frozenset[str] = frozenset(),
) -> AdjustedSeriesResult:
    """Create separate corporate-action-adjusted research bars while leaving raw OHLCV untouched."""
    if mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise CorporateActionValidationError(f"Unsupported adjustment mode: {mode!r}")

    immutable_raw = tuple(raw_bars)
    if any(b.is_adjusted for b in immutable_raw):
        raise DoubleAdjustmentError(
            "Input bars are already corporate-action adjusted; refusing double adjustment."
        )
    if not immutable_raw:
        return AdjustedSeriesResult(
            mode=mode,
            raw_bars=immutable_raw,
            adjusted_bars=[],
            applied_actions=[],
            warnings=[],
        )

    bar_dates = [_market_date(b) for b in immutable_raw]
    causal_cutoff = as_of_date if as_of_date is not None else max(bar_dates)

    deduped_actions, dedup_warnings = deduplicate_corporate_actions(actions)
    warnings = list(dedup_warnings)

    # Filter strictly causal actions whose ex_date <= cutoff and not previously applied
    eligible: list[CorporateActionInput] = []
    for act in deduped_actions:
        if act.ex_date > causal_cutoff:
            continue
        if act.action_id in already_applied_action_ids:
            warnings.append(f"skipped_already_applied_action:{act.action_id}")
            continue
        if not any(d < act.ex_date for d in bar_dates):
            # All loaded bars are already on or after this ex_date; nothing pre-ex exists to scale
            continue
        eligible.append(act)

    if mode == "unadjusted" or not eligible:
        for act in eligible:
            if act.action_type in {"split", "bonus", "dividend"}:
                warnings.append(
                    f"unadjusted_corporate_action_present:{act.action_type}:{act.ex_date.isoformat()}"
                )
        raw_clones = [
            replace(b, is_adjusted=False, adjustment_mode="unadjusted", applied_action_ids=())
            for b in immutable_raw
        ]
        return AdjustedSeriesResult(
            mode=mode,
            raw_bars=immutable_raw,
            adjusted_bars=raw_clones,
            applied_actions=[],
            warnings=warnings,
        )

    # Evaluate each eligible action against raw pre-ex close (chronologically latest-to-earliest)
    applied_records: list[AppliedAdjustmentRecord] = []
    action_factors: list[tuple[CorporateActionInput, Decimal, Decimal]] = []

    for act in eligible:
        pre_ex_indices = [i for i, d in enumerate(bar_dates) if d < act.ex_date]
        prev_raw_close = immutable_raw[pre_ex_indices[-1]].close if pre_ex_indices else None
        p_fac, s_fac, warn = compute_action_factors(
            act, mode=mode, prev_raw_close=prev_raw_close
        )
        if warn:
            warnings.append(warn)
        if p_fac != Decimal("1") or s_fac != Decimal("1"):
            action_factors.append((act, p_fac, s_fac))
            applied_records.append(
                AppliedAdjustmentRecord(
                    action_id=act.action_id,
                    action_type=act.action_type,
                    ex_date=act.ex_date,
                    share_factor=s_fac.quantize(FRACTION_SCALE, rounding=ROUND_HALF_UP),
                    price_factor=p_fac.quantize(FRACTION_SCALE, rounding=ROUND_HALF_UP),
                    cash_amount=act.cash_amount,
                    source=act.source,
                    bars_affected=len(pre_ex_indices),
                    notes=act.notes,
                )
            )

    if not action_factors:
        raw_clones = [
            replace(b, is_adjusted=False, adjustment_mode="unadjusted", applied_action_ids=())
            for b in immutable_raw
        ]
        return AdjustedSeriesResult(
            mode=mode,
            raw_bars=immutable_raw,
            adjusted_bars=raw_clones,
            applied_actions=[],
            warnings=warnings,
        )

    adjusted_out: list[Bar] = []
    for bar, b_date in zip(immutable_raw, bar_dates):
        cum_p = Decimal("1")
        cum_v = Decimal("1")
        bar_action_ids: list[str] = []
        for act, p_fac, s_fac in action_factors:
            if b_date < act.ex_date:
                cum_p *= p_fac
                cum_v *= s_fac
                bar_action_ids.append(act.action_id)

        if not bar_action_ids:
            adjusted_out.append(
                replace(
                    bar,
                    is_adjusted=True,
                    adjustment_mode=mode,
                    applied_action_ids=(),
                )
            )
            continue

        raw_o = to_decimal(bar.open, name="open")
        raw_h = to_decimal(bar.high, name="high")
        raw_l = to_decimal(bar.low, name="low")
        raw_c = to_decimal(bar.close, name="close")

        adj_o = price(raw_o * cum_p)
        adj_h = price(raw_h * cum_p)
        adj_l = price(raw_l * cum_p)
        adj_c = price(raw_c * cum_p)
        if min(adj_o, adj_h, adj_l, adj_c) <= Decimal("0"):
            raise CorporateActionValidationError(
                f"Adjusted price rounded to zero at {bar.bar_time}; check extreme split ratio."
            )
        # Preserve OHLC invariant under 4dp rounding ties
        adj_h = max(adj_o, adj_h, adj_l, adj_c)
        adj_l = min(adj_o, adj_h, adj_l, adj_c)
        adj_vol = int((Decimal(bar.volume) * cum_v).to_integral_value(rounding=ROUND_HALF_UP))

        adjusted_out.append(
            Bar(
                symbol=bar.symbol,
                exchange=bar.exchange,
                timeframe=bar.timeframe,
                bar_time=bar.bar_time,
                open=adj_o,
                high=adj_h,
                low=adj_l,
                close=adj_c,
                volume=adj_vol,
                source=bar.source,
                quality_status=bar.quality_status,
                is_adjusted=True,
                adjustment_mode=mode,
                applied_action_ids=tuple(bar_action_ids),
            )
        )

    return AdjustedSeriesResult(
        mode=mode,
        raw_bars=immutable_raw,
        adjusted_bars=adjusted_out,
        applied_actions=applied_records,
        warnings=warnings,
    )


def compute_position_continuity(
    *,
    quantity: int,
    average_price: Decimal,
    stop_price: Decimal,
    target_price: Decimal | None,
    current_fractional_entitlement: Decimal = Decimal("0"),
    action: CorporateActionInput,
) -> PositionContinuityCalc:
    """Compute exact integer share count, explicit fractional entitlement, and adjusted stops/targets.

    Supports `split` and `bonus` actions without inventing cash-in-lieu proceeds.
    """
    if quantity <= 0:
        raise CorporateActionValidationError(f"Position quantity must be positive, got {quantity}")
    atype = action.action_type.strip().lower()
    if atype not in {"split", "bonus"}:
        raise CorporateActionValidationError(
            f"Position share continuity applies only to split/bonus actions, got {atype!r}"
        )

    price_factor, share_factor, _ = compute_action_factors(action, mode="split_bonus")
    curr_frac = to_decimal(current_fractional_entitlement, name="current_fractional_entitlement")
    if curr_frac < Decimal("0"):
        raise CorporateActionValidationError("Fractional entitlement cannot be negative")

    avg_d = to_decimal(average_price, name="average_price")
    stop_d = to_decimal(stop_price, name="stop_price")
    tgt_d = to_decimal(target_price, name="target_price") if target_price is not None else None
    if avg_d <= Decimal("0") or stop_d <= Decimal("0"):
        raise CorporateActionValidationError("Position average_price and stop_price must be positive")

    total_entitlement = (Decimal(quantity) * share_factor) + curr_frac
    whole_shares = int(total_entitlement.to_integral_value(rounding=ROUND_FLOOR))
    rem_frac = (total_entitlement - Decimal(whole_shares)).quantize(
        FRACTION_SCALE, rounding=ROUND_HALF_UP
    )
    frac_delta = (rem_frac - curr_frac).quantize(FRACTION_SCALE, rounding=ROUND_HALF_UP)

    if whole_shares < 1:
        raise CorporateActionValidationError(
            f"Corporate action {atype} ({share_factor}x) leaves zero whole shares ({total_entitlement}); manual resolution required without inventing cash-in-lieu."
        )

    new_avg = price(avg_d * price_factor)
    new_stop = price(stop_d * price_factor)
    new_tgt = price(tgt_d * price_factor) if tgt_d is not None else None

    if min(new_avg, new_stop) <= Decimal("0"):
        raise CorporateActionValidationError("Adjusted position prices collapsed to zero")
    if stop_d < avg_d and new_stop >= new_avg:
        tightened = price(new_avg - Decimal("0.0001"))
        if tightened > Decimal("0"):
            new_stop = tightened

    note = (
        f"{atype} {action.ratio_numerator}:{action.ratio_denominator} on ex_date={action.ex_date.isoformat()} "
        f"(factor={share_factor.quantize(FRACTION_SCALE)}): qty {quantity}->{whole_shares}, "
        f"fractional_entitlement={rem_frac} (no cash-in-lieu fabricated)."
    )
    return PositionContinuityCalc(
        action_id=action.action_id,
        action_type=atype,
        ex_date=action.ex_date,
        share_factor=share_factor.quantize(FRACTION_SCALE, rounding=ROUND_HALF_UP),
        before_quantity=quantity,
        after_quantity=whole_shares,
        before_fractional_entitlement=curr_frac.quantize(FRACTION_SCALE, rounding=ROUND_HALF_UP),
        after_fractional_entitlement=rem_frac,
        fractional_delta=frac_delta,
        before_average_price=price(avg_d),
        after_average_price=new_avg,
        before_stop_price=price(stop_d),
        after_stop_price=new_stop,
        before_target_price=price(tgt_d) if tgt_d is not None else None,
        after_target_price=new_tgt,
        notes=note,
    )
