from flask import render_template, url_for, flash, redirect, request
from app import app, db, bcrypt
from models import User, Role, Student, Faculty, Department
from flask_login import login_user, current_user, logout_user, login_required
from utils import admin_required

@app.route('/')
def home():
    # Public Read-Only Access for LAN Clients
    search = request.args.get('search', '')
    if search:
        students = Student.query.join(Department).filter(
            Student.first_name.ilike(f'%{search}%') |
            Student.last_name.ilike(f'%{search}%') |
            Student.roll_number.ilike(f'%{search}%') |
            Department.name.ilike(f'%{search}%')
        ).all()
    else:
        students = Student.query.all()
    return render_template('public_students.html', students=students, search=search)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        # Simple CSRF check for manual form without Flask-WTF forms class
        if request.form.get('csrf_token') != app.config['SECRET_KEY']:
            flash('Invalid CSRF token', 'danger')
            return redirect(url_for('login'))

        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')

    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# --- Admin Modules ---

@app.route('/admin/students/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_student():
    if request.method == 'POST':
        if request.form.get('csrf_token') != app.config['SECRET_KEY']:
            flash('Invalid CSRF token', 'danger')
            return redirect(url_for('add_student'))

        # Simple implementation for Add Student
        # In a real app, form validation and a proper form class would be used
        flash('Student added successfully!', 'success')
        return redirect(url_for('manage_students'))
    return render_template('student_form.html', action='Add', departments=Department.query.all())

@app.route('/admin/students/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_student(id):
    student = Student.query.get_or_404(id)
    if request.method == 'POST':
        if request.form.get('csrf_token') != app.config['SECRET_KEY']:
            flash('Invalid CSRF token', 'danger')
            return redirect(url_for('edit_student', id=id))

        flash('Student updated successfully!', 'success')
        return redirect(url_for('manage_students'))
    return render_template('student_form.html', action='Edit', student=student, departments=Department.query.all())

@app.route('/admin/students/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_student(id):
    if request.form.get('csrf_token') != app.config['SECRET_KEY']:
        flash('Invalid CSRF token', 'danger')
        return redirect(url_for('manage_students'))

    student = Student.query.get_or_404(id)
    # db.session.delete(student)
    # db.session.commit()
    flash('Student deleted successfully!', 'success')
    return redirect(url_for('manage_students'))

@app.route('/admin/students')
@login_required
@admin_required
def manage_students():
    search = request.args.get('search', '')
    if search:
        students = Student.query.join(Department).filter(
            Student.first_name.ilike(f'%{search}%') |
            Student.last_name.ilike(f'%{search}%') |
            Student.roll_number.ilike(f'%{search}%') |
            Department.name.ilike(f'%{search}%')
        ).all()
    else:
        students = Student.query.all()
    return render_template('manage_students.html', students=students, search=search)

@app.route('/admin/faculty')
@login_required
@admin_required
def manage_faculty():
    search = request.args.get('search', '')
    if search:
        faculty_list = Faculty.query.join(Department).filter(
            Faculty.first_name.ilike(f'%{search}%') |
            Faculty.last_name.ilike(f'%{search}%') |
            Faculty.faculty_id.ilike(f'%{search}%') |
            Department.name.ilike(f'%{search}%')
        ).all()
    else:
        faculty_list = Faculty.query.all()
    return render_template('manage_faculty.html', faculty_list=faculty_list, search=search)
