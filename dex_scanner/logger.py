import os
import time
import logging


class Logger:
    def __init__(self, process_name: str, logs_dir: str) -> None:
        self.process_name = process_name
        self.logs_dir = logs_dir
        self.complete_logger = None
        self.errors_only_logger = None
        self._setup_complete_logger()

    def _get_formatter(self) -> logging.Formatter:
        formatter = logging.Formatter(
            "[%(asctime)s][%(levelname)s] %(message)s", datefmt="%m-%d %H:%M:%S"
        )
        formatter.converter = time.gmtime
        return formatter

    def _setup_complete_logger(self) -> None:
        if self.complete_logger is None:
            self.complete_logger = logging.getLogger(self.process_name)
            self.complete_logger.setLevel(logging.DEBUG)
            if not self.complete_logger.handlers:
                console_handler = logging.StreamHandler()
                console_handler.setFormatter(self._get_formatter())
                self.complete_logger.addHandler(console_handler)
                log_file = os.path.join(
                    self.logs_dir,
                    self.process_name.lower() + ".log",
                )
                file_handler = logging.FileHandler(log_file)
                file_handler.setFormatter(self._get_formatter())
                self.complete_logger.addHandler(file_handler)

    def _setup_errors_only_logger(self) -> None:
        if self.errors_only_logger is None:
            self.errors_only_logger = logging.getLogger(self.process_name + "_errors")
            self.errors_only_logger.setLevel(logging.DEBUG)
            if not self.errors_only_logger.handlers:
                log_file = os.path.join(
                    self.logs_dir,
                    self.process_name.lower() + "_errors.log",
                )
                file_handler = logging.FileHandler(log_file)
                file_handler.setFormatter(self._get_formatter())
                self.errors_only_logger.addHandler(file_handler)

    def info(self, msg: str) -> None:
        self.complete_logger.info(msg)

    def warning(self, msg: str) -> None:
        self.complete_logger.warning(msg)
        self._setup_errors_only_logger()
        self.errors_only_logger.warning(msg)

    def error(self, msg: str) -> None:
        self.complete_logger.error(msg)
        self._setup_errors_only_logger()
        self.errors_only_logger.error(msg)

    def log_exception_stack_trace(self, exception: Exception) -> None:
        self._setup_errors_only_logger()
        self.errors_only_logger.exception(exception)
