import logging
from logging.handlers import RotatingFileHandler
import os

os.makedirs("logs", exist_ok=True)

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("nexus")

def omit_exception_payload(record):
    # Provider exceptions may include prompts, URLs or credentials. Keep event context.
    record.exc_info = None
    record.exc_text = None
    return True


logger.addFilter(omit_exception_payload)
logger.setLevel(logging.INFO)
logger.propagate = False
logging.getLogger("httpx").setLevel(logging.WARNING)

console = logging.StreamHandler()
console.setFormatter(formatter)

file = RotatingFileHandler("logs/nexus.log", maxBytes=2_000_000, backupCount=3)
file.setFormatter(formatter)

logger.addHandler(console)
logger.addHandler(file)