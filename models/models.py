from flask_login import UserMixin
from database.database import db
import uuid

user_datasets = db.Table(
    "user_datasets",
    db.Column("user_id", db.String(36), db.ForeignKey("user.id"), primary_key=True),
    db.Column("dataset_name", db.String(50), db.ForeignKey("dataset.name"), primary_key=True),
)

class User(db.Model, UserMixin):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(150), nullable=False)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column (db.String(255),nullable=False,default="User")

    # Define many-to-many relationship with Dataset
    datasets = db.relationship(
        "Dataset",
        secondary=user_datasets,
        lazy="dynamic",
        backref=db.backref("users", lazy=True),
    )

    def __repr__(self):
        return f"<User {self.username}>"

    @staticmethod
    def get(user_id):
        return User.query.get(user_id)

class Dataset(db.Model):
    name = db.Column(db.String(255), primary_key=True)
    path = db.Column(db.String(255))

    def __repr__(self):
        return f"<Dataset {self.name}>"