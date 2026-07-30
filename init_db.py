import sqlite3
import datetime

connection = sqlite3.connect('database.db')

with open('schema.sql') as f:
    connection.executescript(f.read())

cur = connection.cursor()

# Insert dummy students
cur.execute("INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)",
            ('S2023001', 'John', 'Doe', 'john.doe@example.com', 'Computer Science', 1)
            )

cur.execute("INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)",
            ('S2023002', 'Jane', 'Smith', 'jane.smith@example.com', 'Information Technology', 2)
            )

# Insert dummy attendance
today = datetime.date.today().strftime('%Y-%m-%d')
cur.execute("INSERT INTO attendance (student_id, date, status) VALUES (?, ?, ?)", (1, today, 'Present'))
cur.execute("INSERT INTO attendance (student_id, date, status) VALUES (?, ?, ?)", (2, today, 'Absent'))

# Insert dummy marks
cur.execute("INSERT INTO marks (student_id, subject, score, max_score) VALUES (?, ?, ?, ?)", (1, 'Data Structures', 85.5, 100))
cur.execute("INSERT INTO marks (student_id, subject, score, max_score) VALUES (?, ?, ?, ?)", (1, 'Algorithms', 92.0, 100))
cur.execute("INSERT INTO marks (student_id, subject, score, max_score) VALUES (?, ?, ?, ?)", (2, 'Database Systems', 88.0, 100))


connection.commit()
connection.close()

print("Database initialized successfully.")
