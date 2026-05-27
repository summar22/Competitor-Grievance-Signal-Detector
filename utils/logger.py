import logging
import sys

def setup_logger(name: str = "signal_detector", log_file: str = "detector.log") -> logging.Logger:
    """
    Configures and returns a structured logger printing to console (sys.stderr) and writing to a file.
    """
    logger = logging.getLogger(name)
    
    # If logger already has handlers, don't add duplicate ones
    if logger.handlers:
        return logger
        
    logger.setLevel(logging.INFO)
    
    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s [%(name)s:%(filename)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # Console handler — use stderr so it never interleaves with print() CLI output
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
    try:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        logger.warning(f"Could not create file log handler: {e}")
        
    return logger

# Shared default logger instance
logger = setup_logger()
