# NEXUS FIN06 — Financial Network Intelligence & Simulation Platform

NEXUS is a web-based financial network intelligence demonstration for **cross-bank mule-network detection**. It turns synthetic transaction records into directed network views, explainable risk indicators and an investigator-led case workflow.

This rebuild includes a complete responsive interface across every workspace page, backed by the existing FastAPI and SQLite application.

## Product modules

- **Overview** — command-centre dashboard, transaction activity profile, severity distribution, priority queue and engine shortcuts.
- **Investigations** — filter risk signals, inspect supporting context, update signal status and create cases.
- **Network Explorer / TraceWeave** — directed account graph, entity selection, counterparty context and multi-hop fund journey tracing.
- **Transactions** — searchable synthetic transaction ledger.
- **Accounts & Entities** — searchable account and institution directory.
- **Case Management** — case register and investigator status progression.
- **Detection Engines** — TraceWeave, MerchantShield and Graph Twin architecture and purpose.
- **Graph Twin** — generate controlled layering, fan-out, convergence and merchant scenarios, then run detection.
- **Analytics** — graph structure, transfer totals, average ticket and connected-account ranking.

## Visual system

The interface uses a hybrid light/dark financial-product identity: warm cream and off-white workspaces, deep navy command surfaces, blue intelligence accents and restrained green signals. Each page has its own structured banner, modular content layout, asymmetric columns, layered geometry and responsive behaviour. The UI is built with plain HTML, CSS and JavaScript; no frontend build step is required.

## Technology

- Frontend: HTML5, CSS3 and vanilla JavaScript
- Backend: Python 3.10+, FastAPI and Uvicorn
- Graph analytics: NetworkX
- Data: SQLite
- API: REST endpoints under `/api`

## Run locally on Windows

1. Install Python 3.10 or newer.
2. Extract the ZIP and open the `nexus_fin06` folder in VS Code.
3. Open the VS Code terminal and run:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

4. Open **http://127.0.0.1:8000** in your browser.

If PowerShell blocks environment activation, run this once in the same terminal and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Deploy on Render

1. Push the contents of the `nexus_fin06` folder to a GitHub repository.
2. Create a Render Web Service from that repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. For persistent SQLite storage, attach a persistent disk mounted at `/var/data` and set `NEXUS_DATA_DIR=/var/data`.

## Important data and product boundaries

- All seeded accounts, institutions, transfers, alerts and generated scenarios are synthetic.
- The application does not connect to bank systems or access real customer data.
- Detection outputs are explainable heuristic indicators, not validated regulatory controls or a trained production AML model.
- A high transaction volume alone is not treated as proof of suspicious merchant behaviour.
- NEXUS supports investigator decisions; it does not automatically accuse, block or freeze accounts.
- Real deployment would require participating institutions, lawful data-sharing agreements, security and privacy controls, independent model validation and operational governance.

## Verification

Run the included smoke tests with:

```powershell
py -m pytest -q
```
