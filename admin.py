from flask import Flask
from flask_bcrypt import Bcrypt
from database.database import db
from models.models import User
from config.config import settings

# Initialize Flask app
app = Flask(__name__)

app.config["SECRET_KEY"] = settings.SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = settings.SQLALCHEMY_DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = settings.SQLALCHEMY_TRACK_MODIFICATIONS

db.init_app(app)
bcrypt = Bcrypt(app)

def create_admin():
    with app.app_context():
        name = settings.ADMIN_NAMES
        username = settings.ADMIN_USERNAMES
        email = settings.ADMIN_EMAILS
        password = settings.ADMIN_PASSWORDS

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        existing_user = db.session.query(User).filter_by(username=username).first()
        if existing_user:
            print(f"Username {username} already exists. Please choose a different username.")
            return


        admin = User(
            name=name,
            username=username,
            email=email,
            password=hashed_password,
            role='admin'
        )

        db.session.add(admin)
        db.session.commit()

        print(f"Admin {username} created successfully.")

if __name__ == "__main__":
    create_admin()