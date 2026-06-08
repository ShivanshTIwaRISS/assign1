import os
import sys
import argparse
from typing import Optional
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm

# Add parent directory to path to allow running as script directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trading_bot.bot.logging_config import logger, LOG_FILE_PATH
from trading_bot.bot.client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from trading_bot.bot.orders import execute_order

console = Console()

def check_credentials() -> tuple[Optional[str], Optional[str], str]:
    """Loads API Key and Secret from environment variables or .env file."""
    load_dotenv()
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    base_url = os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")
    return api_key, api_secret, base_url

def display_welcome_banner(mock: bool = False):
    """Displays a premium welcome banner using Rich."""
    mode_text = "[bold yellow]🧪 SANDBOX / SIMULATION MODE[/bold yellow]" if mock else "[bold green]🟢 LIVE TESTNET MODE[/bold green]"
    console.print(Panel.fit(
        "[bold cyan]⚡ Primetrade.ai Binance Futures Testnet Trading Bot ⚡[/bold cyan]\n"
        f"[dim]A clean, production-grade CLI trading interface[/dim]\n"
        f"Active Mode: {mode_text}",
        border_style="cyan",
        title="[bold white]v1.0.0[/bold white]"
    ))

def display_account_info(client: BinanceFuturesClient):
    """Fetches and displays account balance and open positions to verify setup."""
    status_msg = "[bold yellow]Querying account balance & positions..." if not client.mock else "[bold yellow]Initializing simulated balance & positions..."
    with console.status(status_msg, spinner="dots"):
        try:
            balances = client.get_account_balance()
            positions = client.get_position_risk()
            
            # Print Account Balance Table
            balance_table = Table(title="Account Balance (USDT-M)", show_header=True, header_style="bold green")
            balance_table.add_column("Asset")
            balance_table.add_column("Wallet Balance")
            balance_table.add_column("Available Balance")
            balance_table.add_column("Cross UnPnl")
            
            for b in balances:
                val = float(b["balance"])
                if val > 0 or b["asset"] in ("USDT", "BUSD"):
                    balance_table.add_row(
                        b["asset"],
                        f"{val:.2f}",
                        f"{float(b['withdrawAvailable']):.2f}",
                        f"{float(b['crossUnrealizedPnl']):.2f}"
                    )
            
            # Print Active Positions Table
            pos_table = Table(title="Active Open Positions", show_header=True, header_style="bold blue")
            pos_table.add_column("Symbol")
            pos_table.add_column("Position Amt")
            pos_table.add_column("Entry Price")
            pos_table.add_column("Mark Price")
            pos_table.add_column("Unrealized PnL")
            
            active_positions = 0
            for p in positions:
                amt = float(p["positionAmt"])
                if amt != 0:
                    active_positions += 1
                    pnl = float(p["unRealizedProfit"])
                    pnl_color = "green" if pnl >= 0 else "red"
                    pos_table.add_row(
                        p["symbol"],
                        f"{amt}",
                        f"{float(p['entryPrice']):.4f}",
                        f"{float(p['markPrice']):.4f}",
                        f"[{pnl_color}]{pnl:.2f}[/{pnl_color}]"
                    )
            
            console.print("\n")
            console.print(balance_table)
            if active_positions > 0:
                console.print(pos_table)
            else:
                console.print("[dim italic]No active positions found.[/dim italic]")
            console.print("\n")
            
        except Exception as e:
            logger.warning(f"Could not load wallet details: {e}")
            console.print("[yellow]Notice: Could not load wallet balance details. Proceeding with orders...[/yellow]")

def run_interactive(client: BinanceFuturesClient):
    """Enters an interactive loop with the user using beautiful CLI prompts."""
    display_welcome_banner(mock=client.mock)
    display_account_info(client)
    
    # 1. Ask for symbol
    symbol = Prompt.ask("[bold yellow]Enter Symbol[/bold yellow] (e.g., BTCUSDT)", default="BTCUSDT").upper()
    
    # 2. Ask for side
    side = Prompt.ask(
        "[bold yellow]Select Side[/bold yellow]", 
        choices=["BUY", "SELL"], 
        default="BUY"
    ).upper()
    
    # 3. Ask for order type
    order_type = Prompt.ask(
        "[bold yellow]Select Order Type[/bold yellow]", 
        choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"], 
        default="MARKET"
    ).upper()
    
    # 4. Ask for quantity
    qty_str = Prompt.ask("[bold yellow]Enter Quantity[/bold yellow] (e.g., 0.001)")
    try:
        quantity = float(qty_str)
    except ValueError:
        console.print("[red]Error: Quantity must be a valid number.[/red]")
        return
        
    # 5. Price fields depending on type
    price = None
    stop_price = None
    
    if order_type in ("LIMIT", "STOP_LIMIT"):
        p_str = Prompt.ask(f"[bold yellow]Enter Limit Price[/bold yellow] (required for {order_type})")
        try:
            price = float(p_str)
        except ValueError:
            console.print("[red]Error: Limit price must be a valid number.[/red]")
            return

    if order_type in ("STOP_MARKET", "STOP_LIMIT"):
        sp_str = Prompt.ask(f"[bold yellow]Enter Trigger/Stop Price[/bold yellow] (required for {order_type})")
        try:
            stop_price = float(sp_str)
        except ValueError:
            console.print("[red]Error: Stop price must be a valid number.[/red]")
            return

    # Print Order Summary before confirmation
    summary_table = Table(title="Order Placement Request Summary", show_header=False, box=None)
    summary_table.add_column("Key", style="cyan")
    summary_table.add_column("Value", style="bold white")
    summary_table.add_row("Symbol", symbol)
    summary_table.add_row("Side", f"[green]BUY[/green]" if side == "BUY" else "[red]SELL[/red]")
    summary_table.add_row("Order Type", order_type)
    summary_table.add_row("Quantity", str(quantity))
    if price is not None:
        summary_table.add_row("Limit Price", f"{price}")
    if stop_price is not None:
        summary_table.add_row("Trigger Price", f"{stop_price}")
        
    console.print(Panel(summary_table, title="[bold yellow]Confirm Order Details[/bold yellow]", border_style="yellow"))
    
    confirm = Confirm.ask("Place this order on Binance Futures Testnet?")
    if not confirm:
        console.print("[yellow]Order placement aborted by user.[/yellow]")
        return
        
    # Execute the order
    status_label = "[bold cyan]Submitting order to Binance Futures Testnet..." if not client.mock else "[bold cyan]Simulating order execution..."
    with console.status(status_label, spinner="bouncingBar"):
        success, response, error_msg = execute_order(
            client=client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price
        )
        
    print_execution_result(success, response, error_msg)

def print_execution_result(success: bool, response: dict, error_msg: Optional[str]):
    """Renders the order execution details in a clean structured panel and table."""
    if success:
        console.print(Panel(
            f"[bold green]✔ ORDER PLACED SUCCESSFULLY[/bold green]\n"
            f"[dim]The order was processed and accepted.[/dim]",
            border_style="green"
        ))
        
        # Display response details
        res_table = Table(show_header=True, header_style="bold green")
        res_table.add_column("Field", style="cyan")
        res_table.add_column("Response Details", style="white")
        
        # Safe extractions
        order_id = response.get("orderId", "N/A")
        status = response.get("status", "N/A")
        orig_qty = response.get("origQty", "N/A")
        exec_qty = response.get("executedQty", "N/A")
        
        # Calculate or extract average execution price
        avg_price = response.get("avgPrice")
        if not avg_price or float(avg_price) == 0:
            cum_quote = float(response.get("cumQuote", 0))
            cum_qty = float(response.get("cumQty", 0))
            avg_price = f"{cum_quote / cum_qty:.4f}" if cum_qty > 0 else "0.00"
        else:
            avg_price = f"{float(avg_price):.4f}"

        res_table.add_row("Order ID", str(order_id))
        res_table.add_row("Symbol", response.get("symbol", "N/A"))
        res_table.add_row("Side", response.get("side", "N/A"))
        res_table.add_row("Type", response.get("type", "N/A"))
        res_table.add_row("Status", f"[bold green]{status}[/bold green]")
        res_table.add_row("Requested Qty", str(orig_qty))
        res_table.add_row("Executed Qty", str(exec_qty))
        res_table.add_row("Avg Fill Price", avg_price)
        if response.get("stopPrice") and float(response.get("stopPrice")) > 0:
            res_table.add_row("Stop Price", str(response.get("stopPrice")))
            
        console.print(res_table)
    else:
        console.print(Panel(
            f"[bold red]❌ ORDER PLACEMENT FAILED[/bold red]\n"
            f"[bold white]Reason:[/bold white] {error_msg}\n\n"
            f"[dim]Please check the logs at {LOG_FILE_PATH} for more details.[/dim]",
            border_style="red"
        ))

def main():
    parser = argparse.ArgumentParser(description="Binance Futures USDT-M Testnet Trading Bot")
    parser.add_argument("--symbol", type=str, help="Trading pair (e.g. BTCUSDT)")
    parser.add_argument("--side", type=str, choices=["BUY", "SELL"], help="Order side (BUY or SELL)")
    parser.add_argument("--type", type=str, choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"], help="Order Type")
    parser.add_argument("--quantity", type=float, help="Order quantity")
    parser.add_argument("--price", type=float, help="Limit price (required for LIMIT / STOP_LIMIT)")
    parser.add_argument("--stop-price", type=float, help="Stop/Trigger price (required for STOP_MARKET / STOP_LIMIT)")
    parser.add_argument("--interactive", action="store_true", help="Forces interactive CLI mode")
    parser.add_argument("--mock", action="store_true", help="Run in Sandbox/Simulation mode (no API keys required)")
    
    args = parser.parse_args()
    
    # 1. Load keys & init client
    api_key, api_secret, base_url = check_credentials()
    is_mock = args.mock
    
    if not is_mock and (not api_key or not api_secret):
        console.print(Panel(
            "[bold yellow]⚠️ No API Credentials Found[/bold yellow]\n\n"
            "To place live orders on the Binance Futures Testnet, please create a [bold].env[/bold] file:\n"
            "  [bold]BINANCE_API_KEY[/bold]=<your_testnet_api_key>\n"
            "  [bold]BINANCE_API_SECRET[/bold]=<your_testnet_api_secret>\n\n"
            "Would you like to run in [bold]Sandbox / Simulation Mode[/bold] instead?",
            border_style="yellow"
        ))
        
        mode_choice = Prompt.ask(
            "[bold yellow]Select Run Mode[/bold yellow]",
            choices=["Simulation Mode (No Keys)", "Enter API Credentials", "Exit"],
            default="Simulation Mode (No Keys)"
        )
        
        if mode_choice == "Simulation Mode (No Keys)":
            is_mock = True
            api_key = "sandbox_key"
            api_secret = "sandbox_secret"
        elif mode_choice == "Enter API Credentials":
            api_key = Prompt.ask("[bold yellow]Enter API Key[/bold yellow]").strip()
            api_secret = Prompt.ask("[bold yellow]Enter Secret Key[/bold yellow]", password=True).strip()
            if not api_key or not api_secret:
                console.print("[red]Invalid keys entered. Exiting.[/red]")
                sys.exit(1)
        else:
            console.print("[yellow]Exiting trading bot.[/yellow]")
            sys.exit(0)

    # Initialize client
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret, base_url=base_url, mock=is_mock)
    except BinanceNetworkError as e:
        console.print(f"[bold red]Connection Error:[/bold red] {e}")
        console.print("Please verify your internet connection and that the base URL is reachable.")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]Initialization Error:[/bold red] {e}")
        sys.exit(1)

    # 2. Check execution mode: Interactive vs Argument CLI
    is_arg_run = any([args.symbol, args.side, args.type, args.quantity])
    
    if args.interactive or not is_arg_run:
        run_interactive(client)
    else:
        # Argument CLI execution
        if not all([args.symbol, args.side, args.type, args.quantity]):
            console.print("[red]Error: For non-interactive mode, symbol, side, type, and quantity are required.[/red]")
            parser.print_help()
            sys.exit(1)
            
        # Validate additional fields
        if args.type in ("LIMIT", "STOP_LIMIT") and args.price is None:
            console.print(f"[red]Error: Limit price (--price) is required for {args.type} orders.[/red]")
            sys.exit(1)
            
        if args.type in ("STOP_MARKET", "STOP_LIMIT") and args.stop_price is None:
            console.print(f"[red]Error: Stop/Trigger price (--stop-price) is required for {args.type} orders.[/red]")
            sys.exit(1)

        # Execute
        status_label = "[bold cyan]Executing order..." if not client.mock else "[bold cyan]Simulating order..."
        with console.status(status_label):
            success, response, error_msg = execute_order(
                client=client,
                symbol=args.symbol,
                side=args.side,
                order_type=args.type,
                quantity=args.quantity,
                price=args.price,
                stop_price=args.stop_price
            )
            
        print_execution_result(success, response, error_msg)

if __name__ == "__main__":
    main()
