"""Three discrete inventory models. Pure Python; no UI or external dependency.

All calculations use Fraction so probability boundaries and decimal quantities
are exact. Conversion to float is only for the JSON/display layer.
"""

from decimal import Decimal, InvalidOperation
from fractions import Fraction
import re


class InputError(ValueError):
    """A validation message that can be shown directly to the user."""


MAX_ROWS = 40
MAX_STATES = 5000
MAX_WORK = 250_000
TRANSLATE = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬", "01234567890123456789.,")


def number(value, label, *, positive=False, integer=False, maximum=10**12):
    if isinstance(value, bool) or value is None:
        raise InputError(f"{label} را به صورت عدد وارد کنید.")
    raw = str(value).strip().translate(TRANSLATE)
    if len(raw) > 40:
        raise InputError(f"عدد واردشده برای {label} بیش از حد طولانی است.")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", raw):
        raw = raw.replace(",", "")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise InputError(f"{label} معتبر نیست؛ برای اعشار از نقطه استفاده کنید.") from None
    if not value.is_finite() or value < 0 or value > maximum:
        raise InputError(f"{label} باید بین صفر و {maximum:,} باشد.")
    if positive and value == 0:
        raise InputError(f"{label} باید بزرگ‌تر از صفر باشد.")
    if integer and value != value.to_integral_value():
        raise InputError(f"{label} باید عدد صحیح باشد.")
    if value.as_tuple().exponent < -6:
        raise InputError(f"برای {label} حداکثر ۶ رقم اعشار وارد کنید.")
    return Fraction(value)


def distribution(rows, label, *, lead=False):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise InputError(f"جدول {label} باید بین ۱ تا {MAX_ROWS} ردیف داشته باشد.")
    result = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise InputError(f"ردیف {i} جدول {label} معتبر نیست.")
        x = number(row.get("value"), f"مقدار ردیف {i} ({label})", integer=lead,
                   maximum=100 if lead else 10**9)
        p = number(row.get("probability"), f"احتمال ردیف {i} ({label})", maximum=100) / 100
        if p:
            result[x] = result.get(x, Fraction(0)) + p
    if sum(result.values()) != 1:
        total = float(sum(result.values()) * 100)
        raise InputError(f"جمع احتمال‌های جدول {label} برابر {total:g}٪ است؛ باید دقیقاً ۱۰۰٪ باشد.")
    return dict(sorted(result.items()))


def mean(pmf):
    return sum((x * p for x, p in pmf.items()), Fraction(0))


def lead_time_demand(demand, lead):
    """Mixture of independent, identically distributed demand convolutions.

    A lead time of n means n full demand periods, including n=0. Independence
    of demand across periods and of demand from lead time is assumed.
    """
    current = {Fraction(0): Fraction(1)}
    result = {}
    work = 0
    for period in range(int(max(lead)) + 1):
        if period in lead:
            weight = lead[period]
            for x, p in current.items():
                result[x] = result.get(x, Fraction(0)) + weight * p
            if len(result) > MAX_STATES:
                raise InputError("تعداد حالت‌ها زیاد است؛ تعداد مقادیر تقاضا یا زمان تأمین را کمتر کنید.")
        if period == max(lead):
            break
        work += len(current) * len(demand)
        if work > MAX_WORK:
            raise InputError("این ترکیب ورودی برای دموی آموزشی بزرگ است؛ زمان تأمین یا تعداد ردیف‌های تقاضا را کمتر کنید.")
        following = {}
        for x, px in current.items():
            for y, py in demand.items():
                following[x + y] = following.get(x + y, Fraction(0)) + px * py
        if len(following) > MAX_STATES:
            raise InputError("تعداد حالت‌های تقاضا زیاد است؛ ورودی را کوچک‌تر کنید.")
        current = following
    return dict(sorted(result.items()))


def quantile(pmf, target):
    cumulative = Fraction(0)
    for x, p in sorted(pmf.items()):
        cumulative += p
        if cumulative >= target:
            return x
    raise ArithmeticError("Probability mass does not reach the target.")


def service(pmf, r):
    return sum((p for x, p in pmf.items() if x <= r), Fraction(0))


def ceil_fraction(x):
    return -(-x.numerator // x.denominator)


def json_rows(pmf):
    result, cumulative = [], Fraction(0)
    for x, p in sorted(pmf.items()):
        cumulative += p
        result.append({"demand": float(x), "probability": float(p * 100),
                       "cumulative": float(cumulative * 100)})
    return result


def solve(data):
    if not isinstance(data, dict):
        raise InputError("ورودی معتبر نیست.")
    model = str(data.get("model", ""))
    if model not in ("1", "2", "3"):
        raise InputError("یکی از سه مسئله را انتخاب کنید.")
    demand = distribution(data.get("demand"), "تقاضا")
    # Countable goods use integer reorder points; divisible goods use continuous r.
    goods = data.get("goods", "countable")
    if goods not in ("countable", "divisible"):
        raise InputError("نوع کالا معتبر نیست.")
    if goods == "countable" and any(x.denominator != 1 for x in demand):
        raise InputError("برای تقاضای اعشاری، نوع کالا را «قابل تقسیم» انتخاب کنید.")
    if model == "1":
        periods = number(data.get("lead_time"), "زمان تأمین", integer=True, maximum=100)
        lead = {periods: Fraction(1)}
        pmf = lead_time_demand(demand, lead)
    elif model == "2":
        lead = distribution(data.get("lead"), "زمان تأمین", lead=True)
        pmf = lead_time_demand(demand, lead)
    else:
        pmf = demand

    average = mean(pmf)
    # Explicit policy: nonnegative safety stock. Do not round the expected demand.
    minimum_r = Fraction(ceil_fraction(average)) if goods == "countable" else average
    result = {"model": model, "mean": float(average), "distribution": json_rows(pmf),
              "countable": goods == "countable"}

    if model in ("1", "2"):
        target = number(data.get("service_level"), "سطح خدمت", positive=True, maximum=100) / 100
        raw_r = quantile(pmf, target)
        r = max(raw_r, minimum_r)
        result.update(target=float(target * 100), quantile=float(raw_r),
                      baseline_applied=r != raw_r, lead_mean=float(mean(lead)),
                      period_demand_mean=float(mean(demand)))
    else:
        annual = number(data.get("annual_demand"), "تقاضای سالانه", positive=True)
        quantity = number(data.get("order_quantity"), "مقدار هر سفارش", positive=True)
        shortage_cost = number(data.get("shortage_cost"), "هزینه کمبود هر واحد")
        holding_cost = number(data.get("holding_cost"), "هزینه نگهداری سالانه هر واحد")
        orders = annual / quantity  # A long-run average, not rounded to whole orders.
        # Convex piecewise-linear objective: its minimum is at the feasible lower
        # bound or a demand breakpoint. Integer goods have integer breakpoints.
        candidates = sorted({minimum_r} | {x for x in pmf if x >= minimum_r})
        scenarios = []
        for candidate in candidates:
            shortage = sum(((x - candidate) * p for x, p in pmf.items() if x > candidate), Fraction(0))
            holding = holding_cost * (candidate - average)
            missing = shortage_cost * orders * shortage
            scenarios.append({"r": candidate, "safety_stock": candidate - average,
                              "expected_shortage": shortage, "holding": holding,
                              "shortage_cost": missing, "total": holding + missing})
        best = min(scenarios, key=lambda s: (s["total"], s["r"]))
        r = best["r"]
        result.update(orders=float(orders), total_cost=float(best["total"]),
                      holding_cost=float(best["holding"]), shortage_cost=float(best["shortage_cost"]),
                      scenarios=[{**{k: float(v) for k, v in s.items()}, "best": s["total"] == best["total"]}
                                 for s in scenarios])
    attained = service(pmf, r)
    result.update(reorder_point=float(r), safety_stock=float(r - average),
                  service_level=float(attained * 100), risk=float((1 - attained) * 100))
    return result
