import logging, os
from logging.handlers import RotatingFileHandler

def get_logger(name="memetrader"):
    log = logging.getLogger(name)
    if log.handlers:
        return log
    d = os.path.join(os.path.expanduser("~"), ".config", "memetrader", "logs")
    os.makedirs(d, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = RotatingFileHandler(os.path.join(d, "memetrader.log"), maxBytes=1_000_000, backupCount=5)
    fh.setFormatter(fmt); sh = logging.StreamHandler(); sh.setFormatter(fmt)
    log.addHandler(fh); log.addHandler(sh); log.setLevel(logging.INFO)
    return log
