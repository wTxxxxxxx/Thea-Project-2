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

To enable GPT, run `python3 -B application/procurement_studio.py --prompt-api-key`. Enter your OpenAI API key at the hidden Terminal prompt. The key is held only while the server runs. GPT uses recent turns and the current plan to interpret requests and ask clarifying questions. Python calculates prices and applies explicit confirmations. Use public example data. [Quick-start PDF](docs/setup-instructions.pdf)

## Usage

Open **Assistant** to try either workflow. **Order history** shows source data, and **Benchmark** replays the stapler cases.

- **Revise a plan.** Ask “Forecast Staples Recycled Copy Paper (KAR) for the first quarter of 2026.” Reply “Library” when asked. Compare $80 per unit with a $200 subscription that includes 3 units. Ask “What if demand is reduced by 40%?” and then “Yes, confirm that.”
- **Check a market budget.** Send **Try a market lookup**, then “10 cartons”, “Our budget is $800”, and “Same paper, 3 more.” The assistant retains the budget. If you switch products, it checks the new product and leaves the confirmed plan separate.

Add `--web-search` to the GPT launch command for optional on-demand market lookup. Send only public product specifications. All 26 offline checks passed. Live model-assisted routing and web search remain unverified.

[Usage guide](docs/usage.pdf) · [Offline test results and reproduction steps](evaluation/README.md)
