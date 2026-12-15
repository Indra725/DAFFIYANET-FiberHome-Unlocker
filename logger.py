"""Logging dengan redaksi password."""
import logging, re

class RedactingFilter(logging.Filter):
    def __init__(self):
        super().__init__()
        self._secrets=set()
    def add_secret(self, secret):
        if secret:
            self._secrets.add(secret)
    def filter(self, record):
        msg=record.getMessage()
        for s in self._secrets:
            if s and s in msg:
                msg=msg.replace(s, "***")
        msg=re.sub(r"(?i)(password|passwd|pwd)\s*[:=]\s*\S+", r"\1=***", msg)
        record.msg=msg; record.args=()
        return True

def get_logger(name="daffiyanet", callback=None):
    logger=logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate=False
    if not getattr(logger,"_configured",False):
        filt=RedactingFilter()
        handler=logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s","%H:%M:%S"))
        handler.addFilter(filt)
        logger.addHandler(handler)
        logger._redact=filt
        logger._configured=True
    if callback is not None:
        class CB(logging.Handler):
            def emit(self, record):
                try: callback(self.format(record))
                except Exception: pass
        cb=CB(); cb.setFormatter(logging.Formatter("%(asctime)s %(message)s","%H:%M:%S"))
        cb.addFilter(logger._redact)
        logger.addHandler(cb)
    return logger
