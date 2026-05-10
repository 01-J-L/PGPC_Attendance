from . import db
from flask_login import UserMixin
from datetime import datetime

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False) # Moved here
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
    
    grade_id = db.Column(db.Integer, db.ForeignKey('grade.id'))
    section_id = db.Column(db.Integer, db.ForeignKey('section.id'))
    term_id = db.Column(db.Integer, db.ForeignKey('term.id'))

# Lookup Tables for Registration Form
class Grade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50))

class Section(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50))

class Term(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50))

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
    # CHECK THESE THREE LINES:
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    radius = db.Column(db.Integer, default=100)
    
    records = db.relationship('AttendanceRecord', backref='session', cascade="all, delete")

class AttendanceRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_session.id'))
    time_in = db.Column(db.DateTime, nullable=True)
    time_out = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default="Present")