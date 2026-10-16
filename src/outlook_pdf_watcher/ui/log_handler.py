"""
Logging handler that redirects Python logging records to PyQt6 UI widgets.
"""

import logging
from PyQt6.QtCore import QObject, pyqtSignal


class QLogEmitter(QObject):
    """Emitter emitting Qt signal whenever a new log message arrives."""
    new_log = pyqtSignal(str, str)  # (level, formatted_message)


class QtLogHandler(logging.Handler):
    """Custom logging Handler routing log messages into Qt signals."""

    def __init__(self, emitter: QLogEmitter) -> None:
        super().__init__()
        self.emitter = emitter

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self.emitter.new_log.emit(record.levelname, msg)
        except Exception:
            self.handleError(record)
