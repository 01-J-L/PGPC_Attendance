from flask import Blueprint, render_template, request, flash, redirect, url_for, abort
from flask_login import login_required, current_user
from .models import SupportTicket, Student, User, Grade, Section, Term
from . import db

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
    # 1. If Admin, send to Admin Control Center
    if current_user.role == 'admin':
        return redirect(url_for('views.admin_dashboard'))

    # 2. If Student has no profile yet, force setup
    if not current_user.student_profile:
        return redirect(url_for('views.setup_profile'))

    # 3. Show standard student dashboard
    student_data = current_user.student_profile
    return render_template("dashboard.html", user=current_user, student=student_data)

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