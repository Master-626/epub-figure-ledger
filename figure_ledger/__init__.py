"""EPUB Figure Ledger: inert, local cross-edition figure occurrence review."""
from .epub import LedgerError
from .engine import compare, apply_decisions, read_decisions
__version__ = "1.0.0"
__all__ = ["compare","apply_decisions","read_decisions","LedgerError","__version__"]
