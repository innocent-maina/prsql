"""
prsql - Educational In-Memory Relational Database Engine

Package structure:
    models.py    - Core data structures (Column, Index, Table, Database)
    parser.py    - SQL parser
    executor.py  - Query executor
    repl.py      - Interactive REPL
"""

from models import Column, Index, Table, Database
from parser import Parser
from executor import Executor

__version__ = "1.0.0"
__all__ = [
    "Column",
    "Index",
    "Table",
    "Database",
    "Parser",
    "Executor"
]
