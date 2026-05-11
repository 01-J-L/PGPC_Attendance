from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify, session
from .models import User, Student
from werkzeug.security import generate_password_hash, check_password_hash
from . import db, mail
from flask_login import login_user, login_required, logout_user, current_user
from flask_mail import Message
import random

auth = Blueprint('auth', __name__)

# --- HELPER: SEND OTP EMAIL ---
def send_otp_email(email, otp_code):
    try:
        msg = Message("MCA Portal Verification Code", recipients=[email])
        msg.body = f"Welcome to Maranatha Christian Academy!\n\nYour 6-digit verification code is: {otp_code}\n\nPlease enter this code to activate your account."
        mail.send(msg)
    except Exception as e:
        print(f"CRITICAL: Email failed to send. Error: {e}")

# --- LOGIN ROUTE ---
@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Get 'login_id' instead of 'username'
        login_id = request.form.get('login_id') 
        password = request.form.get('password')
        device_id = request.form.get('device_id')

        # Check if the user exists by matching either Username OR Email
        user = User.query.filter_by(username=login_id).first()
        if not user:
            user = User.query.filter_by(email=login_id).first()
        
        if user and check_password_hash(user.password_hash, password):
            # 1. Check if the user has verified their email
            if not user.is_verified:
                session['unverified_user_id'] = user.id
                flash('Email not verified. We have sent a code to your inbox.', 'error')
                return redirect(url_for('auth.verify_otp'))

            # 2. Check Device Binding (For Students Only)
            if user.role == 'student':
                if not user.device_id:
                    # Bind the device if it's their first successful login
                    user.device_id = device_id
                    db.session.commit()
                elif user.device_id != device_id:
                    flash('Security Error: This device is not recognized for this account.', 'error')
                    return redirect(url_for('auth.login'))

            # 3. Log user in
            login_user(user, remember=True)

            # 4. Role-Based Redirection
            if user.role == 'admin':
                return redirect(url_for('views.admin_dashboard'))
            
            # If student profile is missing, force them to setup page
            if user.role == 'student' and not user.student_profile:
                return redirect(url_for('views.setup_profile'))

            return redirect(url_for('views.dashboard'))
        else:
            flash('Invalid username or password. Please try again.', 'error')

    return render_template("login.html")

# --- ACCOUNT REGISTRATION API ---
@auth.route('/api/register/student', methods=['POST'])
def register_student():
    data = request.get_json()

    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    confirm_password = data.get('confirm_password')
    device_id = data.get('device_id')

    # Validations
    if not username or not email or not password:
        return jsonify({'error': 'Missing required fields.'}), 400

    if password != confirm_password:
        return jsonify({'error': 'Passwords do not match.'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists.'}), 400
        
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email is already registered.'}), 400

    # Hash Password and Generate OTP
    hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
    otp = str(random.randint(100000, 999999))

    new_user = User(
        username=username,
        email=email,
        password_hash=hashed_password,
        role='student',
        device_id=device_id, # Pre-bind device from reg form
        otp_code=otp,
        is_verified=False
    )

    try:
        db.session.add(new_user)
        db.session.commit()

        # Set session for OTP page and send email
        session['unverified_user_id'] = new_user.id
        send_otp_email(email, otp)
        
        return jsonify({'message': 'Account created successfully.'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Database error occurred.'}), 500

# --- REGISTRATION PAGE (GET) ---
@auth.route('/register', methods=['GET'])
def register():
    return render_template("register.html")

# --- OTP VERIFICATION ROUTE ---
@auth.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    # Ensure there is a user in the process of verifying
    if 'unverified_user_id' not in session:
        return redirect(url_for('auth.login'))

    user = User.query.get(session['unverified_user_id'])
    if not user:
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        otp_input = request.form.get('otp')
        
        if user.otp_code == otp_input:
            user.is_verified = True
            user.otp_code = None
            db.session.commit()
            
            # Log in automatically and clear session
            login_user(user, remember=True)
            session.pop('unverified_user_id', None)

            flash('Account verified! Please tell us more about yourself.', 'success')
            return redirect(url_for('views.setup_profile'))
        else:
            flash('Incorrect code. Please check your email.', 'error')

    return render_template("verify_otp.html")

# --- ADMIN LOGIN ROUTE ---
@auth.route('/adminlogin', methods=['GET', 'POST'])
def adminlogin():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username, role='admin').first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=True)
            return redirect(url_for('views.admin_dashboard'))
        else:
            flash('Invalid Admin Credentials.', 'error')

    return render_template("adminlogin.html", sub_warning=True, sub_days_left=5)

# --- LOGOUT ROUTE ---
@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.login'))