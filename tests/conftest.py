"""Shared fixtures for openclaw-crm tests."""
from __future__ import annotations
import pytest
from openclaw_crm.sheets import SheetsBackend, SheetResult, set_backend

PIPELINE_HEADERS = [
    "Client", "Contact", "Source", "Stage", "Budget", "Rate Type",
    "Service", "First Contact", "Last Contact", "Next Action",
    "Due Date", "Notes", "Slack Channel", "Proposal Link",
    "Owner", "Upwork URL", "Probability",
    "Referred By", "Network Parent", "Network Notes", "Signal Date",
]

SIGNAL_HEADERS = [
    "Timestamp", "Source Client", "Channel",
    "Signal Text", "Mentioned Company", "Status",
]

SAMPLE_DEALS = [
    ["Acme Corp", "alice@acme.com", "upwork", "qualifying", "5000", "fixed",
     "Web Dev", "2025-01-01", "2025-06-01", "Follow up", "2025-07-01",
     "Good lead", "#acme", "", "atlas", "", "0.25",
     "", "", "", ""],
    ["Beta Inc", "bob@beta.com", "network", "proposal", "10000", "hourly",
     "API", "2025-02-01", "2025-02-15", "Send proposal", "2025-03-01",
     "Referred", "#beta", "", "atlas", "", "0.5",
     "Acme Corp", "Acme Corp", "Via Alice", "2025-02-01"],
    ["Gamma LLC", "carol@gamma.com", "upwork", "won", "8000", "fixed",
     "Design", "2024-06-01", "2024-12-01", "", "",
     "Completed", "#gamma", "", "atlas", "", "1.0",
     "", "", "", ""],
    ["Delta Co", "dave@delta.com", "network", "lead", "3000", "fixed",
     "Consulting", "2025-01-15", "2025-01-20", "Qualify", "",
     "", "#delta", "", "atlas", "", "0.1",
     "Beta Inc", "Beta Inc", "Bob intro", "2025-01-15"],
]

SAMPLE_SIGNALS = [
    ["2025-03-01T10:00:00", "Acme Corp", "#general",
     "Heard Omega needs a website", "Omega Ltd", "new"],
    ["2025-03-02T11:00:00", "Beta Inc", "#sales",
     "Sigma is looking for API help", "Sigma Co", "promoted"],
    ["2025-03-03T12:00:00", "Gamma LLC", "#random",
     "Theta mentioned needing design work", "Theta Inc", "new"],
]


class MockBackend(SheetsBackend):
    """In-memory backend for testing."""

    def __init__(self):
        self.sheets: dict[str, list[list[str]]] = {}

    def _resolve_sheet(self, range_: str) -> str:
        if "!" in range_:
            sheet = range_.split("!")[0].strip("'")
        else:
            sheet = "Pipeline"
        return sheet

    def read(self, spreadsheet_id: str, range_: str) -> SheetResult:
        sheet = self._resolve_sheet(range_)
        data = self.sheets.get(sheet, [])
        return SheetResult(success=True, data={"values": data} if data else {})

    def append(self, spreadsheet_id: str, range_: str, values: list[list[str]]) -> SheetResult:
        sheet = self._resolve_sheet(range_)
        if sheet not in self.sheets:
            self.sheets[sheet] = []
        for row in values:
            self.sheets[sheet].append(row)
        return SheetResult(success=True, data={"updates": {"updatedRows": len(values)}})

    def update(self, spreadsheet_id: str, range_: str, values: list[list[str]]) -> SheetResult:
        sheet = self._resolve_sheet(range_)
        # Parse row number from range like "Pipeline!A5:U5"
        if "!" in range_:
            cell_part = range_.split("!")[1]
            import re
            match = re.search(r"(\d+)", cell_part)
            if match:
                row_num = int(match.group(1)) - 1  # 0-indexed
                if sheet in self.sheets and row_num < len(self.sheets[sheet]):
                    self.sheets[sheet][row_num] = values[0]
        return SheetResult(success=True, data={"updates": {"updatedRows": 1}})


@pytest.fixture
def mock_backend(monkeypatch):
    """Empty MockBackend."""
    monkeypatch.setenv("CRM_SPREADSHEET_ID", "test-sheet-id")
    backend = MockBackend()
    set_backend(backend)
    return backend


@pytest.fixture
def seeded_backend(mock_backend):
    """MockBackend pre-loaded with sample data."""
    mock_backend.sheets["Pipeline"] = [PIPELINE_HEADERS] + [row[:] for row in SAMPLE_DEALS]
    mock_backend.sheets["Network Signals"] = [SIGNAL_HEADERS] + [row[:] for row in SAMPLE_SIGNALS]
    return mock_backend
