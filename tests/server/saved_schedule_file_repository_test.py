import json

import pytest

from server.saved_schedule_file_repository import SavedScheduleFileRepository
from server.schedule_dto import ScheduleData, TimeSlot


@pytest.mark.asyncio
async def test_get_saved_schedules_returns_empty_when_directory_is_missing(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "server.saved_schedule_file_repository.SAVED_SCHEDULES_DIR",
        tmp_path / "saved_schedules",
    )

    assert await SavedScheduleFileRepository().get_saved_schedules() == {}


@pytest.mark.asyncio
async def test_get_saved_schedules_reads_json_files(tmp_path, monkeypatch):
    saved_schedules_dir = tmp_path / "saved_schedules"
    saved_schedules_dir.mkdir()
    schedule_data = {"Mon": [{"time": "07:30", "temp": 72.0}]}
    (saved_schedules_dir / "weekday.json").write_text(
        json.dumps(schedule_data),
        encoding="utf-8",
    )
    (saved_schedules_dir / "notes.txt").write_text("ignored", encoding="utf-8")
    monkeypatch.setattr(
        "server.saved_schedule_file_repository.SAVED_SCHEDULES_DIR",
        saved_schedules_dir,
    )

    schedules = await SavedScheduleFileRepository().get_saved_schedules()

    assert schedules == {
        "weekday": ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])
    }


@pytest.mark.asyncio
async def test_save_thermostat_schedule_writes_json_file(tmp_path, monkeypatch):
    saved_schedules_dir = tmp_path / "saved_schedules"
    monkeypatch.setattr(
        "server.saved_schedule_file_repository.SAVED_SCHEDULES_DIR",
        saved_schedules_dir,
    )
    schedule = ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])

    result = await SavedScheduleFileRepository().save_thermostat_schedule(
        schedule,
        "weekday",
    )

    assert result == {"success": True}
    saved_file = saved_schedules_dir / "weekday.json"
    assert json.loads(saved_file.read_text(encoding="utf-8")) == schedule.model_dump(
        mode="json"
    )


@pytest.mark.asyncio
async def test_save_thermostat_schedule_rejects_path_components(tmp_path, monkeypatch):
    saved_schedules_dir = tmp_path / "saved_schedules"
    monkeypatch.setattr(
        "server.saved_schedule_file_repository.SAVED_SCHEDULES_DIR",
        saved_schedules_dir,
    )

    with pytest.raises(ValueError, match="schedule_name"):
        await SavedScheduleFileRepository().save_thermostat_schedule(
            ScheduleData(),
            "../outside",
        )

    assert not saved_schedules_dir.exists()
