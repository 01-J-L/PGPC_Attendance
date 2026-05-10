from flask import Blueprint, render_template, request, flash, redirect, url_for, abort
from flask_login import login_required, current_user
from .models import SupportTicket, Student, User, Grade, Section, Term, AttendanceSession, AttendanceRecord
from . import db
from datetime import datetime, time
import math

views = Blueprint('views', __name__)

# --- HOME / LANDING PAGE ---
@views.route('/')
@views.route('/home')
def home():
    # Pass dummy data for subscription warning UI
    return render_template("home.html", sub_warning=True, sub_days_left=5)

# --- REDIRECTING DASHBOARD ---
@views.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin': return redirect(url_for('views.admin_dashboard'))
    if not current_user.student_profile: return redirect(url_for('views.setup_profile'))

    student = current_user.student_profile
    return render_template("dashboard.html", user=current_user, student=student)

# --- STUDENT PROFILE SETUP (Part 2 of Registration) ---
@views.route('/setup_profile', methods=['GET', 'POST'])
@login_required
def setup_profile():
    # If already set up, redirect to dashboard
    if current_user.student_profile:
        return redirect(url_for('views.dashboard'))

    if request.method == 'POST':
        new_student = Student(
            user_id=current_user.id,
            full_name=request.form.get('full_name'),
            student_number=request.form.get('student_number'),
            contact_number=request.form.get('contact_number'),
            parent_name=request.form.get('parent_name'),
            grade_id=request.form.get('grade_id'),
            section_id=request.form.get('section_id'),
            term_id=request.form.get('term_id')
        )
        try:
            db.session.add(new_student)
            db.session.commit()
            flash('Profile completed successfully!', 'success')
            return redirect(url_for('views.dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('Error: Student Number might already be in use.', 'error')

    grades = Grade.query.all()
    sections = Section.query.all()
    terms = Term.query.all()
    return render_template("setup_profile.html", grades=grades, sections=sections, terms=terms)

# --- ADMIN: MAIN DASHBOARD OVERVIEW ---
@views.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        abort(403)

    all_students = Student.query.all()
    all_tickets = SupportTicket.query.order_by(SupportTicket.date_submitted.desc()).limit(5).all()
    
    stats = {
        'total_students': len(all_students),
        'total_tickets': SupportTicket.query.count(),
        'unverified_users': User.query.filter_by(is_verified=False).count()
    }
    return render_template("admin_dashboard.html", user=current_user, students=all_students, tickets=all_tickets, stats=stats)

# --- HELPER: CALCULATE DISTANCE (Haversine Formula) ---
import math

def calculate_distance(lat1, lon1, lat2, lon2):
    # Haversine formula to find distance between two points on a sphere
    R = 6371000  # Radius of the Earth in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c

# --- STUDENT: SETTINGS (EDIT PROFILE) ---
@views.route('/student/settings', methods=['GET', 'POST'])
@login_required
def student_settings():
    if current_user.role != 'student':
        abort(403)
        
    student = current_user.student_profile
    if not student:
        return redirect(url_for('views.setup_profile'))

    if request.method == 'POST':
        # Update User data
        current_user.email = request.form.get('email')
        
        # Update Student data
        student.full_name = request.form.get('full_name')
        student.contact_number = request.form.get('contact_number')
        student.parent_name = request.form.get('parent_name')
        
        try:
            db.session.commit()
            flash('Your profile has been updated successfully!', 'success')
        except Exception as e:
            db.session.rollback()
            flash('Error updating profile. Email might already be in use.', 'error')
            
        return redirect(url_for('views.student_settings'))

    return render_template("student_settings.html", user=current_user, student=student)

# --- ADMIN: ATTENDANCE SETUP ---
@views.route('/admin/attendance-setup', methods=['GET', 'POST'])
@login_required
def attendance_setup():
    if current_user.role != 'admin': abort(403)
    if request.method == 'POST':
        start_obj = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
        end_obj = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
        
        new_session = AttendanceSession(
            session_name=request.form.get('session_name'),
            start_time=start_obj,
            end_time=end_obj,
            latitude=float(request.form.get('latitude')),
            longitude=float(request.form.get('longitude')),
            radius=int(request.form.get('radius'))
        )
        db.session.add(new_session)
        db.session.commit()
        flash('Location-based session created!', 'success')
    
    sessions = AttendanceSession.query.all()
    return render_template("admin_attendance.html", user=current_user, sessions=sessions)

@views.route('/student/attendance')
@login_required
def student_attendance():
    if current_user.role != 'student':
        abort(403)
        
    student = current_user.student_profile
    if not student:
        return redirect(url_for('views.setup_profile'))

    # Get active sessions for today
    today = datetime.utcnow().date()
    active_sessions = AttendanceSession.query.filter_by(date=today).all()
    
    # Get student's records for these sessions
    my_records = {r.session_id: r for r in AttendanceRecord.query.filter_by(student_id=student.id).all()}

    return render_template("student_attendance.html", user=current_user, student=student, sessions=active_sessions, my_records=my_records)

# --- STUDENT: CLOCK IN/OUT ---
@views.route('/attendance/action/<int:session_id>/<string:action>')
@login_required
def attendance_action(session_id, action):
    # 1. Basic Security & Role Check
    if current_user.role != 'student':
        abort(403)
        
    student = current_user.student_profile
    if not student:
        flash('Please complete your profile setup first.', 'error')
        return redirect(url_for('views.setup_profile'))

    # 2. Get Session and Student Location Data
    sess = AttendanceSession.query.get_or_404(session_id)
    user_lat = request.args.get('lat', type=float)
    user_lon = request.args.get('lon', type=float)

    # 3. Geo-Fencing Verification
    if sess.latitude and sess.longitude:
        if user_lat is None or user_lon is None:
            flash('Geolocation is required to mark attendance for this session.', 'error')
            return redirect(url_for('views.student_attendance'))

        # Calculate distance between student and target location
        distance = calculate_distance(user_lat, user_lon, sess.latitude, sess.longitude)

        # Check if student is outside the allowed radius
        if distance > sess.radius:
            flash(f'Out of Range! You are {round(distance)} meters away. You must be within {sess.radius} meters of the campus.', 'error')
            return redirect(url_for('views.student_attendance'))

    # 4. Handle Clock In/Out Database Logic
    now = datetime.now()
    record = AttendanceRecord.query.filter_by(student_id=student.id, session_id=session_id).first()

    if action == 'in':
        if record:
            flash('You have already clocked in for this session.', 'error')
        else:
            # Create new record for Clock In
            new_record = AttendanceRecord(
                student_id=student.id,
                session_id=session_id,
                time_in=now,
                status="Present"
            )
            db.session.add(new_record)
            db.session.commit()
            flash(f'Clock-IN successful! Verified at {round(distance) if sess.latitude else "N/A"}m.', 'success')

    elif action == 'out':
        if not record:
            flash('You cannot clock out without clocking in first.', 'error')
        elif record.time_out:
            flash('You have already clocked out for this session.', 'error')
        else:
            # Update existing record with Clock Out time
            record.time_out = now
            db.session.commit()
            flash('Clock-OUT successful! Have a great day.', 'success')
    
    else:
        flash('Invalid attendance action.', 'error')

    return redirect(url_for('views.student_attendance'))
# --- ADMIN: MANAGE STUDENTS (SEARCH & FILTER) ---
@views.route('/admin/manage_students')
@login_required
def manage_students():
    if current_user.role != 'admin':
        abort(403)
    
    search_query = request.args.get('search', '')
    grade_filter = request.args.get('grade', '')

    query = Student.query.join(User)
    
    if search_query:
        query = query.filter((Student.full_name.contains(search_query)) | (Student.student_number.contains(search_query)))
    
    if grade_filter:
        query = query.filter(Student.grade_id == grade_filter)

    students = query.all()
    grades = Grade.query.all()
    
    return render_template("manage_students.html", user=current_user, students=students, grades=grades, search=search_query)

# --- ADMIN: EDIT STUDENT ---
@views.route('/admin/edit_student/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_student(id):
    if current_user.role != 'admin':
        abort(403)
        
    student = Student.query.get_or_404(id)
    
    if request.method == 'POST':
        student.full_name = request.form.get('full_name')
        student.student_number = request.form.get('student_number')
        student.grade_id = request.form.get('grade_id')
        student.section_id = request.form.get('section_id')
        student.contact_number = request.form.get('contact_number')
        
        # Update User credentials via relationship
        student.user.username = request.form.get('username')
        student.user.email = request.form.get('email')
        
        db.session.commit()
        flash(f'Profile for {student.full_name} updated.', 'success')
        return redirect(url_for('views.manage_students'))

    grades = Grade.query.all()
    sections = Section.query.all()
    return render_template("edit_student.html", user=current_user, student=student, grades=grades, sections=sections)

# --- ADMIN: RESET DEVICE ID ---
@views.route('/admin/reset_device/<int:user_id>')
@login_required
def reset_device(user_id):
    if current_user.role != 'admin':
        abort(403)
        
    user = User.query.get_or_404(user_id)
    user.device_id = None # Resetting to None allows them to re-bind on next login
    db.session.commit()
    flash(f'Device ID for {user.username} has been cleared.', 'success')
    return redirect(url_for('views.manage_students'))

# --- ADMIN: DELETE STUDENT ---
@views.route('/admin/delete_student/<int:id>')
@login_required
def delete_student(id):
    if current_user.role != 'admin':
        abort(403)
        
    student = Student.query.get_or_404(id)
    user = student.user
    db.session.delete(student)
    db.session.delete(user)
    db.session.commit()
    flash('Student account and profile deleted successfully.', 'success')
    return redirect(url_for('views.manage_students'))

# --- PUBLIC: CONTACT / SUPPORT TICKETS ---
@views.route('/contact')
def contact():
    return render_template("contact.html")

@views.route('/submit_ticket', methods=['POST'])
def submit_ticket():
    staff_name = request.form.get('staff_name')
    email = request.form.get('email')
    category = request.form.get('category')
    message = request.form.get('message')

    new_ticket = SupportTicket(
        staff_name=staff_name, 
        email=email, 
        category=category, 
        message=message
    )
    db.session.add(new_ticket)
    db.session.commit()

    flash('Ticket submitted! The administrator will contact you soon.', 'success')
    return redirect(url_for('views.contact'))

# --- ADMIN: SUPPORT INBOX ---
@views.route('/admin/support-inbox')
@login_required
def support_inbox():
    if current_user.role != 'admin':
        abort(403)
    
    # Fetch all tickets, newest first
    tickets = SupportTicket.query.order_by(SupportTicket.date_submitted.desc()).all()
    return render_template("support_inbox.html", user=current_user, tickets=tickets)

# --- ADMIN: DELETE TICKET ---
@views.route('/admin/delete_ticket/<int:id>')
@login_required
def delete_ticket(id):
    if current_user.role != 'admin':
        abort(403)
        
    ticket = SupportTicket.query.get_or_404(id)
    db.session.delete(ticket)
    db.session.commit()
    flash('Support ticket removed from inbox.', 'success')
    return redirect(url_for('views.support_inbox'))