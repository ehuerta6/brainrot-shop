import pytest
from repositories.base_repo import BaseRepo


def test_load_records_raises_on_corrupted_json(tmp_path):
    repo = BaseRepo("broken.json")
    repo.filepath = str(tmp_path / "broken.json")
    with open(repo.filepath, "w", encoding="utf-8") as file:
        file.write("{invalid json")

    with pytest.raises(ValueError, match="Corrupted JSON data"):
        repo._load_records()


def test_write_records_writes_atomically_without_temp_files(tmp_path):
    repo = BaseRepo("items.json")
    repo.filepath = str(tmp_path / "items.json")
    repo._write_records([{"id": 1, "name": "ok"}])

    assert repo._load_records() == [{"id": 1, "name": "ok"}]
    assert [p.name for p in tmp_path.iterdir()] == ["items.json"]
