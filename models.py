"""
models.py - Core database data structures

Contains the fundamental building blocks:
- Column: Metadata for table columns
- Index: Hash-based indexing for fast lookups
- Table: Storage for rows with schema enforcement
- Database: Container managing all tables
"""

from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict


class Column:
    """
    Represents a table column with its metadata.

    Attributes:
        name: Column name
        data_type: Data type (INT or TEXT)
        is_primary_key: Whether this is a primary key
        is_unique: Whether values must be unique
    """

    def __init__(
        self,
        name: str,
        data_type: str,
        is_primary_key: bool = False,
        is_unique: bool = False
    ):
        self.name = name
        self.data_type = data_type.upper()
        self.is_primary_key = is_primary_key
        self.is_unique = is_unique

    def __repr__(self):
        flags = []
        if self.is_primary_key:
            flags.append("PRIMARY KEY")
        if self.is_unique:
            flags.append("UNIQUE")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        return f"{self.name} {self.data_type}{flag_str}"


class Index:
    """
    Hash-based index for O(1) equality lookups.

    Uses a dictionary mapping values to lists of row indices.
    This enables fast WHERE clause evaluation and JOIN operations.

    Example:
        index.data = {
            1: [0, 3],      # Value 1 appears at rows 0 and 3
            2: [1],         # Value 2 appears at row 1
            5: [2]          # Value 5 appears at row 2
        }
    """

    def __init__(self, column_name: str):
        self.column_name = column_name
        # Maps column_value -> list of row indices
        self.data: Dict[Any, List[int]] = defaultdict(list)

    def add(self, value: Any, row_index: int) -> None:
        """Add a value -> row_index mapping to the index"""
        self.data[value].append(row_index)

    def lookup(self, value: Any) -> List[int]:
        """Find all row indices for a given value (O(1) operation)"""
        return self.data.get(value, [])

    def remove(self, value: Any, row_index: int) -> None:
        """Remove a specific row_index for a value"""
        if value in self.data:
            self.data[value] = [idx for idx in self.data[value] if idx != row_index]
            if not self.data[value]:
                del self.data[value]


class Table:
    """
    Represents a database table with schema, rows, and indexes.

    Responsibilities:
    - Store table schema (columns with types and constraints)
    - Store rows as list of dictionaries
    - Maintain indexes for PRIMARY KEY and UNIQUE columns
    - Enforce constraints on insert/update
    - Execute queries (select, update, delete)

    Attributes:
        name: Table name
        columns: List of Column objects defining the schema
        column_map: Dict for O(1) column lookup by name
        rows: List of row dictionaries
        indexes: Dict of column_name -> Index for indexed columns
    """

    def __init__(self, name: str, columns: List[Column]):
        self.name = name
        self.columns = columns
        self.column_map = {col.name: col for col in columns}
        self.rows: List[Dict[str, Any]] = []
        self.indexes: Dict[str, Index] = {}

        # Create indexes for PRIMARY KEY and UNIQUE columns
        for col in columns:
            if col.is_primary_key or col.is_unique:
                self.indexes[col.name] = Index(col.name)

    def get_column(self, name: str) -> Optional[Column]:
        """Get column metadata by name"""
        return self.column_map.get(name)

    def validate_row(self, row: Dict[str, Any]) -> None:
        """
        Validate row data against schema.

        Checks:
        - All columns are present
        - All values match their column's data type

        Raises:
            ValueError: If validation fails
        """
        # Check all columns are present
        for col in self.columns:
            if col.name not in row:
                raise ValueError(f"Missing value for column '{col.name}'")

        # Type validation
        for col_name, value in row.items():
            col = self.column_map[col_name]
            if not self._validate_type(value, col.data_type):
                raise ValueError(
                    f"Invalid type for column '{col_name}': expected {col.data_type}"
                )

    def _validate_type(self, value: Any, expected_type: str) -> bool:
        """Check if value matches expected data type"""
        if expected_type == "INT":
            return isinstance(value, int)
        elif expected_type == "TEXT":
            return isinstance(value, str)
        return False

    def check_constraints(
        self,
        row: Dict[str, Any],
        skip_row_index: Optional[int] = None
    ) -> None:
        """
        Check PRIMARY KEY and UNIQUE constraints.

        Uses indexes to quickly check if a value already exists.

        Args:
            row: Row to validate
            skip_row_index: Row index to skip (used during UPDATE)

        Raises:
            ValueError: If constraint is violated
        """
        for col in self.columns:
            value = row[col.name]

            if col.is_primary_key or col.is_unique:
                # Check if value already exists in index
                existing_indices = self.indexes[col.name].lookup(value)
                # Filter out the row we're updating (if applicable)
                if skip_row_index is not None:
                    existing_indices = [
                        idx for idx in existing_indices if idx != skip_row_index
                    ]

                if existing_indices:
                    constraint_type = "PRIMARY KEY" if col.is_primary_key else "UNIQUE"
                    raise ValueError(
                        f"{constraint_type} constraint violation on column "
                        f"'{col.name}': value '{value}' already exists"
                    )

    def insert(self, row: Dict[str, Any]) -> None:
        """
        Insert a new row into the table.

        Steps:
        1. Validate row against schema
        2. Check constraints (PRIMARY KEY, UNIQUE)
        3. Append row to rows list
        4. Update all relevant indexes

        Args:
            row: Dictionary with column_name -> value

        Raises:
            ValueError: If validation or constraint check fails
        """
        self.validate_row(row)
        self.check_constraints(row)

        row_index = len(self.rows)
        self.rows.append(row)

        # Update indexes
        for col_name, index in self.indexes.items():
            index.add(row[col_name], row_index)

    def select(
        self,
        column_names: List[str],
        where_clause: Optional[Tuple[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Select rows, optionally filtered by WHERE clause.

        Optimization: If WHERE column has an index, use it for O(1) lookup
        instead of O(n) table scan.

        Args:
            column_names: Columns to return (or ['*'] for all)
            where_clause: Optional (column_name, value) tuple for filtering

        Returns:
            List of row dictionaries matching the criteria
        """
        # Determine which rows to scan
        if where_clause:
            col_name, value = where_clause
            # Use index if available (O(1) instead of O(n))
            if col_name in self.indexes:
                row_indices = self.indexes[col_name].lookup(value)
                matching_rows = [self.rows[idx] for idx in row_indices]
            else:
                # Full table scan
                matching_rows = [
                    row for row in self.rows if row.get(col_name) == value
                ]
        else:
            matching_rows = self.rows

        # Project columns
        if column_names == ['*']:
            return matching_rows
        else:
            return [
                {col: row[col] for col in column_names if col in row}
                for row in matching_rows
            ]

    def update(
        self,
        set_clause: Dict[str, Any],
        where_clause: Optional[Tuple[str, Any]] = None
    ) -> int:
        """
        Update rows matching WHERE clause.

        Steps for each matching row:
        1. Create new row with updated values
        2. Validate new row
        3. Check constraints (allowing the current row)
        4. Update indexes
        5. Update the row in storage

        Args:
            set_clause: Dict of column_name -> new_value
            where_clause: Optional (column_name, value) for filtering

        Returns:
            Number of rows updated
        """
        # Find matching rows
        if where_clause:
            col_name, value = where_clause
            if col_name in self.indexes:
                row_indices = self.indexes[col_name].lookup(value)
            else:
                row_indices = [
                    i for i, row in enumerate(self.rows)
                    if row.get(col_name) == value
                ]
        else:
            row_indices = list(range(len(self.rows)))

        updated_count = 0
        for idx in row_indices:
            old_row = self.rows[idx]
            new_row = {**old_row, **set_clause}

            # Validate new row
            self.validate_row(new_row)
            self.check_constraints(new_row, skip_row_index=idx)

            # Update indexes for changed columns
            for col_name in set_clause.keys():
                if col_name in self.indexes:
                    self.indexes[col_name].remove(old_row[col_name], idx)
                    self.indexes[col_name].add(new_row[col_name], idx)

            self.rows[idx] = new_row
            updated_count += 1

        return updated_count

    def delete(self, where_clause: Optional[Tuple[str, Any]] = None) -> int:
        """
        Delete rows matching WHERE clause.

        Note: This is O(n) due to reindexing after deletion.
        A production system would use tombstones or lazy deletion.

        Args:
            where_clause: Optional (column_name, value) for filtering

        Returns:
            Number of rows deleted
        """
        # Find matching rows
        if where_clause:
            col_name, value = where_clause
            if col_name in self.indexes:
                row_indices = self.indexes[col_name].lookup(value)
            else:
                row_indices = [
                    i for i, row in enumerate(self.rows)
                    if row.get(col_name) == value
                ]
        else:
            row_indices = list(range(len(self.rows)))

        # Delete in reverse order to maintain indices
        for idx in sorted(row_indices, reverse=True):
            row = self.rows[idx]
            # Remove from indexes
            for col_name, index in self.indexes.items():
                index.remove(row[col_name], idx)
            # Remove row
            del self.rows[idx]

            # Reindex all rows after this one (expensive!)
            for col_name, index in self.indexes.items():
                # Decrement all indices > idx
                new_data = defaultdict(list)
                for value, indices in index.data.items():
                    new_data[value] = [i - 1 if i > idx else i for i in indices]
                index.data = new_data

        return len(row_indices)


class Database:
    """
    Container for all tables in the database.

    This is the top-level storage abstraction that manages
    the collection of tables.

    Attributes:
        tables: Dict mapping table_name -> Table object
    """

    def __init__(self):
        self.tables: Dict[str, Table] = {}

    def create_table(self, name: str, columns: List[Column]) -> None:
        """
        Create a new table.

        Args:
            name: Table name
            columns: List of Column objects

        Raises:
            ValueError: If table already exists
        """
        if name in self.tables:
            raise ValueError(f"Table '{name}' already exists")
        self.tables[name] = Table(name, columns)

    def get_table(self, name: str) -> Table:
        """
        Get a table by name.

        Args:
            name: Table name

        Returns:
            Table object

        Raises:
            ValueError: If table doesn't exist
        """
        if name not in self.tables:
            raise ValueError(f"Table '{name}' does not exist")
        return self.tables[name]

    def table_exists(self, name: str) -> bool:
        """Check if a table exists"""
        return name in self.tables

    def drop_table(self, name: str) -> None:
        """
        Drop (delete) a table.

        Args:
            name: Table name

        Raises:
            ValueError: If table doesn't exist
        """
        if name not in self.tables:
            raise ValueError(f"Table '{name}' does not exist")
        del self.tables[name]

    def list_tables(self) -> List[str]:
        """Get list of all table names"""
        return list(self.tables.keys())
