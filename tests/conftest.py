"""Test configuration for pytest."""
import pytest
import sys
import os

# Mock colorama before importing game_engine
import colorama
class MockFore:
    BLACK = ''
    RED = ''
    GREEN = ''
    YELLOW = ''
    BLUE = ''
    MAGENTA = ''
    CYAN = ''
    WHITE = ''
    RESET = ''

class MockStyle:
    RESET_ALL = ''

colorama.Fore = MockFore
colorama.Style = MockStyle

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test configuration
pytest_plugins = []

# Mock screen clearing in tests
@pytest.fixture(autouse=True)
def mock_clear_screen(monkeypatch):
    """Prevent actual screen clearing during tests."""
    def mock_clear():
        pass
    monkeypatch.setattr('os.system', lambda x: None)