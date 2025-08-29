from flask import Flask
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from config.config import settings
from database.database import db, init_db
from utils.utils_auth import login_manager
from routes.routes import routes
from routes.staticsouthco import staticSouthco
from routes.staticmontes import staticMontes
from models.models import Dataset
from flask_caching import Cache

app = Flask(__name__)

CORS(
    app,
    supports_credentials=True,
    resources={
        r"/*": {
            "origins": ["http://localhost:3000", "*"],
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
        }
    },
)


app.config["SECRET_KEY"] = settings.SECRET_KEY
app.config["JWT_SECRET_KEY"] = settings.JWT_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = settings.JWT_ACCESS_TOKEN_EXPIRES
app.config["SQLALCHEMY_DATABASE_URI"] = settings.SQLALCHEMY_DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = settings.SQLALCHEMY_TRACK_MODIFICATIONS
app.config["CACHE_TYPE"] = "simple"
cache = Cache(app)
cache.init_app(app)
app.config["JWT_TOKEN_LOCATION"] = ["headers"]
app.config["JWT_HEADER_NAME"] = "Authorization"
app.config["JWT_HEADER_TYPE"] = "Bearer"

bcrypt = Bcrypt()
jwt = JWTManager()

bcrypt.init_app(app)
jwt.init_app(app)
login_manager.init_app(app)
login_manager.init_app(app)
login_manager.login_view = "login"

init_db(app)


def init_datasets():

    datasets = {
        "totalboat": r"D:\Generic-Recomm\final.csv",
        "Monted": r"D:\Generic-Recomm\finals.csv",
        "Montes": r"C:\Generic_Recommendation\finals.csv",
        "southco": r"D:\Generic-Recomm\southco_not_null - southco_not_null.csv",
        "Arteriors": r"C:\Generic_Recommendation\data_new (1).csv",
        "Salesforce": r"C:\Generic_Recommendation\utils\filtered1_products.csv",
        "Shopify": r"C:\Generic_Recommendation\utils\shopify_data.csv",
        "Rough": r"C:\Generic_Recommendation\finals2.csv",
        "Montes_Test": r"C:\Generic_Recommendation\finals2.csv",
        "Shopify_Test":r"C:\Generic_Recommendation\Shopify_Test.csv",
        "roylal_look": r"C:\Generic_Recommendation\royal_look.csv",
        "Shopify_Starlight":r"C:\Generic_Recommendation\Shopify_Starlight.csv", 
        "southco_chinese":r"C:\Generic_Recommendation\southcochinese.csv",
        "southcoportuguese":r"C:\Generic_Recommendation\southcoportuguese.csv",
        "southcogerman":r"C:\Generic_Recommendation\southcogerman.csv",
        "southcofrench":r"C:\Generic_Recommendation\southcofrench.csv",
        "southcoitalian":r"C:\Generic_Recommendation\southcoitalian.csv",
        "southcojapanese":r"C:\Generic_Recommendation\southcojapanese.csv",
        "southcokorean":r"C:\Generic_Recommendation\southcokorean.csv",
        "southcospanish":r"C:\Generic_Recommendation\southcospanish.csv",
    }

    with app.app_context():
        for name, path in datasets.items():
            if not Dataset.query.get(name):
                dataset = Dataset(name=name, path=path)
                db.session.add(dataset)

        db.session.commit()


app.register_blueprint(staticSouthco)

app.register_blueprint(routes)

app.register_blueprint(staticMontes)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        init_datasets()

    app.run(host="0.0.0.0", port=4444, debug=True)
