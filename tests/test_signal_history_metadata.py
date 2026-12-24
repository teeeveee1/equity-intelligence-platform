from src.analysis.build_signal_history import SIGNAL_CALCULATION_VERSION, saved_signal_action
from src.cleaning.adjust_corporate_actions import ADJUSTMENT_VERSION


def test_same_lineage_signal_history_is_rebuilt_when_analytics_versions_are_stale():
    saved = {"rows": 2483, "last_trade_date": "2026-12-22"}
    assert saved_signal_action(saved, 2483, "2026-12-22") == "rebuild"

    saved.update({"corporate_action_adjustment_version": ADJUSTMENT_VERSION,
                  "signal_calculation_version": SIGNAL_CALCULATION_VERSION})
    assert saved_signal_action(saved, 2483, "2026-12-22") == "resume"


def test_signal_history_lineage_change_is_not_overwritten_as_stale_version():
    saved = {"rows": 2482, "last_trade_date": "2026-12-21",
             "corporate_action_adjustment_version": ADJUSTMENT_VERSION,
             "signal_calculation_version": SIGNAL_CALCULATION_VERSION}
    assert saved_signal_action(saved, 2483, "2026-12-22") == "lineage_changed"

