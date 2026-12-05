# Procurement Studio

**MIT 15.071 · Project 2** · A decision-support prototype for public-sector procurement managers. It uses citywide San Diego purchase orders to look up historical spending, forecast order quantities, and revise buying plans as requirements change.

[Agent Workflow](#agent-workflow) · [Setup instructions](#setup-instructions) · [Usage](#usage)

## Application code

Start with [`procurement_studio.py`](procurement_studio.py), the local web server, and [`procurement_chat.py`](procurement_chat.py), the conversation and decision workflow.

## Setup instructions

[Buyer quick-start guide (PDF)](docs/15.071_Project2_Procurement_Studio_Setup_Instructions.pdf). The local launch steps below are for the person running the prototype.

Use Python 3.10+ and a browser. The standard library and [bundled data snapshot](data/README.md) are sufficient for the offline demo.

```sh
python3 -B procurement_studio.py
```

Open the local address printed by the server. The home page is the chat. `/history` shows order and forecast details. `/benchmark` opens the original stapler tests. To use model-based routing, set `OPENAI_API_KEY` in the launch environment. `PROCUREMENT_MODEL` overrides the default model, `gpt-4.1-mini`. Live mode sends the current message and confirmed context to the model API. Use public example data for live evaluation.

## System architecture

[Download the system architecture PDF](docs/15.071_Project2_Procurement_Studio_System_Architecture.pdf).

[The router](procurement_chat.py) uses a schema-constrained LLM when configured and a deterministic parser otherwise. [History](procurement_history.py) and [forecasting](procurement_forecast.py) use recorded order lines. Python handles thresholds, whole-unit purchasing, and quote arithmetic.

## Agent Workflow

[Download the exported workflow PDF](docs/15.071_Project2_Procurement_Studio_Exported_Workflow.pdf).

```mermaid
flowchart TD
    A["Forecast order quantity from purchase history"] --> B["Compare supplier quotes for one item"]
    B --> C["Buyer proposes a demand change"]
    C --> D["Preview costs using the same item and quotes"]
    D --> E{"Does the buyer confirm?"}
    E -->|Revise| C
    E -->|Confirm| F["Save revised demand and explain the cost change"]
    B --> J["Buyer supplies a supplier price notice"]
    J --> K{"New unit price and exact effective date available?"}
    K -->|Missing| L["Ask for the missing quote terms"]
    L --> K
    K -->|Available| M["Preview against the baseline quote for the forecast period"]
    M --> N["Show the cost impact; keep the saved quote"]
    B -.-> G["Planned: retain an annual budget across categories"]
    G -.-> H["Planned: assess a stockout using inventory and delivery data"]
    H -.-> I["Planned: verify inputs and preview the annual budget impact"]
```

**Solid lines** show the tested prototype. **Dashed lines** show planned extensions.

If a unit-cost alert is triggered, the assistant prepares a public search for alternatives. The buyer verifies equivalent specifications and delivered price before changing suppliers.

### Worked example

The order forecast uses historical data. The supplier quotes and demand cut are illustrative.

| Buyer asks | Assistant response | Saved plan |
|---|---|---|
| How much should we order in Q1? | Forecasts demand of 3 units. | Records the selected item as v1. |
| Which supplier offer costs less? | At 3 units, the subscription costs $200 and buying by the unit costs $240. | Remains at v1. |
| What if demand drops by 40%? | Previews demand of 1.8 units. Buying 2 whole units costs $160, compared with the $200 subscription. | Remains at v1. |
| Confirm the 40% cut and compare again. | Keeps the same item and quotes. Buying by the unit now costs $40 less than the subscription. | Saves demand of 1.8 units as v2. |

## Usage

[Download the buyer usage guide (PDF)](docs/15.071_Project2_Procurement_Studio_Usage.pdf).

Enter `Forecast Staples Recycled Copy Paper (KAR) for the first quarter of 2026.` If the assistant lists several matches, repeat the request with a department from the list. The forecast and recommendation depend on the selected department.

1. `Which costs less at $80 per unit or a subscription of $200 that includes 3 units?`
2. `What if demand is reduced by 40%? Compare again.`
3. `Confirm a 40% demand reduction and compare again.`

For a sourcing check, enter `Find alternatives if average unit cost rises by 4%.` The assistant offers a public search link if the threshold is reached.

For a supplier-price preview, start with the forecast and original quotes, then enter `The supplier says the price will go up next quarter. What should we do?` Follow with `The new unit price is $100.` and `2026-01-01`. The three-unit scenario compares a $300 per-unit purchase total with the $240 baseline and $200 subscription. The original quote stays in place.

## Evaluation and limits

Run `python3 -B procurement_evaluation.py --mode offline`. The [recorded run](evaluation/offline_results.json) passed 13 checks. The [evaluation notes](evaluation/README.md) show failure cases, forecast backtests, design references, and the command for model-based testing. Live LLM evaluation is pending. A buyer checks specifications, pack size, delivered cost, and supplier eligibility before approving a purchase.
