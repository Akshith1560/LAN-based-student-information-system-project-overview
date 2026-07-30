import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash
import os

app = Flask(__name__)
app.secret_key = 'super_secret_lan_key' # In a real application, use a random secret key

# Configuration for Admin
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'password' # In a real application, use hashed passwords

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

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            flash('Successfully logged in as Admin.')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin_logged_in', None)
    flash('Successfully logged out.')
    return redirect(url_for('index'))

@app.route('/add', methods=('GET', 'POST'))
def add():
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.')
        return redirect(url_for('login'))

    if request.method == 'POST':
        student_id = request.form['student_id']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        course = request.form['course']
        year_level = request.form['year_level']

        if not student_id or not first_name or not last_name:
            flash('Student ID, First Name, and Last Name are required.')
        else:
            conn = get_db_connection()
            try:
                conn.execute(
                    'INSERT INTO students (student_id, first_name, last_name, email, course, year_level) VALUES (?, ?, ?, ?, ?, ?)',
                    (student_id, first_name, last_name, email, course, year_level)
                )
                conn.commit()
                flash('Student added successfully.')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash(f'Student ID {student_id} already exists.')
            finally:
                conn.close()

    return render_template('form.html', action='Add', student=None)

@app.route('/edit/<int:id>', methods=('GET', 'POST'))
def edit(id):
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.')
        return redirect(url_for('login'))

    conn = get_db_connection()
    student = conn.execute('SELECT * FROM students WHERE id = ?', (id,)).fetchone()

    if student is None:
        flash('Student not found.')
        return redirect(url_for('index'))

    if request.method == 'POST':
        student_id = request.form['student_id']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        course = request.form['course']
        year_level = request.form['year_level']

        if not student_id or not first_name or not last_name:
            flash('Student ID, First Name, and Last Name are required.')
        else:
            try:
                conn.execute(
                    'UPDATE students SET student_id = ?, first_name = ?, last_name = ?, email = ?, course = ?, year_level = ? WHERE id = ?',
                    (student_id, first_name, last_name, email, course, year_level, id)
                )
                conn.commit()
                flash('Student updated successfully.')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash(f'Student ID {student_id} already exists or error occurred.')

    conn.close()
    return render_template('form.html', action='Edit', student=student)

@app.route('/delete/<int:id>', methods=('POST',))
def delete(id):
    if not session.get('admin_logged_in'):
        flash('Unauthorized. Admin access required.')
        return redirect(url_for('login'))

    conn = get_db_connection()
    student = conn.execute('SELECT * FROM students WHERE id = ?', (id,)).fetchone()

    if student is None:
        flash('Student not found.')
    else:
        conn.execute('DELETE FROM students WHERE id = ?', (id,))
        conn.commit()
        flash('Student deleted successfully.')

    conn.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Listen on all available IP addresses on port 5000
    app.run(host='0.0.0.0', port=5000, debug=True)
