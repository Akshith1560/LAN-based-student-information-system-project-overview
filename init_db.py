from app import app, db, bcrypt
from models import Role, User, Department

def init_db():
    with app.app_context():
        db.create_all()

        # Create roles
        roles = ['Admin', 'Faculty', 'Student']
        for role_name in roles:
            if not Role.query.filter_by(name=role_name).first():
                role = Role(name=role_name)
                db.session.add(role)
        db.session.commit()

        # Create admin user
        admin_role = Role.query.filter_by(name='Admin').first()
        if not User.query.filter_by(username='admin').first():
            hashed_pw = bcrypt.generate_password_hash('admin123').decode('utf-8')
            admin = User(username='admin', email='admin@lansis.local', password_hash=hashed_pw, role=admin_role)
            db.session.add(admin)

        # Create sample departments
        depts = ['Computer Science', 'Information Technology', 'Electronics']
        for dept_name in depts:
            if not Department.query.filter_by(name=dept_name).first():
                dept = Department(name=dept_name)
                db.session.add(dept)

        db.session.commit()
        print("Database initialized successfully with roles, admin, and departments.")

if __name__ == '__main__':
    init_db()
