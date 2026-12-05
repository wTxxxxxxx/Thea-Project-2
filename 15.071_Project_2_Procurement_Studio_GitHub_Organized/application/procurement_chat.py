"""Interpret a procurement request and dispatch to the Studio's data tools."""

import math
import os
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

from procurement_forecast import office_forecasts
from procurement_history import historical_baseline
from procurement_llm_adapter import request_structured

INTENTS = ("history", "forecast", "source", "quote", "demand", "supplier_price", "clarify")
FIELDS = {
    "department": "string", "item": "string", "unit": "string", "year": "string",
    "months": "integer", "threshold_percent": "number", "unit_cost_cap": "number",
    "search_specs": "string", "unit_price": "number", "subscription_price": "number",
    "included_quantity": "integer", "demand_reduction": "number",
    "effective_date": "string",
}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {"intent": {"type": "string", "enum": list(INTENTS)},
                   **{field: {"type": [kind, "null"]} for field, kind in FIELDS.items()}},
    "required": ["intent", *FIELDS],
}
INSTRUCTIONS = """Route the user's procurement request. history means recorded spend or why it changed;
forecast means estimating future units; source means checking a price threshold and sourcing;
quote means a spot vs subscription what-if; demand means revising forecast demand by a percentage.
supplier_price means a supplier notice or what-if for a new per-unit price. Extract an
explicit new unit price and exact effective date (YYYY-MM-DD), including from follow-ups
when a supplier-price question is pending. Leave relative or unspecified dates null.
Return clarify when no action is clear. Extract only values in the latest message. Use null
for missing values. Translate department and item search terms into English, retaining
model numbers and product words. Use short searchable item terms. Search specs are
public product specs explicitly supplied in the message, without contacts or company financial details.
For an absolute price threshold return unit_cost_cap, not unit_price. For a subscription
quote distinguish the price per unit from the plan's fixed fee. Do not calculate, infer a
threshold, or treat an example as a quote. The execution code handles confirmed state."""


def offline_plan(message, *, price_pending=False):
    lower = message.lower()
    plan = dict.fromkeys(FIELDS)
    quarter = re.search(r"\b(?:three|3)\s*months?\b|\bquarter\b", lower)
    month = re.search(r"\b(?:one|1)\s*months?\b|\bjanuary\b", lower)
    other_months = re.search(r"(\d+)\s*(?:months?)", lower)
    plan["months"] = 3 if quarter else 1 if month else int(other_months[1]) if other_months else None

    for alias, name in (("library", "Library"),
                        ("parks", "Parks & Recreation"), ("police", "Police"),
                        ("fire-rescue", "Fire-Rescue"),
                        ("treasurer", "City Treasurer")):
        if alias in lower:
            plan["department"] = name
            break
    for aliases, name in (
        (("staples recycled",), "Staples Recycled Copy Paper"),
        (("recycled copy paper",), "Recycled Copy Paper"),
        (("copy paper",), "Copy Paper"),
        (("414a",), "414A"), (("toner",), "Toner"),
        (("cardstock",), "Cardstock"), (("gel pens",), "Gel Pens"),
    ):
        if any(alias in lower for alias in aliases):
            plan["item"] = name
            break
    if match := re.search(r"\b(KAR|PAK|BX|EA|DZ)\b", message, re.I):
        plan["unit"] = match[1].upper()
    if match := re.search(r"\b(20\d{2})\b", message):
        plan["year"] = match[1]
    pct = re.search(r"(\d+(?:\.\d+)?)\s*%", lower)
    dollar_values = [float(n) for n in re.findall(r"\$\s*(\d+(?:\.\d+)?)", lower)]
    effective = re.search(r"\b\d{4}-\d{2}-\d{2}\b", lower)
    if re.search(r"demand.*(?:lower|down|reduc|less)|reduce.*demand", lower):
        plan["intent"] = "demand"
        plan["demand_reduction"] = float(pct[1]) if pct else None
    elif re.search(r"alternative|substitut|threshold", lower):
        plan["intent"] = "source"
        plan["threshold_percent"] = float(pct[1]) if pct else None
        plan["unit_cost_cap"] = dollar_values[0] if dollar_values else None
        if match := re.search(r"specs\s*:\s*(.+)", message, re.I):
            plan["search_specs"] = match[1].strip()
    elif (re.search(r"supplier.*price|(?:new|revised) unit price", lower)
          or (price_pending and (effective or re.match(r"^\s*\$", lower)))):
        plan["intent"] = "supplier_price"
        explicit_price = re.search(r"(?:^\s*|\b(?:to|at|is)\s+|:\s*)\$\s*(\d+(?:\.\d+)?)", lower)
        plan["unit_price"] = float(explicit_price[1]) if explicit_price and len(dollar_values) == 1 else None
        plan["effective_date"] = effective[0] if effective else None
    elif "subscription" in lower:
        plan["intent"] = "quote"
        spot = re.search(r"\$\s*(\d+(?:\.\d+)?)\s*(?:per unit|each)", lower)
        sub = re.search(r"subscription[^$]{0,25}\$\s*(\d+(?:\.\d+)?)", lower)
        included = re.search(r"includes?\s*(\d+)", lower)
        plan["unit_price"] = float(spot[1]) if spot else None
        plan["subscription_price"] = float(sub[1]) if sub else None
        plan["included_quantity"] = int(included[1]) if included else None
    elif re.search(r"forecast|predict|estimate.*(?:buy|order)", lower):
        plan["intent"] = "forecast"
    elif re.search(r"spend|order value|why", lower):
        plan["intent"] = "history"
    else:
        plan["intent"] = "clarify"
    return plan


def reply(message, action, context, **extra):
    return {"reply": message, "action": action, "confirmed": context.copy(), **extra}


def select_item(plan, current):
    if not any(plan.get(key) for key in ("department", "item", "unit")):
        return current, []
    wanted = {key: plan[key] for key in ("department", "item", "unit") if plan.get(key)}
    if current:
        wanted.setdefault("department", current["department"])
        wanted.setdefault("item", current["item"])
    matches = [row for row in office_forecasts()
               if all(str(value).casefold() in str(row[key]).casefold() for key, value in wanted.items())]
    return (matches[0], []) if len(matches) == 1 else (None, matches[:5])


def evaluate_price_scenario(quote, demand, horizon, new_price, effective):
    """Price an unchanged quantity over a supported, single-price forecast window."""
    start, end = date(2026, 1, 1), date(2026, horizon + 1, 1)
    if start < effective < end:
        return None
    units = math.ceil(demand)
    current, subscription, included = quote
    old_total = Decimal(str(current)) * units
    scenario_price = new_price if effective <= start else current
    new_total = Decimal(str(scenario_price)) * units
    fee = Decimal(str(subscription)) if units <= included else None
    preferred = ("spot" if new_total < fee else "subscription" if new_total > fee else "tie") if fee is not None else None
    return {"units": units, "effective_date": str(effective),
            "applies_in_window": effective <= start,
            "old_spot_total": float(old_total), "new_spot_total": float(new_total),
            "delta": float(new_total - old_total), "subscription_total": float(fee) if fee is not None else None,
            "preferred": preferred}


def agent():
    context = {}
    item = None
    quote = None
    estimated_demand = None
    forecast_horizon = None
    pending_price = {}
    live = bool(os.environ.get("OPENAI_API_KEY"))

    def send(message):
        nonlocal item, quote, estimated_demand, forecast_horizon
        if live:
            plan = request_structured(os.environ.get("PROCUREMENT_MODEL", "gpt-4.1-mini"),
                                      {"message": message, "confirmed": context,
                                       "supplier_price_pending": bool(pending_price)}, instructions=INSTRUCTIONS,
                                      schema=SCHEMA, name="procurement_intent")
        else:
            plan = offline_plan(message, price_pending=bool(pending_price))
        intent = plan["intent"]
        if intent != "supplier_price":
            pending_price.clear()

        def answer(message, **extra):
            return reply(message, intent, context, **extra)

        if intent == "clarify":
            return answer("Ask about historical orders, forecast demand, set a sourcing threshold, or compare quotes.")

        if intent == "history" and not plan.get("item") and not item:
            annual = historical_baseline()
            year = plan.get("year") or "2025"
            dept = plan.get("department") or ""
            scope = annual["scopes"].get(dept)
            if not scope or year not in scope:
                return answer("Give a recorded department and a year between 2023 and 2025.")
            value = scope[year]
            return answer(f"{dept or 'Citywide'} {year} order value: ${value['cents'] / 100:,.2f} across {value['lines']:,} lines.")

        selected, choices = select_item(plan, item)
        if selected is None:
            matches = " / ".join(f"{row['department']} · {row['item'].strip(', ')} ({row['unit']})" for row in choices)
            if matches:
                return answer("Repeat your full request with a department from these matches: " + matches)
            return answer("Which department, product and order unit should I use?")
        if item != selected:
            item, quote, estimated_demand = selected, None, None
            forecast_horizon = None
            pending_price.clear()
            context.clear()
            context.update(department=item["department"], item=item["item"], unit=item["unit"], version=1)
        unit = item["unit"]
        label = item["item"].strip(", ")

        if intent == "history":
            year = plan.get("year") or "2025"
            prior_year = str(int(year) - 1)
            qty = item["order_quantities"].get(year)
            price = item["unit_costs"].get(year)
            prior_cost = item["unit_costs"].get(prior_year)
            prior_qty = item["order_quantities"].get(prior_year)
            if not (price and qty):
                return answer("This item lacks a usable quantity and cost in that year.")
            en = f"{label}, {year}: ordered {qty:g} {unit}; weighted order value per unit ${price:.2f}."
            if prior_cost and prior_qty:
                en += f" In {prior_year}: {prior_qty:g} {unit} at ${prior_cost:.2f} per unit. Both order volume and unit cost affect the total."
            return answer(en)

        if intent == "forecast":
            if plan.get("year") not in (None, "2026") or plan.get("months") not in (None, 1, 3):
                return answer("This dataset demo forecasts January or the first quarter of 2026 from December 2025.")
            estimate = item["results"][1 if plan.get("months") == 3 else 0]
            quantity, months, error = (estimate[key] for key in ("quantity", "horizon", "holdout_mae"))
            estimated_demand = quantity
            forecast_horizon = months
            return answer(f"{label}: forecast {quantity:g} {unit} for the first {months} month(s) of 2026. 2025 test MAE: {error:.2f} {unit}.",
                          forecast={"quantity": quantity, "horizon": months})

        if intent == "source":
            old, new = (item["unit_costs"].get(year) for year in ("2024", "2025"))
            threshold, cap = plan.get("threshold_percent"), plan.get("unit_cost_cap")
            if not new or (not old and cap is None):
                return answer("Comparable historical costs are unavailable for that threshold.")
            if threshold is None and cap is None:
                return answer("What percentage increase or dollar cost should trigger sourcing?")
            change = 100 * (new / old - 1) if old else None
            triggered = (threshold is not None and change is not None and change > 0 and change >= threshold
                         or cap is not None and new >= cap)
            history = f"${old:.2f} → ${new:.2f} ({change:+.2f}%)" if old else f"${new:.2f} (2025)"
            if not triggered:
                return answer(f"{history} per {unit}. The alert threshold was not reached.", triggered=False)
            specs = plan.get("search_specs")
            if not specs and label.startswith("Staples Recycled Copy Paper"):
                specs = "recycled copy paper letter 8.5 x 11 US suppliers"
            if not specs:
                return answer(f"{history} per {unit}. Alert triggered. What specs must an alternative meet?", triggered=True)
            search = "https://www.google.com/search?" + urlencode({"q": specs[:150]})
            return answer(f"{history} per {unit}. Alert triggered. I prepared a public search; compare equivalent packs and delivered prices.",
                          triggered=True, search_url=search)

        if intent == "supplier_price":
            if quote is None or forecast_horizon is None:
                return answer("Select a forecast window and provide the baseline supplier quotes first.")
            pending_price["active"] = True
            proposed_price = plan.get("unit_price")
            if proposed_price is not None and math.isfinite(proposed_price) and proposed_price > 0:
                pending_price["unit_price"] = proposed_price
            if requested_date := plan.get("effective_date"):
                try:
                    pending_price["effective_date"] = date.fromisoformat(requested_date)
                except ValueError:
                    pending_price.pop("effective_date", None)
            needed = [field for field in ("unit_price", "effective_date") if field not in pending_price]
            if needed:
                en = {"unit_price": "the new per-unit price", "effective_date": "the exact effective date (YYYY-MM-DD)"}
                return answer("I kept the existing quote. Please provide " + " and ".join(en[field] for field in needed) + ".", missing=needed)
            scenario = evaluate_price_scenario(quote, context.get("quantity", estimated_demand), forecast_horizon,
                                               pending_price["unit_price"], pending_price["effective_date"])
            pending_price.clear()
            if scenario is None:
                return answer("The price changes during the forecast window. I need separate order quantities before and after that date. The existing quote stays in place.")
            en = (f"Preview: at {scenario['units']} whole units, buying per unit changes from "
                  f"${scenario['old_spot_total']:,.2f} to ${scenario['new_spot_total']:,.2f}.")
            if scenario["subscription_total"] is not None:
                options = {"spot": "buy per unit", "subscription": "subscription",
                           "tie": "both cost the same"}
                option = options[scenario["preferred"]]
                en += f" Subscription: ${scenario['subscription_total']:,.2f}. Lowest cost: {option}."
            else:
                en += " Provide the subscription overage fee to compare plans."
            if not scenario["applies_in_window"]:
                en += " The new price begins after the forecast window."
            return reply(en + " The existing quote stays in place.",
                         "price_preview", context, scenario=scenario)

        if intent == "quote":
            values = [plan.get(key) for key in ("unit_price", "subscription_price", "included_quantity")]
            if any(value is None or not math.isfinite(value) or value <= 0 for value in values):
                return answer("Share a per-unit price, fixed subscription fee, and included units.")
            quote = values
            demand = context.get("quantity", estimated_demand)
            if demand is None:
                return answer("Which period should I forecast before comparing these quotes?")
            return compare(demand, preview=True)

        reduction = plan.get("demand_reduction")
        if reduction is None or not 0 <= reduction <= 100:
            return answer("What percentage should demand decrease by?")
        before = context.get("quantity", estimated_demand)
        if before is None:
            return answer("Which period should I forecast before changing demand?")
        revised = round(before * (1 - reduction / 100), 3)
        confirmation = re.match(r"^\s*(?:confirm\b)", message, re.I)
        if confirmation:
            context.update(quantity=revised, version=context["version"] + int(revised != before))
        if quote:
            return compare(revised, preview=not confirmation, previous_demand=before)
        return answer(f"{'Confirmed' if confirmation else 'Preview'} demand: {revised:g} {unit}.")

    def compare(demand, *, preview, previous_demand=None):
        per_unit, fee, included = quote
        units = math.ceil(demand)
        spot = units * per_unit
        unit = item["unit"]
        if units > included:
            en = f"Demand {demand:g} {unit}; order {units} whole units. Spot costs ${spot:,.2f}. I need the subscription overage fee to compare."
        else:
            option = "per unit" if spot < fee else "subscription" if fee < spot else "tie"
            en = f"Demand {demand:g} {unit}; order {units} whole units. Spot ${spot:,.2f}; subscription ${fee:,.2f}. Lowest cost: {option}."
            if previous_demand is not None:
                previous_units = math.ceil(previous_demand)
                if units < previous_units <= included:
                    previous_spot = previous_units * per_unit
                    en += (f" With the same item and quotes, buying {units} whole units instead of {previous_units} "
                           f"reduces the per-unit purchase total from ${previous_spot:,.2f} to ${spot:,.2f}. "
                           "The subscription fee stays fixed.")
        prefix = "Preview: " if preview else "Confirmed demand: "
        return reply(prefix + en,
                     "preview" if preview else "commit", context)

    return send
