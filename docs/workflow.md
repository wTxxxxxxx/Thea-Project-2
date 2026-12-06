# Exported workflow

[Download the exported workflow (PDF)](exported-workflow.pdf).

```mermaid
flowchart TD
    Z["Collect item, department and forecast period"] --> A["Forecast order quantity from purchase history"]
    A --> B["Compare supplier quotes for one item"]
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
    O["Buyer requests supplier prices or reviews"] --> P["Ask for missing product specifications"]
    P --> Q["Compare sourced listings for equivalent packs"]
    Q --> R["Retain budget and delivery requirements when quantity changes"]
    R --> S{"Different product?"}
    S -->|Yes| P
    S -->|Same product| Q
    B -.-> G["Planned: retain an annual budget across categories"]
    G -.-> H["Planned: assess a stockout using inventory and delivery data"]
    H -.-> I["Planned: verify inputs and preview the annual budget impact"]
```

The tested workflow compares supplied quotes for a single item. The dashed steps show planned capabilities that require additional data: a cross-category budget, inventory balances, and delivery schedules.

If a unit-cost alert is triggered, the assistant prepares a public search for alternatives. The buyer verifies equivalent specifications and delivered price before changing suppliers.

### Worked example

The order forecast uses historical data. The supplier quotes and demand cut are illustrative.

| Buyer asks | Assistant response | Saved plan |
|---|---|---|
| How much should we order in Q1? | Forecasts demand of 3 units. | Records the selected item as v1. |
| Which supplier offer costs less? | At 3 units, the subscription costs $200 and buying by the unit costs $240. | Remains at v1. |
| What if demand drops by 40%? | Previews demand of 1.8 units. Buying 2 whole units costs $160, compared with the $200 subscription. | Remains at v1. |
| Confirm the 40% cut and compare again. | Keeps the same item and quotes. Buying by the unit now costs $40 less than the subscription. | Saves demand of 1.8 units as v2. |
