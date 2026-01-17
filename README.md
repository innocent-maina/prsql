# prsql - Educational In-Memory Database

A minimal relational database engine built in Python to demonstrate core RDBMS concepts.

## 🚀 Quick Start

### 1. Setup Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the API Server

```bash
uvicorn api:app --reload
```

The API will start on http://localhost:8000

### 4. Open the Web Interface

Simply open `index.html` in your browser (double-click it).

### 5. Run SQL Commands

Try these example commands in order:

#### Create a table
```sql
CREATE TABLE projects (id INT PRIMARY KEY, name TEXT, status TEXT);
```

#### Insert data
```sql
INSERT INTO projects VALUES (1, 'Website Redesign', 'active');
INSERT INTO projects VALUES (2, 'Mobile App', 'planning');
```

#### Query data
```sql
SELECT * FROM projects;
```

#### Create a related table
```sql
CREATE TABLE tasks (id INT PRIMARY KEY, project_id INT, title TEXT, completed INT);
```

#### Insert tasks
```sql
INSERT INTO tasks VALUES (1, 1, 'Design mockups', 1);
INSERT INTO tasks VALUES (2, 1, 'Build homepage', 0);
INSERT INTO tasks VALUES (3, 2, 'Research frameworks', 1);
```

#### Join tables
```sql
SELECT * FROM projects JOIN tasks ON projects.id = tasks.project_id;
```

#### Update data
```sql
UPDATE tasks SET completed = 1 WHERE id = 2;
```

#### Delete data
```sql
DELETE FROM tasks WHERE completed = 1;
```

## 📝 Alternative: Command Line REPL

If you prefer the command line:

```bash
python repl.py
```

Then type SQL commands directly:

```
prsql> CREATE TABLE users (id INT PRIMARY KEY, name TEXT);
prsql> INSERT INTO users VALUES (1, 'Alice');
prsql> SELECT * FROM users;
prsql> EXIT;
```

## 📚 Features

- ✅ Dynamic table creation
- ✅ SQL-like queries (CREATE, INSERT, SELECT, UPDATE, DELETE)
- ✅ PRIMARY KEY and UNIQUE constraints
- ✅ Hash-based indexing
- ✅ INNER JOIN support
- ✅ Web interface and REST API
