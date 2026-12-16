"""Final bounded candidate; production entrypoint, no test-specific routing."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0, str(HERE))
from candidate_support import construct

def create_runner(model_id):
    return construct(model_id, 'rope', HERE)
