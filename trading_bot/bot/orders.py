from typing import Dict, Any, Optional, Tuple
from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError, BinanceHttpError
from .validators import validate_order_inputs, validate_positive_float
from .logging_config import logger

def get_precision_from_step(step_size: float) -> int:
    """Extracts decimal precision from a step size or tick size (e.g. 0.001 -> 3, 1 -> 0)."""
    step_str = f"{step_size:.8f}".rstrip('0')
    if '.' not in step_str:
        return 0
    return len(step_str.split('.')[1])

def round_step(value: float, step: float) -> float:
    """Rounds a value to the nearest step size to conform to exchange rules."""
    precision = get_precision_from_step(step)
    factor = round(1.0 / step, 8)
    rounded = round(value * factor) / factor
    return float(f"{rounded:.{precision}f}")

def execute_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
    time_in_force: str = "GTC",
    auto_round: bool = True
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """
    Executes a market, limit, stop-market, or stop-limit order after
    performing offline validations and conforming the prices and quantities
    to the live exchange filters (LOT_SIZE, PRICE_FILTER).
    
    Returns:
        (success: bool, order_details: dict, error_message: str)
    """
    try:
        # 1. Local basic validation
        v_symbol, v_side, v_type, v_qty, v_price, v_stop_price = validate_order_inputs(
            symbol, side, order_type, quantity, price, stop_price
        )
        
        # 2. Dynamic validation & formatting against exchangeInfo
        symbol_info = client.get_symbol_info(v_symbol)
        if not symbol_info:
            err_msg = f"Symbol '{v_symbol}' was not found on Binance Futures Testnet."
            logger.error(err_msg)
            return False, {}, err_msg

        if symbol_info.get("status") != "TRADING":
            err_msg = f"Symbol '{v_symbol}' is currently not trading. Status: {symbol_info.get('status')}"
            logger.error(err_msg)
            return False, {}, err_msg

        # Extract filters
        filters = symbol_info.get("filters", [])
        tick_size = None
        step_size = None
        min_qty = None
        max_qty = None
        min_price = None
        max_price = None

        for filt in filters:
            f_type = filt.get("filterType")
            if f_type == "LOT_SIZE":
                step_size = float(filt["stepSize"])
                min_qty = float(filt["minQty"])
                max_qty = float(filt["maxQty"])
            elif f_type == "PRICE_FILTER":
                tick_size = float(filt["tickSize"])
                min_price = float(filt["minPrice"])
                max_price = float(filt["maxPrice"])

        # Conforming Quantity
        if step_size is not None:
            if auto_round:
                old_qty = v_qty
                v_qty = round_step(v_qty, step_size)
                if old_qty != v_qty:
                    logger.info(f"Auto-rounded quantity for {v_symbol} from {old_qty} to {v_qty} based on stepSize {step_size}")
            
            if min_qty is not None and v_qty < min_qty:
                err_msg = f"Quantity {v_qty} is less than the minimum lot size ({min_qty}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg
            if max_qty is not None and v_qty > max_qty:
                err_msg = f"Quantity {v_qty} exceeds the maximum lot size ({max_qty}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg

        # Conforming Prices
        if v_price is not None and tick_size is not None:
            if auto_round:
                old_price = v_price
                v_price = round_step(v_price, tick_size)
                if old_price != v_price:
                    logger.info(f"Auto-rounded price for {v_symbol} from {old_price} to {v_price} based on tickSize {tick_size}")
            
            if min_price is not None and v_price < min_price:
                err_msg = f"Price {v_price} is less than the minimum price ({min_price}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg
            if max_price is not None and v_price > max_price:
                err_msg = f"Price {v_price} exceeds the maximum price ({max_price}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg

        if v_stop_price is not None and tick_size is not None:
            if auto_round:
                old_stop = v_stop_price
                v_stop_price = round_step(v_stop_price, tick_size)
                if old_stop != v_stop_price:
                    logger.info(f"Auto-rounded stop price for {v_symbol} from {old_stop} to {v_stop_price} based on tickSize {tick_size}")

            if min_price is not None and v_stop_price < min_price:
                err_msg = f"Stop Price {v_stop_price} is less than the minimum price ({min_price}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg
            if max_price is not None and v_stop_price > max_price:
                err_msg = f"Stop Price {v_stop_price} exceeds the maximum price ({max_price}) for {v_symbol}."
                logger.error(err_msg)
                return False, {}, err_msg

        # 3. Create the order
        response = client.create_order(
            symbol=v_symbol,
            side=v_side,
            order_type=v_type,
            quantity=v_qty,
            price=v_price,
            stop_price=v_stop_price,
            time_in_force=time_in_force
        )
        
        logger.info(f"Order successfully placed. Order ID: {response.get('orderId')}")
        return True, response, None

    except ValueError as e:
        err_msg = f"Validation Error: {str(e)}"
        logger.error(err_msg)
        return False, {}, err_msg
    except BinanceAPIError as e:
        err_msg = f"Binance API Error: {e.msg} (Code: {e.code})"
        logger.error(err_msg)
        return False, {}, err_msg
    except BinanceNetworkError as e:
        err_msg = f"Network Connection Error: {str(e)}"
        logger.error(err_msg)
        return False, {}, err_msg
    except BinanceHttpError as e:
        err_msg = f"HTTP Error: {str(e)}"
        logger.error(err_msg)
        return False, {}, err_msg
    except Exception as e:
        err_msg = f"Unexpected Error: {str(e)}"
        logger.critical(err_msg, exc_info=True)
        return False, {}, err_msg
