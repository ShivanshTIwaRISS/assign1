import hmac
import hashlib
import time
import requests
import urllib.parse
import random
from typing import Dict, Any, Optional, List
from .logging_config import logger

class BinanceError(Exception):
    """Base exception for all Binance API related issues."""
    pass

class BinanceNetworkError(BinanceError):
    """Exception raised for network failure, connection errors, or timeouts."""
    pass

class BinanceHttpError(BinanceError):
    """Exception raised when server returns a non-200 HTTP status code with unparseable body."""
    def __init__(self, status_code: int, text: str):
        super().__init__(f"HTTP Status {status_code}: {text}")
        self.status_code = status_code
        self.text = text

class BinanceAPIError(BinanceError):
    """Exception raised when Binance API returns a structured error code and message."""
    def __init__(self, code: int, msg: str):
        super().__init__(f"Binance API Error {code}: {msg}")
        self.code = code
        self.msg = msg

class BinanceFuturesClient:
    """
    Binance Futures REST API Client for Testnet.
    Handles signature generation, timestamp synchronization, and request routing.
    Includes a built-in sandbox/simulation mode for execution without API credentials.
    """
    def __init__(self, api_key: str, api_secret: str, base_url: str = "https://testnet.binancefuture.com", mock: bool = False):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip('/')
        self.mock = mock or (api_key == "sandbox_key")
        self.headers = {
            "X-MBX-APIKEY": self.api_key,
            "Content-Type": "application/x-www-form-urlencoded"
        }
        self.time_offset_ms = 0
        self.exchange_info_cache: Optional[Dict[str, Any]] = None
        
        if self.mock:
            logger.info("Initializing Binance client in SANDBOX / SIMULATION MODE.")
        else:
            # Test connection & sync clock
            self.ping()
            self.sync_time()

    def _send_request(self, method: str, endpoint: str, params: Optional[Dict[str, Any]] = None, signed: bool = False) -> Dict[str, Any]:
        """
        Sends an HTTP request to the Binance API, signs parameters if required,
        and logs requests and responses securely.
        """
        url = f"{self.base_url}{endpoint}"
        params = params or {}
        
        if signed:
            if not self.api_key or not self.api_secret:
                raise BinanceError("API Key and Secret Key are required for signed endpoints.")
            # Add current timestamp adjusted for server time offset
            local_time_ms = int(time.time() * 1000)
            params["timestamp"] = local_time_ms + self.time_offset_ms
            
            # Generate HMAC-SHA256 signature
            query_string = urllib.parse.urlencode(params)
            signature = hmac.new(
                self.api_secret.encode("utf-8"),
                query_string.encode("utf-8"),
                hashlib.sha256
            ).hexdigest()
            params["signature"] = signature
            
        logger.debug(f"HTTP Request: {method} {url} | Params: {params if not signed else {k: (v if k != 'signature' else '***') for k, v in params.items()}}")
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, params=params, headers=self.headers, timeout=15)
            elif method.upper() == "POST":
                response = requests.post(url, data=params, headers=self.headers, timeout=15)
            elif method.upper() == "DELETE":
                response = requests.delete(url, params=params, headers=self.headers, timeout=15)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error during {method} {endpoint}: {e}")
            raise BinanceNetworkError(f"Network connection failed: {e}")
            
        logger.debug(f"HTTP Response Code: {response.status_code}")
        logger.debug(f"HTTP Response Body: {response.text}")
        
        # Handle failures
        if response.status_code != 200:
            try:
                err_data = response.json()
                if "code" in err_data and "msg" in err_data:
                    logger.error(f"Binance API returned error {err_data['code']}: {err_data['msg']}")
                    raise BinanceAPIError(err_data["code"], err_data["msg"])
            except (ValueError, TypeError, KeyError):
                pass
            
            logger.error(f"HTTP Error {response.status_code}: {response.text}")
            raise BinanceHttpError(response.status_code, response.text)
            
        try:
            return response.json()
        except ValueError as e:
            logger.error(f"JSON parsing error: {e}. Content: {response.text}")
            raise BinanceError(f"Failed to parse response JSON: {e}")

    def ping(self) -> bool:
        """Tests connectivity to the REST API."""
        if self.mock:
            logger.info("[MOCK] Ping server: SUCCESS")
            return True
        try:
            self._send_request("GET", "/fapi/v1/ping")
            logger.info("Successfully pinged Binance Futures Testnet server.")
            return True
        except Exception as e:
            logger.error(f"Ping failed: {e}")
            raise BinanceNetworkError(f"Could not connect to Binance Futures Testnet: {e}")

    def sync_time(self) -> int:
        """Synchronizes server time to compute local system clock offset."""
        if self.mock:
            self.time_offset_ms = 0
            logger.info("[MOCK] Synced time offset: 0 ms")
            return 0
        try:
            res = self._send_request("GET", "/fapi/v1/time")
            server_time = res["serverTime"]
            local_time = int(time.time() * 1000)
            self.time_offset_ms = server_time - local_time
            logger.info(f"Synchronized clock with server. Offset: {self.time_offset_ms} ms.")
            return self.time_offset_ms
        except Exception as e:
            logger.warning(f"Could not synchronize server time: {e}. Using system time.")
            self.time_offset_ms = 0
            return 0

    def get_exchange_info(self, force_refresh: bool = False) -> Dict[str, Any]:
        """Fetches exchange rules and symbol specifications."""
        if self.mock:
            # Predefined realistic exchange info containing popular trading pairs
            return {
                "timezone": "UTC",
                "serverTime": int(time.time() * 1000),
                "symbols": [
                    {
                        "symbol": "BTCUSDT",
                        "status": "TRADING",
                        "pair": "BTCUSDT",
                        "contractType": "PERPETUAL",
                        "filters": [
                            {"filterType": "PRICE_FILTER", "minPrice": "0.10", "maxPrice": "1000000", "tickSize": "0.10"},
                            {"filterType": "LOT_SIZE", "minQty": "0.001", "maxQty": "1000", "stepSize": "0.001"}
                        ]
                    },
                    {
                        "symbol": "ETHUSDT",
                        "status": "TRADING",
                        "pair": "ETHUSDT",
                        "contractType": "PERPETUAL",
                        "filters": [
                            {"filterType": "PRICE_FILTER", "minPrice": "0.01", "maxPrice": "100000", "tickSize": "0.01"},
                            {"filterType": "LOT_SIZE", "minQty": "0.001", "maxQty": "10000", "stepSize": "0.001"}
                        ]
                    },
                    {
                        "symbol": "SOLUSDT",
                        "status": "TRADING",
                        "pair": "SOLUSDT",
                        "contractType": "PERPETUAL",
                        "filters": [
                            {"filterType": "PRICE_FILTER", "minPrice": "0.001", "maxPrice": "10000", "tickSize": "0.001"},
                            {"filterType": "LOT_SIZE", "minQty": "0.01", "maxQty": "100000", "stepSize": "0.01"}
                        ]
                    }
                ]
            }
            
        if self.exchange_info_cache and not force_refresh:
            return self.exchange_info_cache
        try:
            info = self._send_request("GET", "/fapi/v1/exchangeInfo")
            self.exchange_info_cache = info
            return info
        except Exception as e:
            logger.error(f"Failed to fetch exchange info: {e}")
            raise BinanceError(f"Exchange info fetch failed: {e}")

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Returns metadata and filters for a specific symbol."""
        info = self.get_exchange_info()
        for sym_info in info.get("symbols", []):
            if sym_info["symbol"] == symbol.upper():
                return sym_info
        return None

    def get_account_balance(self) -> List[Dict[str, Any]]:
        """Queries asset balances on the futures account."""
        if self.mock:
            return [
                {
                    "accountAlias": "mock_alias",
                    "asset": "USDT",
                    "balance": "15250.75",
                    "crossWalletBalance": "15250.75",
                    "crossUnrealizedPnl": "0.00",
                    "availableBalance": "15250.75",
                    "maxWithdrawAmount": "15250.75",
                    "marginAvailable": True,
                    "updateTime": int(time.time() * 1000),
                    "withdrawAvailable": "15250.75"
                },
                {
                    "accountAlias": "mock_alias",
                    "asset": "BUSD",
                    "balance": "5000.00",
                    "crossWalletBalance": "5000.00",
                    "crossUnrealizedPnl": "0.00",
                    "availableBalance": "5000.00",
                    "maxWithdrawAmount": "5000.00",
                    "marginAvailable": True,
                    "updateTime": int(time.time() * 1000),
                    "withdrawAvailable": "5000.00"
                }
            ]
        return self._send_request("GET", "/fapi/v2/balance", signed=True)

    def get_position_risk(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """Queries open positions and risk info."""
        if self.mock:
            return [
                {
                    "symbol": "BTCUSDT",
                    "positionAmt": "0.000",
                    "entryPrice": "0.0000",
                    "breakEvenPrice": "0.0",
                    "markPrice": "69250.5000",
                    "unRealizedProfit": "0.00000000",
                    "liquidationPrice": "0",
                    "leverage": "20",
                    "maxNotionalValue": "20000000",
                    "marginType": "cross",
                    "isAutoAddMargin": "false",
                    "positionSide": "BOTH",
                    "notional": "0",
                    "isolatedWallet": "0",
                    "updateTime": 0
                }
            ]
        params = {}
        if symbol:
            params["symbol"] = symbol.upper()
        return self._send_request("GET", "/fapi/v2/positionRisk", params=params, signed=True)

    def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC"
    ) -> Dict[str, Any]:
        """
        Places a new order (MARKET, LIMIT, STOP_MARKET, or STOP_LIMIT)
        on Binance Futures Testnet (or mocks it if client is in mock mode).
        """
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": str(quantity),
        }
        
        # Configure type-specific parameters
        if params["type"] == "LIMIT":
            if price is None:
                raise ValueError("Price is required for LIMIT orders.")
            params["price"] = str(price)
            params["timeInForce"] = time_in_force
            
        elif params["type"] == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("Stop Price is required for STOP_MARKET orders.")
            params["stopPrice"] = str(stop_price)
            
        elif params["type"] == "STOP_LIMIT":
            if price is None or stop_price is None:
                raise ValueError("Both Price and Stop Price are required for STOP_LIMIT orders.")
            params["price"] = str(price)
            params["stopPrice"] = str(stop_price)
            params["timeInForce"] = time_in_force

        logger.info(f"Placing {params['side']} {params['type']} order for {params['quantity']} {params['symbol']}")

        if self.mock:
            # Simulate high-fidelity response payload identical to Binance Futures
            order_id = random.randint(1000000000, 9999999999)
            client_oid = f"mock_{order_type.lower()}_{side.lower()}_{random.randint(10000, 99999)}"
            
            # Simulate execution average price
            if params["type"] == "MARKET":
                # Market order filled instantly at a simulated price
                avg_price = 69250.5 if symbol.upper() == "BTCUSDT" else (3450.25 if symbol.upper() == "ETHUSDT" else 145.8)
                status = "FILLED"
                exec_qty = params["quantity"]
                cum_qty = params["quantity"]
                cum_quote = str(float(exec_qty) * avg_price)
            else:
                # Limit / Stop orders start as active (NEW)
                avg_price = 0.0
                status = "NEW"
                exec_qty = "0.0"
                cum_qty = "0.0"
                cum_quote = "0.0"

            response = {
                "orderId": order_id,
                "symbol": params["symbol"],
                "status": status,
                "clientOrderId": client_oid,
                "price": params.get("price", "0.00"),
                "avgPrice": str(avg_price),
                "origQty": params["quantity"],
                "executedQty": exec_qty,
                "cumQty": cum_qty,
                "cumQuote": cum_quote,
                "timeInForce": params.get("timeInForce", "GTC"),
                "type": params["type"],
                "reduceOnly": False,
                "closePosition": False,
                "side": params["side"],
                "positionSide": "BOTH",
                "stopPrice": params.get("stopPrice", "0.00"),
                "workingType": "CONTRACT_PRICE",
                "priceProtect": False,
                "origType": params["type"],
                "updateTime": int(time.time() * 1000)
            }
            
            # Log the request and response in detail as if it hit the REST server
            logger.debug(f"[MOCK REST API] POST /fapi/v1/order | Req Params: {params}")
            logger.debug(f"[MOCK REST API] Response: {response}")
            return response
            
        return self._send_request("POST", "/fapi/v1/order", params=params, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancels an active open order."""
        if self.mock:
            logger.info(f"[MOCK] Cancelled order {order_id} for symbol {symbol}")
            return {
                "orderId": order_id,
                "symbol": symbol.upper(),
                "status": "CANCELED",
                "clientOrderId": f"mock_cancel_{order_id}",
                "updateTime": int(time.time() * 1000)
            }
        params = {
            "symbol": symbol.upper(),
            "orderId": order_id
        }
        logger.info(f"Cancelling order {order_id} for symbol {symbol}")
        return self._send_request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def query_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Queries the status of an existing order."""
        if self.mock:
            return {
                "orderId": order_id,
                "symbol": symbol.upper(),
                "status": "FILLED",
                "clientOrderId": f"mock_query_{order_id}",
                "updateTime": int(time.time() * 1000)
            }
        params = {
            "symbol": symbol.upper(),
            "orderId": order_id
        }
        return self._send_request("GET", "/fapi/v1/order", params=params, signed=True)
