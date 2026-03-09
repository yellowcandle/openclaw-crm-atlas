"""Tests for pipeline.py — Bounty #2."""
from __future__ import annotations
import pytest
from openclaw_crm.config import clear_config_cache


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_config_cache()
    yield
    clear_config_cache()


class TestGetPipeline:
    def test_active_only(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline
        deals = get_pipeline(active_only=True)
        assert len(deals) == 3  # Acme, Beta, Delta (Gamma is "won")
        clients = {d["Client"] for d in deals}
        assert "Gamma LLC" not in clients

    def test_all_deals(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline
        deals = get_pipeline(active_only=False)
        assert len(deals) == 4

    def test_empty_sheet(self, mock_backend):
        from openclaw_crm.pipeline import get_pipeline
        deals = get_pipeline()
        assert deals == []

    def test_headers_only(self, mock_backend):
        from tests.conftest import PIPELINE_HEADERS
        mock_backend.sheets["Pipeline"] = [PIPELINE_HEADERS]
        from openclaw_crm.pipeline import get_pipeline
        deals = get_pipeline()
        assert deals == []


class TestCreateDeal:
    def test_basic_creation(self, seeded_backend):
        from openclaw_crm.pipeline import create_deal
        result = create_deal({"client": "NewCo", "budget": "2000", "service": "Dev"})
        assert result["ok"] is True
        assert result["client"] == "NewCo"
        assert len(seeded_backend.sheets["Pipeline"]) == 6  # header + 4 + 1

    def test_referral_source_override(self, seeded_backend):
        from openclaw_crm.pipeline import create_deal
        result = create_deal({"client": "RefCo", "referred_by": "Acme Corp"})
        assert result["ok"] is True
        new_row = seeded_backend.sheets["Pipeline"][-1]
        assert new_row[2] == "network"  # source overridden

    def test_default_values(self, seeded_backend):
        from openclaw_crm.pipeline import create_deal
        result = create_deal({"client": "MinCo"})
        assert result["ok"] is True
        new_row = seeded_backend.sheets["Pipeline"][-1]
        assert new_row[5] == "fixed"  # default rate_type

    def test_empty_pipeline(self, mock_backend):
        from openclaw_crm.pipeline import create_deal
        result = create_deal({"client": "FirstCo"})
        assert result["ok"] is True
        assert result["row"] == 2  # row 1 is header (none), row 2 first data


class TestMoveStage:
    def test_stage_change(self, seeded_backend):
        from openclaw_crm.pipeline import move_stage
        result = move_stage("Acme Corp", "proposal")
        assert result["ok"] is True
        assert result["stage"] == "proposal"
        row = seeded_backend.sheets["Pipeline"][1]  # Acme is row index 1
        assert row[3] == "proposal"

    def test_case_insensitive(self, seeded_backend):
        from openclaw_crm.pipeline import move_stage
        result = move_stage("acme corp", "NEGOTIATION")
        assert result["ok"] is True
        assert result["stage"] == "negotiation"

    def test_client_not_found(self, seeded_backend):
        from openclaw_crm.pipeline import move_stage
        result = move_stage("NonExistent Inc", "lead")
        assert result["ok"] is False
        assert "not found" in result["error"]

    def test_empty_pipeline(self, mock_backend):
        from openclaw_crm.pipeline import move_stage
        result = move_stage("Anyone", "lead")
        assert result["ok"] is False


class TestGetPipelineSummary:
    def test_counts(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert summary["total_deals"] == 3  # active only
        assert summary["won_deals"] == 1

    def test_by_stage(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert "qualifying" in summary["by_stage"]
        assert "proposal" in summary["by_stage"]

    def test_weighted_value(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        # Acme: 5000*0.25=1250, Beta: 10000*0.5=5000, Delta: 3000*0.1=300
        assert summary["total_weighted_value"] == 6550.0

    def test_network_count(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert summary["network_count"] == 2  # Beta + Delta have Referred By

    def test_top_referrer(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert summary["top_referrer"] in ("Acme Corp", "Beta Inc")

    def test_stale_count(self, seeded_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert summary["stale_count"] >= 0

    def test_empty(self, mock_backend):
        from openclaw_crm.pipeline import get_pipeline_summary
        summary = get_pipeline_summary()
        assert summary["total_deals"] == 0
        assert summary["total_weighted_value"] == 0


class TestGetStaleDeals:
    def test_default_thresholds(self, seeded_backend):
        from openclaw_crm.pipeline import get_stale_deals
        buckets = get_stale_deals()
        assert 7 in buckets
        assert 14 in buckets
        assert 21 in buckets

    def test_custom_thresholds(self, seeded_backend):
        from openclaw_crm.pipeline import get_stale_deals
        buckets = get_stale_deals(thresholds=[3, 10])
        assert 3 in buckets
        assert 10 in buckets

    def test_empty(self, mock_backend):
        from openclaw_crm.pipeline import get_stale_deals
        buckets = get_stale_deals()
        for v in buckets.values():
            assert v == []


class TestDaysSince:
    def test_valid_date(self):
        from openclaw_crm.pipeline import _days_since
        result = _days_since("2020-01-01")
        assert result > 1000

    def test_empty_string(self):
        from openclaw_crm.pipeline import _days_since
        assert _days_since("") == 999

    def test_invalid_format(self):
        from openclaw_crm.pipeline import _days_since
        assert _days_since("not-a-date") == 999
