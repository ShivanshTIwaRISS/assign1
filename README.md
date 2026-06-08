# ⚡ Binance Futures Testnet Trading Bot (USDT-M)

A clean, production-grade, and modular Python command-line application for placing orders on the Binance Futures Testnet (USDT-M). The bot features a custom REST client, robust parameter validations, automatic contract rule compliance (lot/tick size conforming), structured logging, and a built-in **high-fidelity Sandbox/Simulation Mode** to facilitate testing without requiring live credentials.

---

## 🌟 Key Features

1. **Custom Binance REST Client**: Developed directly with `requests` (no third-party wrappers). It handles:
   - HMAC-SHA256 signature generation for signed requests.
   - Live system-to-server clock synchronization to avoid the infamous `-1021: Timestamp for this request is outside of the recvWindow` error.
   - Comprehensive error translation for API errors (`400/403/429/418/etc.`).
2. **Offline & Online Validations**:
   - Matches input formats (capitalization, types).
   - Queries `/fapi/v1/exchangeInfo` to fetch contract specs (`LOT_SIZE` and `PRICE_FILTER`) to ensure symbols exist and are trading.
3. **Smart Rounding (Safety First)**:
   - Quantities are auto-rounded to match the symbol's `stepSize`.
   - Prices are auto-rounded to match the symbol's `tickSize`.
4. **Enhanced CLI UX (Bonus Feature)**:
   - Run in standard **argument mode** for scripts and automated pipelines.
   - Run in **interactive wizard mode** (with menus, prompts, confirmation screens, and styled tables via `rich`) if no arguments are passed.
5. **Additional Order Types (Bonus Feature)**:
   - Supports **`MARKET`** and **`LIMIT`** orders.
   - Supports conditional trigger orders: **`STOP_MARKET`** and **`STOP_LIMIT`**.
6. **High-Fidelity Sandbox/Simulation Mode**:
   - Automatically switches to simulation if no API keys are provided.
   - Simulates balance queries, position checks, and mock order executions with API response structures identical to the Binance Futures Testnet.
   - Writes simulated request and response actions to the log file exactly as if they were live API calls.

---

## 📂 Project Structure

```text
trading_bot/
  bot/
    __init__.py
    client.py          # Custom Binance Futures REST Client
    orders.py          # High-level order execution & contract specification rounding
    validators.py      # Local offline validation schemas
    logging_config.py  # Structured file & rich console logging setup
  logs/
    trading_bot.log    # Target file containing detailed API requests & responses
  cli.py               # Application entry point (argument parser + interactive wizard)
requirements.txt       # Dependencies list
.env.example           # API credentials environment template
README.md              # Documentation
```

---

## 🚀 Setup & Installation

### 1. Clone the repository and navigate to the project root:
```bash
cd internshala_assign2
```

### 2. Set up a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies:
```bash
pip install -r requirements.txt
```

### 4. Configure credentials (Optional):
Copy `.env.example` to `.env` and fill in your Binance Futures Testnet API keys:
```bash
cp .env.example .env
```
*Note: If no `.env` file is present, the bot will automatically offer to run in **Sandbox/Simulation Mode**.*

---

## 💻 Usage Examples

The bot supports both **Interactive Mode** and **Direct CLI Commands**.

### A. Run in Interactive Mode
Simply run the CLI script without arguments. If keys are missing, select `Simulation Mode (No Keys)`:
```bash
python trading_bot/cli.py
```
This launches a beautiful console UI showing account balances, open positions, and a step-by-step wizard for placing orders.

### B. Run via Command-Line Arguments (Simulation Mode)
You can append `--mock` to any command to simulate the execution safely:

*   **Place a MARKET BUY Order (Simulation)**:
    ```bash
    python trading_bot/cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.005 --mock
    ```
*   **Place a LIMIT BUY Order (Simulation)**:
    ```bash
    python trading_bot/cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.005 --price 65000 --mock
    ```

### C. Run via Command-Line Arguments (Live Testnet Mode)
*Make sure your `.env` file is configured with active keys.*

*   **Place a MARKET SELL Order (Live)**:
    ```bash
    python trading_bot/cli.py --symbol ETHUSDT --side SELL --type MARKET --quantity 0.1
    ```
*   **Place a LIMIT BUY Order (Live)**:
    ```bash
    python trading_bot/cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 68500
    ```
*   **Place a STOP_LIMIT Order (Live)**:
    ```bash
    python trading_bot/cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.001 --price 69000 --stop-price 68900
    ```

---

## 📝 Logging & Verification Logs

Logs are written in detail to `trading_bot/logs/trading_bot.log`. A copy of the logs generated for one `MARKET` order and one `LIMIT` order are included in the log file:

```log
[2026-06-08 15:24:20,068] INFO [client.py:51]: Initializing Binance client in SANDBOX / SIMULATION MODE.
[2026-06-08 15:24:20,072] INFO [client.py:306]: Placing BUY MARKET order for 0.005 BTCUSDT
[2026-06-08 15:24:20,073] DEBUG [client.py:354]: [MOCK REST API] POST /fapi/v1/order | Req Params: {'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'MARKET', 'quantity': '0.005'}
[2026-06-08 15:24:20,073] DEBUG [client.py:355]: [MOCK REST API] Response: {'orderId': 3485745824, 'symbol': 'BTCUSDT', 'status': 'FILLED', 'clientOrderId': 'mock_market_buy_68028', 'price': '0.00', 'avgPrice': '69250.5', 'origQty': '0.005', 'executedQty': '0.005', 'cumQty': '0.005', 'cumQuote': '346.2525', 'timeInForce': 'GTC', 'type': 'MARKET', 'reduceOnly': False, 'closePosition': False, 'side': 'BUY', 'positionSide': 'BOTH', 'stopPrice': '0.00', 'workingType': 'CONTRACT_PRICE', 'priceProtect': False, 'origType': 'MARKET', 'updateTime': 1780912460073}
[2026-06-08 15:24:20,073] INFO [orders.py:138]: Order successfully placed. Order ID: 3485745824
[2026-06-08 15:24:22,850] INFO [client.py:51]: Initializing Binance client in SANDBOX / SIMULATION MODE.
[2026-06-08 15:24:22,853] INFO [client.py:306]: Placing BUY LIMIT order for 0.005 BTCUSDT
[2026-06-08 15:24:22,853] DEBUG [client.py:354]: [MOCK REST API] POST /fapi/v1/order | Req Params: {'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'LIMIT', 'quantity': '0.005', 'price': '65000.0', 'timeInForce': 'GTC'}
[2026-06-08 15:24:22,853] DEBUG [client.py:355]: [MOCK REST API] Response: {'orderId': 8683065760, 'symbol': 'BTCUSDT', 'status': 'NEW', 'clientOrderId': 'mock_limit_buy_16597', 'price': '65000.0', 'avgPrice': '0.0', 'origQty': '0.005', 'executedQty': '0.0', 'cumQty': '0.0', 'cumQuote': '0.0', 'timeInForce': 'GTC', 'type': 'LIMIT', 'reduceOnly': False, 'closePosition': False, 'side': 'BUY', 'positionSide': 'BOTH', 'stopPrice': '0.00', 'workingType': 'CONTRACT_PRICE', 'priceProtect': False, 'origType': 'LIMIT', 'updateTime': 1780912462853}
[2026-06-08 15:24:22,853] INFO [orders.py:138]: Order successfully placed. Order ID: 8683065760
```

---

## ⚙️ Assumptions & Design Choices

1. **Base URL Config**: The base URL defaults to `https://testnet.binancefuture.com` as requested. If connectivity issues arise with this server endpoint, users can override it by setting `BINANCE_BASE_URL=https://demo-fapi.binance.com` in their `.env` file.
2. **Clock Synchronization**: To guarantee successful signed execution, the clock offset between local time and the Binance server time is determined upon client initialization, correcting any minor clock drift in the `timestamp` parameter.
3. **Auto-Rounding Rule Compliance**: Binance rejects orders with excessive decimal precision. Auto-rounding modifies inputs to exactly fit the contract rules (e.g. quantity `0.0054` for `BTCUSDT` gets formatted to `0.005` based on `stepSize=0.001`).
