import json
import logging
import os
import tempfile

logger = logging.getLogger(__name__)


class BaseRepo:
    def __init__(self, filename: str):
        self.filepath = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "data", filename
        )

    def _load_records(self) -> list[dict]:
        try:
            with open(self.filepath, "r", encoding="utf-8") as file:
                data = json.load(file)
                return data if isinstance(data, list) else []
        except FileNotFoundError:
            return []
        except json.JSONDecodeError as error:
            logger.error("Corrupted JSON file at %s: %s", self.filepath, error)
            raise ValueError(f"Corrupted JSON data in {self.filepath}") from error

    def _write_records(self, records: list[dict]) -> None:
        directory = os.path.dirname(self.filepath)
        os.makedirs(directory, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(
            prefix=".tmp_", suffix=".json", dir=directory
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(records, file, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.filepath)
        except Exception:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise
