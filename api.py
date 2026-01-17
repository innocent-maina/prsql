#!/usr/bin/env python3
"""
api.py - FastAPI wrapper for prsql educational RDBMS

This module exposes the prsql database functionality over HTTP using FastAPI.
Each SQL command type has its own endpoint for clarity and proper typing.

Usage:
    uvicorn api:app --reload

Endpoints:
    POST /create - Execute CREATE TABLE statements
    POST /insert - Execute INSERT statements
    POST /select - Execute SELECT statements
    POST /update - Execute UPDATE statements
    POST /delete - Execute DELETE statements
    GET  /health - Health check endpoint
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import sys

# Import the prsql components
from models import Database
from executor import Executor
from parser import Parser


# ============================================================================
# PYDANTIC MODELS (Request/Response Schemas)
# ============================================================================

class QueryRequest(BaseModel):
    """Request schema for SQL queries"""
    sql: str = Field(..., description="SQL statement to execute", example="SELECT * FROM projects;")

    class Config:
        json_schema_extra = {
            "example": {
                "sql": "SELECT * FROM projects WHERE status = 'active';"
            }
        }


class QueryResponse(BaseModel):
    """Response schema for query results"""
    columns: Optional[List[str]] = Field(None, description="Column names (for SELECT queries)")
    rows: Optional[List[Dict[str, Any]]] = Field(None, description="Result rows as list of dictionaries")
    row_count: Optional[int] = Field(None, description="Number of rows affected/returned")
    message: Optional[str] = Field(None, description="Success or informational message")
    success: bool = Field(True, description="Whether the operation succeeded")

    class Config:
        json_schema_extra = {
            "example": {
                "columns": ["id", "name", "status"],
                "rows": [
                    {"id": 1, "name": "Website Redesign", "status": "active"},
                    {"id": 2, "name": "Mobile App", "status": "planning"}
                ],
                "row_count": 2,
                "message": "Query executed successfully",
                "success": True
            }
        }


class ErrorResponse(BaseModel):
    """Response schema for errors"""
    success: bool = Field(False, description="Always false for errors")
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Additional error details")

    class Config:
        json_schema_extra = {
            "example": {
                "success": False,
                "error": "Table 'users' already exists",
                "detail": None
            }
        }


class HealthResponse(BaseModel):
    """Response schema for health check"""
    status: str = Field("ok", description="Service status")
    database_tables: int = Field(..., description="Number of tables in database")
    version: str = Field("1.0.0", description="API version")


# ============================================================================
# FASTAPI APP & DATABASE INITIALIZATION
# ============================================================================

app = FastAPI(
    title="prsql API",
    description="Educational RDBMS API - A REST interface for the prsql in-memory database",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware to allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize single shared database and executor instance
database = Database()
executor = Executor(database)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def parse_table_output(output: str) -> QueryResponse:
    """
    Parse the text table output from executor into structured JSON.

    The executor returns formatted text tables like:
        id | name | status
        ---+------+-------
        1  | foo  | bar

        2 row(s) returned

    We need to convert this into structured rows and columns.
    """
    lines = output.strip().split('\n')

    # Check if this is a simple message (no table data)
    if not any('|' in line for line in lines):
        # Extract row count if present
        row_count = None
        for line in lines:
            if 'row(s)' in line or 'row(s) returned' in line:
                try:
                    row_count = int(line.split()[0])
                except (ValueError, IndexError):
                    pass

        return QueryResponse(
            message=output.strip(),
            row_count=row_count,
            success=True
        )

    # Parse table format
    try:
        # Find header line (contains column names separated by |)
        header_line = None
        separator_line_idx = None

        for i, line in enumerate(lines):
            if '|' in line and '-+-' not in line:
                header_line = line
                # Next line should be separator
                if i + 1 < len(lines) and '-+-' in lines[i + 1]:
                    separator_line_idx = i + 1
                break

        if not header_line or separator_line_idx is None:
            # No table found, return as message
            return QueryResponse(message=output.strip(), success=True)

        # Extract column names
        columns = [col.strip() for col in header_line.split('|')]

        # Extract data rows (after separator, before row count)
        rows = []
        for i in range(separator_line_idx + 1, len(lines)):
            line = lines[i].strip()

            # Stop at row count line or empty line
            if not line or 'row(s)' in line or 'No rows found' in line:
                break

            if '|' in line:
                values = [val.strip() for val in line.split('|')]
                # Convert to dictionary
                row_dict = {}
                for col_idx, col_name in enumerate(columns):
                    if col_idx < len(values):
                        # Try to convert to int if possible
                        val = values[col_idx]
                        try:
                            row_dict[col_name] = int(val)
                        except ValueError:
                            row_dict[col_name] = val
                rows.append(row_dict)

        # Extract row count from last line
        row_count = len(rows)
        for line in reversed(lines):
            if 'row(s)' in line:
                try:
                    row_count = int(line.split()[0])
                except (ValueError, IndexError):
                    pass
                break

        return QueryResponse(
            columns=columns,
            rows=rows,
            row_count=row_count,
            message=f"{row_count} row(s) returned",
            success=True
        )

    except Exception as e:
        # If parsing fails, return raw output
        return QueryResponse(
            message=output.strip(),
            success=True
        )


def execute_sql(sql: str) -> QueryResponse:
    """
    Execute a SQL statement and return structured response.

    Args:
        sql: SQL statement to execute

    Returns:
        QueryResponse with results or error information

    Raises:
        HTTPException: On execution errors
    """
    # Execute the SQL statement
    output = executor.execute(sql)

    # Check if output indicates an error
    if output.startswith("Error:"):
        raise HTTPException(
            status_code=400,
            detail=output.replace("Error: ", "")
        )

    # Parse and structure the output
    return parse_table_output(output)


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/", tags=["Info"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": "prsql API",
        "description": "Educational RDBMS REST API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "create": "/create",
            "insert": "/insert",
            "select": "/select",
            "update": "/update",
            "delete": "/delete",
            "docs": "/docs"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Health check endpoint.

    Returns the API status and number of tables in the database.
    """
    return HealthResponse(
        status="ok",
        database_tables=len(database.tables),
        version="1.0.0"
    )


@app.post("/create", response_model=QueryResponse, tags=["SQL Operations"])
async def create_table(request: QueryRequest):
    """
    Execute a CREATE TABLE statement.

    Example request:
    ```json
    {
        "sql": "CREATE TABLE projects (id INT PRIMARY KEY, name TEXT, status TEXT);"
    }
    ```

    Returns:
        QueryResponse with success message

    Raises:
        HTTPException: If table already exists or syntax error
    """
    # Validate that this is a CREATE statement
    sql_upper = request.sql.strip().upper()
    if not sql_upper.startswith("CREATE"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint only accepts CREATE TABLE statements"
        )

    return execute_sql(request.sql)


@app.post("/insert", response_model=QueryResponse, tags=["SQL Operations"])
async def insert_row(request: QueryRequest):
    """
    Execute an INSERT statement.

    Example request:
    ```json
    {
        "sql": "INSERT INTO projects VALUES (1, 'Website Redesign', 'active');"
    }
    ```

    Returns:
        QueryResponse with success message and row count

    Raises:
        HTTPException: If constraint violation or table doesn't exist
    """
    # Validate that this is an INSERT statement
    sql_upper = request.sql.strip().upper()
    if not sql_upper.startswith("INSERT"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint only accepts INSERT statements"
        )

    return execute_sql(request.sql)


@app.post("/select", response_model=QueryResponse, tags=["SQL Operations"])
async def select_rows(request: QueryRequest):
    """
    Execute a SELECT statement.

    Example request:
    ```json
    {
        "sql": "SELECT * FROM projects WHERE status = 'active';"
    }
    ```

    Returns:
        QueryResponse with columns, rows, and row count

    Raises:
        HTTPException: If table doesn't exist or syntax error
    """
    # Validate that this is a SELECT statement
    sql_upper = request.sql.strip().upper()
    if not sql_upper.startswith("SELECT"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint only accepts SELECT statements"
        )

    return execute_sql(request.sql)


@app.post("/update", response_model=QueryResponse, tags=["SQL Operations"])
async def update_rows(request: QueryRequest):
    """
    Execute an UPDATE statement.

    Example request:
    ```json
    {
        "sql": "UPDATE projects SET status = 'completed' WHERE id = 1;"
    }
    ```

    Returns:
        QueryResponse with success message and row count

    Raises:
        HTTPException: If table doesn't exist or constraint violation
    """
    # Validate that this is an UPDATE statement
    sql_upper = request.sql.strip().upper()
    if not sql_upper.startswith("UPDATE"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint only accepts UPDATE statements"
        )

    return execute_sql(request.sql)


@app.post("/delete", response_model=QueryResponse, tags=["SQL Operations"])
async def delete_rows(request: QueryRequest):
    """
    Execute a DELETE statement.

    Example request:
    ```json
    {
        "sql": "DELETE FROM projects WHERE id = 1;"
    }
    ```

    Returns:
        QueryResponse with success message and row count

    Raises:
        HTTPException: If table doesn't exist or syntax error
    """
    # Validate that this is a DELETE statement
    sql_upper = request.sql.strip().upper()
    if not sql_upper.startswith("DELETE"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint only accepts DELETE statements"
        )

    return execute_sql(request.sql)


# ============================================================================
# ADDITIONAL UTILITY ENDPOINTS
# ============================================================================

@app.get("/tables", tags=["Database Info"])
async def list_tables():
    """
    List all tables in the database.

    Returns:
        Dictionary with table names and their schemas
    """
    tables_info = {}
    for table_name, table in database.tables.items():
        tables_info[table_name] = {
            "columns": [
                {
                    "name": col.name,
                    "type": col.data_type,
                    "primary_key": col.is_primary_key,
                    "unique": col.is_unique
                }
                for col in table.columns
            ],
            "row_count": len(table.rows),
            "indexes": list(table.indexes.keys())
        }

    return {
        "tables": tables_info,
        "table_count": len(database.tables)
    }


@app.get("/tables/{table_name}", tags=["Database Info"])
async def get_table_info(table_name: str):
    """
    Get detailed information about a specific table.

    Args:
        table_name: Name of the table

    Returns:
        Table schema and statistics

    Raises:
        HTTPException: If table doesn't exist
    """
    if not database.table_exists(table_name):
        raise HTTPException(
            status_code=404,
            detail=f"Table '{table_name}' does not exist"
        )

    table = database.get_table(table_name)

    return {
        "name": table.name,
        "columns": [
            {
                "name": col.name,
                "type": col.data_type,
                "primary_key": col.is_primary_key,
                "unique": col.is_unique
            }
            for col in table.columns
        ],
        "row_count": len(table.rows),
        "indexes": list(table.indexes.keys()),
        "sample_rows": table.rows[:5]  # First 5 rows as sample
    }


@app.delete("/tables/{table_name}", tags=["Database Info"])
async def drop_table(table_name: str):
    """
    Drop (delete) a table from the database.

    Args:
        table_name: Name of the table to drop

    Returns:
        Success message

    Raises:
        HTTPException: If table doesn't exist
    """
    if not database.table_exists(table_name):
        raise HTTPException(
            status_code=404,
            detail=f"Table '{table_name}' does not exist"
        )

    del database.tables[table_name]

    return {
        "success": True,
        "message": f"Table '{table_name}' dropped successfully"
    }


# ============================================================================
# ERROR HANDLERS
# ============================================================================

from fastapi.responses import JSONResponse

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom error handler for HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }
    )


# ============================================================================
# MAIN (for direct execution)
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    print("=" * 60)
    print("Starting prsql API server")
    print("=" * 60)
    print("API Documentation: http://localhost:8000/docs")
    print("ReDoc Documentation: http://localhost:8000/redoc")
    print("Health Check: http://localhost:8000/health")
    print("=" * 60)

    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
