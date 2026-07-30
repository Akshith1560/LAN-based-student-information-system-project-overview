import sqlite3

connection = sqlite3.connect('database.db')

with open('schema.sql') as f:
    connection.executescript(f.read())

cur = connection.cursor()

cur.execute("INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)",
            ('S2023001', 'John', 'Doe', 'john.doe@example.com', 'Computer Science', 1)
            )

cur.execute("INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)",
            ('S2023002', 'Jane', 'Smith', 'jane.smith@example.com', 'Information Technology', 2)
            )

connection.commit()
connection.close()

print("Database initialized successfully.")
