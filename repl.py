"""
repl.py - Interactive REPL (Read-Eval-Print Loop)

Provides a command-line interface for interacting with prsql.

Usage:
    python repl.py
"""

from models import Database
from executor import Executor


def run_repl():
    """
    Interactive REPL for prsql.

    Features:
    - Multi-line SQL support (commands end with ';')
    - EXIT/QUIT to exit
    - Formatted output
    - Error handling
    """
    database = Database()
    executor = Executor(database)

    print("=" * 60)
    print("Welcome to prsql - An Educational RDBMS")
    print("=" * 60)
    print("Type SQL commands ending with ';'")
    print("Type 'EXIT' or 'QUIT' to exit")
    print("=" * 60)
    print()

    buffer = ""

    while True:
        try:
            # Show different prompt for multi-line input
            if buffer:
                line = input("    -> ")
            else:
                line = input("prsql> ")

            # Check for exit commands
            if line.strip().upper() in ("EXIT", "QUIT", "EXIT;", "QUIT;"):
                print("Goodbye!")
                break

            buffer += " " + line

            # Execute when we see a semicolon
            if ";" in buffer:
                sql = buffer.strip()
                if sql.endswith(";"):
                    sql = sql[:-1]  # Remove semicolon

                result = executor.execute(sql)
                print(result)
                print()

                buffer = ""

        except KeyboardInterrupt:
            print("\nUse EXIT or QUIT to exit")
            buffer = ""
        except EOFError:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {str(e)}")
            buffer = ""


if __name__ == "__main__":
    run_repl()
