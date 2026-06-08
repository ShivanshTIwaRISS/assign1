import os
import logging
from rich.logging import RichHandler

# Create logs directory if it doesn't exist
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE_PATH = os.path.join(LOG_DIR, "trading_bot.log")

def setup_logging():
    """Sets up standard logging to file and a RichHandler for console output."""
    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.DEBUG)
    
    # Avoid duplicate handlers if already configured
    if logger.handlers:
        return logger

    # 1. File Handler (detailed DEBUG log)
    file_formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s [%(filename)s:%(lineno)d]: %(message)s'
    )
    file_handler = logging.FileHandler(LOG_FILE_PATH, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 2. Console Handler (user-friendly INFO log)
    console_handler = RichHandler(
        level=logging.INFO,
        show_time=False,
        show_path=False,
        markup=True
    )
    logger.addHandler(console_handler)

    return logger

# Initialize logger
logger = setup_logging()
