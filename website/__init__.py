from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail
import os
from werkzeug.security import generate_password_hash

db = SQLAlchemy()
mail = Mail()
DB_NAME = "database.db"

def create_app():
    # We specify template_folder='Templates' to match your folder structure
    app = Flask(__name__, template_folder='Templates')
    app.config['SECRET_KEY'] = 'super_secret_key_mca_pgpc_2024'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_NAME}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # EMAIL CONFIG (As requested)
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = 'exampleclient951827@gmail.com' 
    app.config['MAIL_PASSWORD'] = 'iyxv kzre abqd tzje' 
    app.config['MAIL_DEFAULT_SENDER'] = app.config['MAIL_USERNAME']
    

    db.init_app(app)
    mail.init_app(app)

    from .views import views
    from .auth import auth

    app.register_blueprint(views, url_prefix='/')
    app.register_blueprint(auth, url_prefix='/')

    from .models import User, Student

    create_database(app)

    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(id):
        return User.query.get(int(id))

    return app

def create_database(app):
    if not os.path.exists('website/' + DB_NAME):
        with app.app_context():
            db.create_all()
            print('Created Database!')
            
            # Populate dummy data for grades, sections, terms if empty
            from .models import Grade, Section, Term, User
            if not Grade.query.first():
                db.session.add_all([Grade(name="Grade 11"), Grade(name="Grade 12")])
                db.session.add_all([Section(name="Section A"), Section(name="Section B")])
                db.session.add_all([Term(name="First Semester"), Term(name="Second Semester")])
                db.session.commit()

            # Create default Admin user
            if not User.query.filter_by(username='admin').first():
                admin_user = User(
                    username='admin',
                    email='admin@mca.edu.ph', # Added dummy email for admin
                    password_hash=generate_password_hash('admin123', method='pbkdf2:sha256'),
                    role='admin',
                    is_verified=True 
                )
                db.session.add(admin_user)
                db.session.commit()
                print('Default Admin Created!')