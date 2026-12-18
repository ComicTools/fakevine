"""Tests for query construction in the database-backed trunks."""
# ruff: noqa: S101, SLF001, DTZ001
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from fakevine.models import cvapimodels as api
from fakevine.models import cvdbmodels, localcvdbmodels
from fakevine.trunks.localcvdb_trunk import LocalCVDBTrunk
from fakevine.trunks.static_db_trunk import StaticDBTrunk

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy import Select

# Filter values containing ':' paired with the bound parameters they should produce.
DATETIME_FILTER_CASES = [
    pytest.param('2020-01-01', [dt.date(2020, 1, 1)], id='date'),
    pytest.param('2020-01-01 10:30:45', [dt.datetime(2020, 1, 1, 10, 30, 45)], id='timestamp'),
    pytest.param('2020-01-01 10:30:45|2020-01-02 23:59:59',
                 [dt.datetime(2020, 1, 1, 10, 30, 45), dt.datetime(2020, 1, 2, 23, 59, 59)],
                 id='timestamp_range'),
]


def _where_params(query: Select) -> list:
    """Return the bound parameter values of a compiled query's WHERE clause."""
    return list(query.compile().params.values())


@pytest.mark.parametrize(('filter_value', 'expected'), DATETIME_FILTER_CASES)
def test_static_db_datetime_filters(tmp_path: Path, filter_value: str, expected: list) -> None:
    """Datetime filters containing ':' in their value must be split on the first ':' only."""
    trunk = StaticDBTrunk(tmp_path / 'test.db')

    query = trunk._build_filtered_query(select(cvdbmodels.Issue), [f'date_last_updated:{filter_value}'],
                                        api.BaseIssue.model_fields)

    assert _where_params(query) == expected


@pytest.mark.parametrize(('filter_value', 'expected'), DATETIME_FILTER_CASES)
def test_localcvdb_datetime_filters(tmp_path: Path, filter_value: str, expected: list) -> None:
    """Datetime filters containing ':' in their value must be split on the first ':' only."""
    trunk = LocalCVDBTrunk(tmp_path / 'test.db')

    query = trunk._build_filtered_query(select(localcvdbmodels.Issue), [f'cover_date:{filter_value}'],
                                        api.BaseIssue.model_fields)

    assert _where_params(query) == expected


@pytest.mark.parametrize(('cover_date', 'store_date', 'expected'), [
    pytest.param(dt.date(2020, 3, 1), dt.date(2020, 1, 15),
                 {'cover_date': '2020-03-01', 'store_date': '2020-01-15'}, id='different_dates'),
    pytest.param(dt.date(2020, 3, 1), None,
                 {'cover_date': '2020-03-01', 'store_date': None}, id='cover_date_only'),
    pytest.param(None, dt.date(2020, 1, 15),
                 {'cover_date': None, 'store_date': '2020-01-15'}, id='store_date_only'),
])
async def test_static_db_issue_dates_are_independent(tmp_path: Path, cover_date: dt.date | None,
                                                     store_date: dt.date | None, expected: dict) -> None:
    """An issue's store date must come from its own column, not the cover date."""
    trunk = StaticDBTrunk(tmp_path / 'test.db')
    issue = cvdbmodels.Issue(id=1, cover_date=cover_date, store_date=store_date,
                             date_added=dt.datetime(2020, 1, 1), date_last_updated=dt.datetime(2020, 1, 1))

    response = await trunk._get_issue_data(issue, ['cover_date', 'store_date'], AsyncMock())

    assert response == expected
