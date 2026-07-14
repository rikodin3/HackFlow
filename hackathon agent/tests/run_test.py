import sys
from unittest.mock import MagicMock

# Mock AI framework modules to run tests immediately without compilation overhead
sys.modules['langgraph'] = MagicMock()
sys.modules['langgraph.graph'] = MagicMock()
sys.modules['sentence_transformers'] = MagicMock()
sys.modules['transformers'] = MagicMock()

import pytest
if __name__ == '__main__':
    # Run the test_team_workspace suite
    sys.exit(pytest.main(["-v", "tests/test_team_workspace.py"]))
