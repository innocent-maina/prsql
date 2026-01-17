"""
executor.py - Query Executor (FIXED)

Executes parsed SQL commands against the database.
Now includes WHERE clause support for JOIN queries.
"""

from typing import List, Dict, Any
from models import Database, Table
from parser import Parser


class Executor:
    """
    Executes parsed SQL commands.

    Responsibilities:
    - Route commands to appropriate handlers
    - Execute database operations
    - Format results for display
    - Handle errors gracefully

    Attributes:
        database: The Database instance to operate on
    """

    def __init__(self, database: Database):
        self.database = database

    def execute(self, sql: str) -> str:
        """
        Execute a SQL statement and return result message.

        Args:
            sql: SQL statement to execute

        Returns:
            Formatted result string

        Note:
            Errors are caught and returned as "Error: <message>" strings
        """
        tokens = Parser.tokenize(sql)

        if not tokens:
            return ""

        command = tokens[0].upper()

        try:
            if command == "CREATE":
                return self._execute_create_table(tokens)
            elif command == "INSERT":
                return self._execute_insert(tokens)
            elif command == "SELECT":
                return self._execute_select(tokens)
            elif command == "UPDATE":
                return self._execute_update(tokens)
            elif command == "DELETE":
                return self._execute_delete(tokens)
            else:
                return f"Unknown command: {command}"
        except Exception as e:
            return f"Error: {str(e)}"

    def _execute_create_table(self, tokens: List[str]) -> str:
        """Execute CREATE TABLE command"""
        table_name, columns = Parser.parse_create_table(tokens)
        self.database.create_table(table_name, columns)
        return f"Table '{table_name}' created successfully"

    def _execute_insert(self, tokens: List[str]) -> str:
        """
        Execute INSERT command.

        Steps:
        1. Parse INSERT statement to get table name and values
        2. Get table from database
        3. Map values to column names
        4. Insert row (triggers validation and index updates)
        """
        table_name, values = Parser.parse_insert(tokens)
        table = self.database.get_table(table_name)

        # Create row dict by mapping values to column names
        row = {col.name: values[i] for i, col in enumerate(table.columns)}
        table.insert(row)

        return f"1 row inserted into '{table_name}'"

    def _execute_select(self, tokens: List[str]) -> str:
        """
        Execute SELECT command.

        Handles both simple SELECT and SELECT with JOIN.
        """
        parsed = Parser.parse_select(tokens)

        # Handle JOIN
        if parsed['join_table']:
            return self._execute_join(parsed)

        # Simple SELECT
        table = self.database.get_table(parsed['from_table'])
        rows = table.select(parsed['columns'], parsed['where'])

        return self._format_results(parsed['columns'], rows, table)

    def _execute_join(self, parsed: Dict[str, Any]) -> str:
        """
        Execute INNER JOIN with optional WHERE clause.

        Two join strategies:
        1. Index nested loop join (if right table has index on join column)
        2. Standard nested loop join (fallback)

        Args:
            parsed: Parsed SELECT statement with join information

        Returns:
            Formatted result table
        """
        left_table = self.database.get_table(parsed['from_table'])
        right_table = self.database.get_table(parsed['join_table'])

        join_cond = parsed['join_condition']
        left_col = join_cond['left_column']
        right_col = join_cond['right_column']

        # Strategy 1: Index nested loop join
        # If right table has an index on join column, use it for O(1) lookups
        if right_col in right_table.indexes:
            result_rows = []
            for left_row in left_table.rows:
                join_value = left_row[left_col]
                # O(1) index lookup instead of O(n) scan
                right_indices = right_table.indexes[right_col].lookup(join_value)
                for right_idx in right_indices:
                    right_row = right_table.rows[right_idx]
                    # Merge rows with table.column prefixes to avoid name conflicts
                    merged = {}
                    for k, v in left_row.items():
                        merged[f"{left_table.name}.{k}"] = v
                    for k, v in right_row.items():
                        merged[f"{right_table.name}.{k}"] = v
                    result_rows.append(merged)
        else:
            # Strategy 2: Standard nested loop join (O(n*m))
            result_rows = []
            for left_row in left_table.rows:
                for right_row in right_table.rows:
                    if left_row[left_col] == right_row[right_col]:
                        merged = {}
                        for k, v in left_row.items():
                            merged[f"{left_table.name}.{k}"] = v
                        for k, v in right_row.items():
                            merged[f"{right_table.name}.{k}"] = v
                        result_rows.append(merged)

        # Apply WHERE clause if present (FIXED - was missing)
        if parsed['where']:
            col_name, value = parsed['where']
            result_rows = [row for row in result_rows if row.get(col_name) == value]

        # Format output
        if not result_rows:
            return "No rows found"

        # Determine columns to display
        if parsed['columns'] == ['*']:
            display_cols = sorted(result_rows[0].keys())
        else:
            display_cols = parsed['columns']

        # Build result table
        col_widths = {col: len(col) for col in display_cols}
        for row in result_rows:
            for col in display_cols:
                col_widths[col] = max(col_widths[col], len(str(row.get(col, ''))))

        # Header
        header = " | ".join(col.ljust(col_widths[col]) for col in display_cols)
        separator = "-+-".join("-" * col_widths[col] for col in display_cols)

        # Rows
        rows_str = []
        for row in result_rows:
            rows_str.append(" | ".join(str(row.get(col, '')).ljust(col_widths[col]) for col in display_cols))

        return f"{header}\n{separator}\n" + "\n".join(rows_str) + f"\n\n{len(result_rows)} row(s) returned"

    def _execute_update(self, tokens: List[str]) -> str:
        """Execute UPDATE command"""
        table_name, set_clause, where_clause = Parser.parse_update(tokens)
        table = self.database.get_table(table_name)
        count = table.update(set_clause, where_clause)
        return f"{count} row(s) updated"

    def _execute_delete(self, tokens: List[str]) -> str:
        """Execute DELETE command"""
        table_name, where_clause = Parser.parse_delete(tokens)
        table = self.database.get_table(table_name)
        count = table.delete(where_clause)
        return f"{count} row(s) deleted"

    def _format_results(
        self,
        columns: List[str],
        rows: List[Dict[str, Any]],
        table: Table
    ) -> str:
        """
        Format SELECT results as a text table.

        Args:
            columns: Columns to display
            rows: Result rows
            table: Source table (for schema info)

        Returns:
            Formatted ASCII table

        Example output:
            id | name             | status
            ---+------------------+--------
            1  | Website Redesign | active
            2  | Mobile App       | planning

            2 row(s) returned
        """
        if not rows:
            return "No rows found"

        # Determine columns to display
        if columns == ['*']:
            display_cols = [col.name for col in table.columns]
        else:
            display_cols = columns

        # Calculate column widths (max of header width and data width)
        col_widths = {col: len(col) for col in display_cols}
        for row in rows:
            for col in display_cols:
                col_widths[col] = max(col_widths[col], len(str(row.get(col, ''))))

        # Build header
        header = " | ".join(col.ljust(col_widths[col]) for col in display_cols)
        separator = "-+-".join("-" * col_widths[col] for col in display_cols)

        # Build rows
        rows_str = []
        for row in rows:
            rows_str.append(
                " | ".join(str(row.get(col, '')).ljust(col_widths[col]) for col in display_cols)
            )

        return f"{header}\n{separator}\n" + "\n".join(rows_str) + f"\n\n{len(rows)} row(s) returned"
