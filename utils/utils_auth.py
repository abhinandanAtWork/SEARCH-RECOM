from flask_login import LoginManager
from models.models import User
from flask_jwt_extended import create_access_token
from flask import current_app as app

def generate_token(user):
    """Generate JWT token for user"""
    datasets = [dataset.name for dataset in user.datasets]
    
    identity = user.email 
    additional_claims = {
        'user_id': str(user.id),
        'email': user.email,
        'datasets': datasets,
        "role":user.role
    }
    
    return create_access_token(
        identity=identity,
        additional_claims=additional_claims
    )


login_manager = LoginManager()

@login_manager.user_loader
def load_user(user_id):
    return User.get(user_id)