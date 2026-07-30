import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
# Generate a secret key if not set in env (for production use real env var)
app.secret_key = os.environ.get('SECRET_KEY', 'super_secret_lan_key_dev_only')

# Configuration for Admin (In production, load this from DB or Env Vars)
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
# The hash for 'password'. In production, you would never hardcode this, but create an admin setup script.
ADMIN_PASSWORD_HASH = os.environ.get('ADMIN_PASSWORD_HASH', generate_password_hash('password'))

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    query = request.args.get('search', '')
    conn = get_db_connection()
    if query:
        students = conn.execute(
            'SELECT * FROM students WHERE first_name LIKE ? OR last_name LIKE ? OR student_id LIKE ?',
            (f'%{query}%', f'%{query}%', f'%{query}%')
        ).fetchall()
    else:
        students = conn.execute('SELECT * FROM students').fetchall()
    conn.close()
    return render_template('index.html', students=students, search=query)

@app.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == ADMIN_USERNAME and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session['admin_logged_in'] = True
            flash('Successfully logged in as Admin.', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin_logged_in', None)
    flash('Successfully logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/add', methods=('GET', 'POST'))
def add():
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.', 'danger')
        return redirect(url_for('login'))

    if request.method == 'POST':
        student_id = request.form['student_id']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        course = request.form['course']
        year_level = request.form['year_level']

        if not student_id or not first_name or not last_name:
            flash('Student ID, First Name, and Last Name are required.', 'warning')
        else:
            conn = get_db_connection()
            try:
                conn.execute(
                    'INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)',
                    (student_id, first_name, last_name, email, course, year_level)
                )
                conn.commit()
                flash('Student added successfully.', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash(f'Student ID {student_id} already exists.', 'danger')
            finally:
                conn.close()

    return render_template('form.html', action='Add', student=None)

@app.route('/edit/<int:id>', methods=('GET', 'POST'))
def edit(id):
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    student = conn.execute('SELECT * FROM students WHERE id = ?', (id,)).fetchone()

    if student is None:
        flash('Student not found.', 'warning')
        return redirect(url_for('index'))

    if request.method == 'POST':
        student_id = request.form['student_id']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        course = request.form['course']
        year_level = request.form['year_level']

        if not student_id or not first_name or not last_name:
            flash('Student ID, First Name, and Last Name are required.', 'warning')
        else:
            try:
                conn.execute(
                    'UPDATE students SET student_id = ?, first_name = ?, last_name = ?, email = ?, course = ?, year_level = ? WHERE id = ?',
                    (student_id, first_name, last_name, email, course, year_level, id)
                )
                conn.commit()
                flash('Student updated successfully.', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash(f'Student ID {student_id} already exists or error occurred.', 'danger')

    conn.close()
    return render_template('form.html', action='Edit', student=student)

@app.route('/attendance')
def attendance_list():
    conn = get_db_connection()
    # Join attendance with students to get names
    attendance_records = conn.execute('''
        SELECT a.id, a.date, a.status, s.first_name, s.last_name, s.student_id
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        ORDER BY a.date DESC
    ''').fetchall()
    conn.close()
    return render_template('attendance.html', records=attendance_records)

@app.route('/marks')
def marks_list():
    conn = get_db_connection()
    # Join marks with students to get names
    marks_records = conn.execute('''
        SELECT m.id, m.subject, m.score, m.max_score, s.first_name, s.last_name, s.student_id
        FROM marks m
        JOIN students s ON m.student_id = s.id
        ORDER BY s.last_name ASC
    ''').fetchall()
    conn.close()
    return render_template('marks.html', records=marks_records)


@app.route('/delete/<int:id>', methods=('POST',))
def delete(id):
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    student = conn.execute('SELECT * FROM students WHERE id = ?', (id,)).fetchone()

    if student is None:
        flash('Student not found.', 'warning')
    else:
        # Cascade delete attendance and marks manually
        conn.execute('DELETE FROM attendance WHERE student_id = ?', (id,))
        conn.execute('DELETE FROM marks WHERE student_id = ?', (id,))
        conn.execute('DELETE FROM students WHERE id = ?', (id,))
        conn.commit()
        flash('Student deleted successfully.', 'success')

    conn.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Listen on all available IP addresses on port 5000
    app.run(host='0.0.0.0', port=5000, debug=True)
