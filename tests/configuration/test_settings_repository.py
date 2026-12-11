from sqlalchemy.ext.asyncio import AsyncSession

from nexora.configuration import SettingModel, SettingsRepository


async def test_select_all_returns_every_row_in_order_of_identifier(
    settings: SettingsRepository,
) -> None:
    created = [
        await settings.insert(SettingModel(key=f"k{number}", value=str(number)))
        for number in range(120)
    ]

    rows = await settings.select_all()

    assert [row.id for row in rows] == sorted(row.id for row in created)
    assert len(rows) == 120


async def test_select_all_of_an_empty_table_is_empty(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    assert await settings.select_all() == []
