import sys
import os

# Add project root to sys.path so imports like 'utils.*' and 'signals.*' resolve correctly.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
