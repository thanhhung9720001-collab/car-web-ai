from decimal import Decimal, ROUND_HALF_UP


# Mid-market reference rate checked on 2026-12-12. Stored car prices remain INR.
INR_TO_VND = Decimal("282.38")


def inr_to_vnd(amount: Decimal | int | float | None) -> int | None:
    if amount is None:
        return None
    return int(
        (Decimal(str(amount)) * INR_TO_VND).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def vnd_to_inr(amount: int | Decimal | None) -> Decimal | None:
    if amount is None:
        return None
    return (Decimal(str(amount)) / INR_TO_VND).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def format_vnd(amount: Decimal | int | float | None) -> str:
    converted = inr_to_vnd(amount)
    return f"{converted:,}" if converted is not None else "—"
