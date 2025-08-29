from flask import Blueprint, request, jsonify, abort
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.utils_dataset import load_dataset, verify_dataset_access
from flask_login import current_user
from utils.utils_auth import generate_token
from flask_bcrypt import Bcrypt
import re
from flask_login import login_user, current_user
import pandas as pd
import numpy as np
import json
from flask import Flask, request, jsonify, Blueprint
from southco.recommend import RecommendProduct
from southco.namesearch import PassProduct
from southco.partial import NameProduct

from flask import Flask, request, jsonify, abort
import math
import re
from flask_cors import CORS
from functools import wraps
import os
from dotenv import load_dotenv
import datetime
import jwt
from sqlalchemy import Column, Integer, String
from flask import request, jsonify
from flask_bcrypt import Bcrypt
from sqlalchemy.exc import IntegrityError
from flask_jwt_extended import create_access_token
from flask_login import UserMixin, login_user, LoginManager
from flask_jwt_extended import create_access_token
from flask import jsonify, request
from werkzeug.security import check_password_hash
from flask_jwt_extended import JWTManager

staticSouthco = Blueprint("staticSouthco", __name__)

bcrypt = Bcrypt()

data_file_csv = r"C:\Generic_Recommendation\southco_not_null - southco_not_null.csv"

product_name = NameProduct(data_file_csv)

product = PassProduct(data_file_csv)

product_service = RecommendProduct(data_file_csv)

product_name = NameProduct(data_file_csv)
product = PassProduct(data_file_csv)
product_service = RecommendProduct(data_file_csv)

df = pd.read_csv(
    data_file_csv, usecols=["id", "sku", "name", "description", "image", "price"]
).fillna("")

load_dotenv()


@staticSouthco.route("/AllProducts", methods=["GET"])
def get_all_products():
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page

        if start_idx >= len(df):
            return jsonify([]), 200

        paginated_df = df[start_idx:end_idx]

        result = []
        for _, row in paginated_df.iterrows():
            description = str(row["description"]).replace('"', "")
            product = {
                "id": row["id"],
                "sku": row["sku"],
                "name": row["name"],
                "price": row["price"],
                "description": description,
                "image": row["image"],
            }
            result.append(product)

        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@staticSouthco.route("/search", methods=["GET"])
def search():
    query = request.args.get("query", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    results = product_name.search_name_products(query, page, per_page)
    return jsonify(results)


@staticSouthco.route("/similar_products", methods=["POST"])
def get_similar_products():
    if not request.is_json:
        abort(400, description="Request must be JSON")

    data = request.get_json()
    product_id = data.get("product_id")
    if not product_id:
        abort(400, description="Product ID is required.")

    try:
        results = product_service.get_similar_products(product_id)
    except ValueError as e:
        abort(404, description=str(e))

    if not results:
        abort(404, description="No similar products found.")
    print(jsonify(results))
    return jsonify(results), 200


@staticSouthco.route("/searchname", methods=["GET"])
def searchname():
    query = request.args.get("query", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    if re.match(r"^([A-Za-z0-9]+-)+[A-Za-z0-9]*$", query):
        results = product.search_products(query, page, per_page)
        return jsonify(results)

    else:
        results = product_name.search_name_products(query, page, per_page)
        return jsonify(results)
