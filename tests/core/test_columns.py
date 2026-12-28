"""S4 to S10: every result column of sheet Input for all 2.266 shipments, relative deviation <= 1e-9."""

from __future__ import annotations

import pytest

from tests.conftest import needs_excel, needs_reference_csv
from tests.refdata import compare_rows, model_and_result, read_block

pytestmark = [needs_excel, needs_reference_csv]

GROUPS = {
    "S3 Eingabeprüfung und Datum (I, J)": ["I", "J"],
    "S4 Ortsauflösung (K bis V)": ["K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V"],
    "S4 Distanz (W bis AA)": ["W", "X", "Y", "Z", "AA"],
    "S7 Fahrzeugwahl (AB bis AH)": ["AB", "AC", "AD", "AE", "AF", "AG", "AH"],
    "S5 Emissionen (AI, AJ, AO)": ["AI", "AJ", "AO"],
    "S6 Kosten (AK, AL, AM)": ["AK", "AL", "AM"],
    "S9 Bahnprüfung (AM bis AO)": ["AM", "AN", "AO"],
    "S8 Tourbildung (AP bis AW)": ["AP", "AQ", "AR", "AS", "AT", "AU", "AV", "AW"],
    "S8 Plan (AX bis BD)": ["AX", "AY", "AZ", "BA", "BB", "BC", "BD"],
    "S10 Auswertungshilfen (BE bis BK)": ["BE", "BF", "BG", "BH", "BI", "BJ", "BK"],
}


@pytest.mark.parametrize("group", list(GROUPS))
def test_columns_match_excel(group: str) -> None:
    _, result = model_and_result()
    diffs = list(compare_rows(result, GROUPS[group]))
    assert not diffs, "\n".join(diffs[:20])


def test_sort_key_follows_the_excel_formula() -> None:
    """Input AS = AP x 10.000 + AR, exact, from the stored cells AP and AR."""
    _, result = model_and_result()
    by_row = {r.excel_row: r for r in result.rows}
    for want in read_block("sendungen_ref.csv"):
        key = int(want["AP"]) * 10_000 + int(want["AR"]) if want["AR"] else None
        assert by_row[int(want["excel_row"])].sortkey == key, want["excel_row"]


def test_stored_sort_key_is_current() -> None:
    """The stored values of Input AS must follow their own formula; they do after a recalculation in Excel."""
    stored = [w for w in read_block("sendungen_ref.csv") if w["AS"]]
    stale = [w["excel_row"] for w in stored if int(w["AS"]) != int(w["AP"]) * 10_000 + int(w["AR"])]
    assert not stale, f"Input!AS: {len(stale)} von {len(stored)} Werten veraltet, Mappe neu berechnen"


def test_row_count() -> None:
    _, result = model_and_result()
    assert result.n_valid == 2266
