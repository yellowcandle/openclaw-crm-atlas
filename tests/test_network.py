"""Tests for network.py — Bounty #3."""
from __future__ import annotations
import pytest
from openclaw_crm.config import clear_config_cache


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_config_cache()
    yield
    clear_config_cache()


class TestAddSignal:
    def test_basic_signal(self, seeded_backend):
        from openclaw_crm.network import add_signal
        result = add_signal({
            "source_client": "Acme Corp",
            "channel": "#general",
            "signal_text": "New lead spotted",
            "mentioned_company": "Zeta Inc",
        })
        assert result["ok"] is True
        assert result["status"] == "new"
        assert len(seeded_backend.sheets["Network Signals"]) == 5  # header + 3 + 1

    def test_default_timestamp(self, seeded_backend):
        from openclaw_crm.network import add_signal
        result = add_signal({"source_client": "Test", "mentioned_company": "Co"})
        assert result["ok"] is True
        new_row = seeded_backend.sheets["Network Signals"][-1]
        assert new_row[0] != ""  # timestamp auto-filled


class TestGetPendingSignals:
    def test_filters_new(self, seeded_backend):
        from openclaw_crm.network import get_pending_signals
        pending = get_pending_signals()
        assert len(pending) == 2  # Omega (new) + Theta (new); Sigma is promoted
        statuses = {s["Status"] for s in pending}
        assert statuses == {"new"}

    def test_empty_signals(self, mock_backend):
        from openclaw_crm.network import get_pending_signals
        assert get_pending_signals() == []


class TestPromoteSignal:
    def test_creates_deal(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        result = promote_signal(2)  # row 2 = Omega signal
        assert result["ok"] is True
        assert result["deal"]["ok"] is True
        # Check signal status updated to "promoted"
        signal_row = seeded_backend.sheets["Network Signals"][1]
        assert signal_row[5] == "promoted"

    def test_updates_status(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        promote_signal(2)
        signal_row = seeded_backend.sheets["Network Signals"][1]
        assert signal_row[5] == "promoted"

    def test_already_promoted(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        result = promote_signal(3)  # row 3 = Sigma, already promoted
        assert result["ok"] is False
        assert "already promoted" in result["error"]

    def test_out_of_range(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        result = promote_signal(99)
        assert result["ok"] is False
        assert "out of range" in result["error"]

    def test_header_row(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        result = promote_signal(1)  # row 1 = headers
        assert result["ok"] is False

    def test_overrides(self, seeded_backend):
        from openclaw_crm.network import promote_signal
        result = promote_signal(2, deal_overrides={"stage": "qualifying", "budget": "5000"})
        assert result["ok"] is True


class TestDismissSignal:
    def test_dismiss(self, seeded_backend):
        from openclaw_crm.network import dismiss_signal
        result = dismiss_signal(2)  # Omega
        assert result["ok"] is True
        signal_row = seeded_backend.sheets["Network Signals"][1]
        assert signal_row[5] == "dismissed"

    def test_out_of_range(self, seeded_backend):
        from openclaw_crm.network import dismiss_signal
        result = dismiss_signal(99)
        assert result["ok"] is False

    def test_header_row(self, seeded_backend):
        from openclaw_crm.network import dismiss_signal
        result = dismiss_signal(1)
        assert result["ok"] is False


class TestGetNetworkTree:
    def test_full_tree(self, seeded_backend):
        from openclaw_crm.network import get_network_tree
        tree = get_network_tree()
        assert "Acme Corp" in tree  # Beta referred by Acme
        assert "Beta Inc" in tree  # Delta referred by Beta

    def test_with_root(self, seeded_backend):
        from openclaw_crm.network import get_network_tree
        tree = get_network_tree(root="Acme Corp")
        assert "Acme Corp" in tree
        assert len(tree) == 1
        assert any(c["client"] == "Beta Inc" for c in tree["Acme Corp"])

    def test_nonexistent_root(self, seeded_backend):
        from openclaw_crm.network import get_network_tree
        tree = get_network_tree(root="Nobody")
        assert tree == {"Nobody": []}

    def test_empty_pipeline(self, mock_backend):
        from openclaw_crm.network import get_network_tree
        tree = get_network_tree()
        assert tree == {}


class TestGetNetworkValue:
    def test_with_referrals(self, seeded_backend):
        from openclaw_crm.network import get_network_value
        val = get_network_value("Acme Corp")
        assert val["client"] == "Acme Corp"
        assert val["direct_value"] == 5000.0  # Acme's own budget
        assert val["network_value"] == 10000.0  # Beta referred by Acme
        assert val["total"] == 15000.0

    def test_without_referrals(self, seeded_backend):
        from openclaw_crm.network import get_network_value
        val = get_network_value("Gamma LLC")
        assert val["direct_value"] == 8000.0
        assert val["network_value"] == 0.0

    def test_case_insensitive(self, seeded_backend):
        from openclaw_crm.network import get_network_value
        val = get_network_value("acme corp")
        assert val["direct_value"] == 5000.0

    def test_nonexistent_client(self, seeded_backend):
        from openclaw_crm.network import get_network_value
        val = get_network_value("Nobody")
        assert val["total"] == 0.0


class TestCheckCompetitorGuard:
    def test_allows_new(self, seeded_backend):
        from openclaw_crm.network import check_competitor_guard
        assert check_competitor_guard("BrandNewCo", "Acme Corp") is True

    def test_blocks_existing_pipeline(self, seeded_backend):
        from openclaw_crm.network import check_competitor_guard
        # Beta Inc is in "proposal" stage — should be blocked
        assert check_competitor_guard("Beta Inc", "Someone") is False

    def test_case_insensitive(self, seeded_backend):
        from openclaw_crm.network import check_competitor_guard
        assert check_competitor_guard("beta inc", "Someone") is False

    def test_allows_lead_stage(self, seeded_backend):
        from openclaw_crm.network import check_competitor_guard
        # Delta Co is "lead" — not in (won, negotiation, proposal), so allowed
        assert check_competitor_guard("Delta Co", "Someone") is True
