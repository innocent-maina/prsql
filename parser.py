"""
parser.py - SQL Parser

Converts SQL strings into structured data that the executor can process.

This is a simple token-based parser, not a full SQL grammar parser.
It handles the minimal SQL subset needed for prsql.

Parsing flow:
    SQL string → tokenize() → parse_xxx() → structured data
"""

from typing import List, Tuple, Dict, Any, Optional
from models import Column


class Parser:
    """
    Simple SQL-like parser.

    Supported statements:
    - CREATE TABLE table_name (col TYPE [constraints], ...)
    - INSERT INTO table_name VALUES (val1, val2, ...)
    - SELECT cols FROM table [JOIN ...] [WHERE ...]
    - UPDATE table SET col=val [WHERE ...]
    - DELETE FROM table [WHERE ...]
    """

    @staticmethod
    def tokenize(sql: str) -> List[str]:
        """
        Split SQL into tokens.

        Handles:
        - Whitespace separation
        - Quoted strings (preserves spaces inside quotes)
        - Special characters: , ( ) ; =

        Args:
            sql: SQL string to tokenize

        Returns:
            List of tokens

        Example:
            "SELECT * FROM users WHERE name = 'John Doe';"
            → ['SELECT', '*', 'FROM', 'users', 'WHERE', 'name', '=', "'John Doe'", ';']
        """
        sql = sql.strip()
        tokens = []
        current_token = ""
        in_quotes = False

        for char in sql:
            if char in ('"', "'"):
                in_quotes = not in_quotes
                current_token += char
            elif char in (' ', '\n', '\t', ',', '(', ')', ';', '=') and not in_quotes:
                if current_token:
                    tokens.append(current_token)
                    current_token = ""
                if char in (',', '(', ')', ';', '='):
                    tokens.append(char)
            else:
                current_token += char

        if current_token:
            tokens.append(current_token)

        return [t for t in tokens if t.strip()]

    @staticmethod
    def parse_create_table(tokens: List[str]) -> Tuple[str, List[Column]]:
        """
        Parse CREATE TABLE statement.

        Expected format:
            CREATE TABLE table_name (
                col1 TYPE [PRIMARY KEY] [UNIQUE],
                col2 TYPE,
                ...
            )

        Args:
            tokens: Tokenized SQL

        Returns:
            Tuple of (table_name, list of Column objects)

        Raises:
            SyntaxError: If SQL syntax is invalid
        """
        if tokens[0].upper() != "CREATE" or tokens[1].upper() != "TABLE":
            raise SyntaxError("Expected CREATE TABLE")

        table_name = tokens[2]

        if tokens[3] != "(":
            raise SyntaxError("Expected '(' after table name")

        # Find matching closing parenthesis
        paren_count = 1
        end_idx = 4
        for i in range(4, len(tokens)):
            if tokens[i] == "(":
                paren_count += 1
            elif tokens[i] == ")":
                paren_count -= 1
                if paren_count == 0:
                    end_idx = i
                    break

        # Parse column definitions
        col_tokens = tokens[4:end_idx]
        columns = []
        i = 0

        while i < len(col_tokens):
            col_name = col_tokens[i]
            col_type = col_tokens[i + 1].upper()
            is_primary_key = False
            is_unique = False

            i += 2

            # Check for constraints
            while i < len(col_tokens) and col_tokens[i] != ",":
                if (col_tokens[i].upper() == "PRIMARY" and
                    i + 1 < len(col_tokens) and
                    col_tokens[i + 1].upper() == "KEY"):
                    is_primary_key = True
                    i += 2
                elif col_tokens[i].upper() == "UNIQUE":
                    is_unique = True
                    i += 1
                else:
                    i += 1

            columns.append(Column(col_name, col_type, is_primary_key, is_unique))

            # Skip comma
            if i < len(col_tokens) and col_tokens[i] == ",":
                i += 1

        return table_name, columns

    @staticmethod
    def parse_insert(tokens: List[str]) -> Tuple[str, List[Any]]:
        """
        Parse INSERT INTO statement.

        Expected format:
            INSERT INTO table_name VALUES (val1, val2, ...)

        Args:
            tokens: Tokenized SQL

        Returns:
            Tuple of (table_name, list of values)

        Raises:
            SyntaxError: If SQL syntax is invalid
        """
        if tokens[0].upper() != "INSERT" or tokens[1].upper() != "INTO":
            raise SyntaxError("Expected INSERT INTO")

        table_name = tokens[2]

        if tokens[3].upper() != "VALUES":
            raise SyntaxError("Expected VALUES")

        if tokens[4] != "(":
            raise SyntaxError("Expected '(' after VALUES")

        # Find values between parentheses
        values = []
        i = 5
        while i < len(tokens) and tokens[i] != ")":
            if tokens[i] != ",":
                value = Parser._parse_value(tokens[i])
                values.append(value)
            i += 1

        return table_name, values

    @staticmethod
    def parse_select(tokens: List[str]) -> Dict[str, Any]:
        """
        Parse SELECT statement.

        Expected format:
            SELECT col1, col2, ... | *
            FROM table
            [JOIN other_table ON table1.col = table2.col]
            [WHERE column = value]

        Args:
            tokens: Tokenized SQL

        Returns:
            Dictionary with parsed components:
            {
                'columns': [...],
                'from_table': str,
                'join_table': str | None,
                'join_condition': {...} | None,
                'where': (col, value) | None
            }

        Raises:
            SyntaxError: If SQL syntax is invalid
        """
        if tokens[0].upper() != "SELECT":
            raise SyntaxError("Expected SELECT")

        result = {
            'columns': [],
            'from_table': None,
            'join_table': None,
            'join_condition': None,
            'where': None
        }

        # Parse column list
        i = 1
        while i < len(tokens) and tokens[i].upper() != "FROM":
            if tokens[i] != ",":
                result['columns'].append(tokens[i])
            i += 1

        # Parse FROM
        i += 1  # Skip FROM
        result['from_table'] = tokens[i]
        i += 1

        # Parse optional JOIN
        if i < len(tokens) and tokens[i].upper() == "JOIN":
            i += 1
            result['join_table'] = tokens[i]
            i += 1

            if i < len(tokens) and tokens[i].upper() == "ON":
                i += 1
                # Parse join condition: table1.col1 = table2.col2
                left_part = tokens[i].split('.')
                i += 1  # Skip =
                i += 1
                right_part = tokens[i].split('.')
                result['join_condition'] = {
                    'left_table': left_part[0],
                    'left_column': left_part[1],
                    'right_table': right_part[0],
                    'right_column': right_part[1]
                }
                i += 1

        # Parse optional WHERE
        if i < len(tokens) and tokens[i].upper() == "WHERE":
            i += 1
            col_name = tokens[i]
            i += 1  # Skip =
            i += 1
            value = Parser._parse_value(tokens[i])
            result['where'] = (col_name, value)

        return result

    @staticmethod
    def parse_update(tokens: List[str]) -> Tuple[str, Dict[str, Any], Optional[Tuple[str, Any]]]:
        """
        Parse UPDATE statement.

        Expected format:
            UPDATE table SET col=value [WHERE col=value]

        Args:
            tokens: Tokenized SQL

        Returns:
            Tuple of (table_name, set_clause_dict, where_clause_tuple)

        Raises:
            SyntaxError: If SQL syntax is invalid
        """
        if tokens[0].upper() != "UPDATE":
            raise SyntaxError("Expected UPDATE")

        table_name = tokens[1]

        if tokens[2].upper() != "SET":
            raise SyntaxError("Expected SET")

        # Parse SET clause
        set_clause = {}
        i = 3
        while i < len(tokens) and tokens[i].upper() != "WHERE":
            col_name = tokens[i]
            i += 1  # Skip =
            i += 1
            value = Parser._parse_value(tokens[i])
            set_clause[col_name] = value
            i += 1
            if i < len(tokens) and tokens[i] == ",":
                i += 1

        # Parse optional WHERE
        where_clause = None
        if i < len(tokens) and tokens[i].upper() == "WHERE":
            i += 1
            col_name = tokens[i]
            i += 1  # Skip =
            i += 1
            value = Parser._parse_value(tokens[i])
            where_clause = (col_name, value)

        return table_name, set_clause, where_clause

    @staticmethod
    def parse_delete(tokens: List[str]) -> Tuple[str, Optional[Tuple[str, Any]]]:
        """
        Parse DELETE statement.

        Expected format:
            DELETE FROM table [WHERE col=value]

        Args:
            tokens: Tokenized SQL

        Returns:
            Tuple of (table_name, where_clause_tuple)

        Raises:
            SyntaxError: If SQL syntax is invalid
        """
        if tokens[0].upper() != "DELETE" or tokens[1].upper() != "FROM":
            raise SyntaxError("Expected DELETE FROM")

        table_name = tokens[2]

        # Parse optional WHERE
        where_clause = None
        if len(tokens) > 3 and tokens[3].upper() == "WHERE":
            col_name = tokens[4]
            # Skip =
            value = Parser._parse_value(tokens[6])
            where_clause = (col_name, value)

        return table_name, where_clause

    @staticmethod
    def _parse_value(token: str) -> Any:
        """
        Convert token to appropriate Python type.

        Rules:
        - Quoted strings → str (remove quotes)
        - Numeric strings → int
        - Everything else → str

        Args:
            token: Token to parse

        Returns:
            Parsed value (int or str)
        """
        # Remove quotes for strings
        if token.startswith('"') or token.startswith("'"):
            return token[1:-1]
        # Try to parse as int
        try:
            return int(token)
        except ValueError:
            return token
