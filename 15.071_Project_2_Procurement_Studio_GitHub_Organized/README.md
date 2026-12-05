# Procurement Studio

MIT 15.071 · Project 2

A local procurement assistant for analysts and engineers supporting a public purchasing team. It uses San Diego purchase orders to forecast order quantities, compare supplier quotes, and revise a purchasing plan after the buyer confirms a change.

## Application code

Start with the [web server](application/procurement_studio.py) and the [request router](application/procurement_chat.py). See the [source and fields for the bundled data](data/README.md).

## Exported workflow

[Workflow PDF](docs/exported-workflow.pdf) · [Editable diagram and worked example](docs/workflow.md)

## System architecture

The browser sends requests to a Python server. The router extracts the buyer’s intent. Python calculates forecasts and costs, displays previews, and updates the confirmed plan when the buyer approves a change. [Architecture PDF](docs/system-architecture.pdf)

## Setup instructions

Use Python 3.10 or later. Run this command from the repository root and open the address it prints. The offline demo runs with the standard library and the bundled data.

```sh
python3 -B application/procurement_studio.py
```

Set `OPENAI_API_KEY` in the launch environment for optional model-assisted routing. [Quick-start PDF](docs/setup-instructions.pdf)

## Usage

Try this sequence in a new chat. If prompted, choose a department from the results.

1. “Forecast Staples Recycled Copy Paper (KAR) for the first quarter of 2026.”
2. “Which costs less at $80 per unit or a subscription of $200 that includes 3 units?”
3. “What if demand is reduced by 40%? Compare again.”
4. “Confirm a 40% demand reduction and compare again.”

[Usage guide](docs/usage.pdf) · [Offline test results and reproduction steps](evaluation/README.md)
