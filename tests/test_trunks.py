"""Tests for query construction in the database-backed trunks."""
# ruff: noqa: S101, SLF001, DTZ001, PLR0913, PLR0917
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select

from fakevine.models import cvapimodels as api
from fakevine.models import cvdbmodels, localcvdbmodels
from fakevine.trunks.localcvdb_trunk import LocalCVDBTrunk
from fakevine.trunks.static_db_trunk import StaticDBTrunk

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy import Select

    from fakevine.trunks.comic_trunk import ComicTrunk

# Each trunk paired with a table that has a datetime-filterable column it can be tested against.
TRUNK_CASES = [
    pytest.param(StaticDBTrunk, cvdbmodels.Issue, 'date_last_updated', id='static_db'),
    pytest.param(LocalCVDBTrunk, localcvdbmodels.Issue, 'cover_date', id='localcvdb'),
]


def _where_params(query: Select) -> list:
    """Return the bound parameter values of a compiled query's WHERE clause."""
    return list(query.compile().params.values())


@pytest.mark.parametrize(('trunk_cls', 'table', 'field'), TRUNK_CASES)
@pytest.mark.parametrize(('filter_value', 'expected'), [
    pytest.param('2020-01-01', [dt.date(2020, 1, 1)], id='date'),
    pytest.param('2020-01-01 10:30:45', [dt.datetime(2020, 1, 1, 10, 30, 45)], id='timestamp'),
    pytest.param('2020-01-01 10:30:45|2020-01-02 23:59:59',
                 [dt.datetime(2020, 1, 1, 10, 30, 45), dt.datetime(2020, 1, 2, 23, 59, 59)],
                 id='timestamp_range'),
])
def test_build_filtered_query_datetime_filters(tmp_path: Path, trunk_cls: type[ComicTrunk], table: type,
                                               field: str, filter_value: str, expected: list) -> None:
    """Datetime filters containing ':' in their value must be split on the first ':' only."""
    trunk = trunk_cls(tmp_path / 'test.db')

    query = trunk._build_filtered_query(select(table), [f'{field}:{filter_value}'], api.BaseIssue.model_fields)

    assert _where_params(query) == expected
