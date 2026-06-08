import re
from typing import Any, Tuple, Optional

def validate_symbol(symbol: str) -> str:
    """Validates the trading symbol format (e.g. BTCUSDT)."""
    if not symbol:
        raise ValueError("Symbol cannot be empty.")
    symbol_upper = symbol.strip().upper()
    if not re.match(r"^[A-Z0-9]{3,20}$", symbol_upper):
        raise ValueError(f"Invalid symbol format: '{symbol}'. Must be alphanumeric (e.g., BTCUSDT).")
    return symbol_upper

def validate_side(side: str) -> str:
    """Validates the trading side (BUY/SELL)."""
    if not side:
        raise ValueError("Side cannot be empty.")
    side_upper = side.strip().upper()
    if side_upper not in ("BUY", "SELL"):
        raise ValueError(f"Invalid side: '{side}'. Must be 'BUY' or 'SELL'.")
    return side_upper

def validate_order_type(order_type: str) -> str:
    """Validates the order type (MARKET/LIMIT/STOP_MARKET/STOP_LIMIT)."""
    if not order_type:
        raise ValueError("Order type cannot be empty.")
    type_upper = order_type.strip().upper()
    valid_types = ("MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT")
    if type_upper not in valid_types:
        raise ValueError(f"Invalid order type: '{order_type}'. Must be one of {valid_types}.")
    return type_upper

def validate_positive_float(value: Any, name: str) -> float:
    """Validates that a value is a positive floating point number."""
    if value is None:
        raise ValueError(f"{name} is required.")
    try:
        val = float(value)
    except (ValueError, TypeError):
        raise ValueError(f"Invalid {name}: '{value}'. Must be a valid number.")
    
    if val <= 0:
        raise ValueError(f"{name} must be a positive number greater than 0.")
    return val

def validate_order_inputs(
    symbol: str, 
    side: str, 
    order_type: str, 
    quantity: Any, 
    price: Any = None,
    stop_price: Any = None
) -> Tuple[str, str, str, float, Optional[float], Optional[float]]:
    """
    Performs comprehensive offline validation on all order inputs.
    Returns the cleaned, validated, and typed parameters.
    """
    v_symbol = validate_symbol(symbol)
    v_side = validate_side(side)
    v_type = validate_order_type(order_type)
    v_qty = validate_positive_float(quantity, "Quantity")
    
    v_price = None
    v_stop_price = None
    
    if v_type in ("LIMIT", "STOP_LIMIT"):
        v_price = validate_positive_float(price, "Price")
        
    if v_type in ("STOP_MARKET", "STOP_LIMIT"):
        v_stop_price = validate_positive_float(stop_price, "Stop Price")
        
    return v_symbol, v_side, v_type, v_qty, v_price, v_stop_price
