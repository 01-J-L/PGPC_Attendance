from . import db
from flask_login import UserMixin
from datetime import datetime

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), default='student')
    device_id = db.Column(db.String(150), nullable=True) 
    is_verified = db.Column(db.Boolean, default=False)
    otp_code = db.Column(db.String(6), nullable=True)
    student_profile = db.relationship('Student', backref='user', uselist=False)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    full_name = db.Column(db.String(150), nullable=False)
    student_number = db.Column(db.String(50), unique=True, nullable=False)
    contact_number = db.Column(db.String(20))
    parent_name = db.Column(db.String(150))
    
    # College Academic Foreign Keys
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    year_level_id = db.Column(db.Integer, db.ForeignKey('year_level.id'))
    dept_id = db.Column(db.Integer, db.ForeignKey('department.id'))

    # RELATIONSHIPS (This fixes the 'UndefinedError')
    course = db.relationship('Course')
    year_level = db.relationship('YearLevel')
    department = db.relationship('Department')

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150))

class YearLevel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50))

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150))

class SupportTicket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    staff_name = db.Column(db.String(150))
    email = db.Column(db.String(150))
    category = db.Column(db.String(100))
    message = db.Column(db.Text)
    date_submitted = db.Column(db.DateTime, default=datetime.utcnow)

class AttendanceSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_name = db.Column(db.String(100))
    date = db.Column(db.Date, default=datetime.utcnow().date())
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    grace_period = db.Column(db.Integer, default=15)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    radius = db.Column(db.Integer, default=100)
    records = db.relationship('AttendanceRecord', backref='session', cascade="all, delete")

class AttendanceRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_session.id'))
    time_in = db.Column(db.DateTime)
    time_out = db.Column(db.DateTime)
    status = db.Column(db.String(20), default="Present")