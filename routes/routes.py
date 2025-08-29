from flask import Blueprint, request, jsonify, abort,send_from_directory
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.utils_dataset import load_dataset, verify_dataset_access,clean_description,get_dataset_details
from utils.utils_auth import generate_token
from models.models import User, Dataset
from config.config import settings
from database.database import db
from flask_bcrypt import Bcrypt
import re
import requests
from flask_login import login_user, current_user
import pandas as pd
from sqlalchemy import text
from utils.utils_dataset import update_init_datasets, update_all_datasets_dict

routes = Blueprint("routes", __name__)
bcrypt = Bcrypt()



all_datasets = {
        "totalboat": r"D:\Generic-Recomm\final.csv",
        "Monted": r"D:\Generic-Recomm\finals.csv",
        "Montes": r"C:\Generic_Recommendation\finals2.csv",
        "southco": r"D:\Generic-Recomm\southco_not_null - southco_not_null.csv",
        "Arteriors":r"C:\Generic_Recommendation\data_new.csv"
    }


@routes.route('/assets/images/<filename>')
def serve_image(filename):
    directory = 'assets/images'
    try:
        return send_from_directory(directory, filename)
    except FileNotFoundError:
        abort(404)

@routes.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400

        email = data.get("username")
        password = data.get("password")

        if not email or not password:
            return jsonify({"error": "email and password are required"}), 400

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            token = generate_token(user)

            if not token:
                return jsonify({"error": "Token generation failed"}), 500

            login_user(user)

            return (
                jsonify(
                    {
                        "message": "Login successful",
                        "token": token,
                        "user": {
                            "email": user.email,
                            "datasets": [dataset.name for dataset in user.datasets],
                            "name": user.name,
                            "username": user.username,
                            "role":user.role
                        },
                    }
                ),
                200,
            )
        else:
            return jsonify({"error": "Invalid credentials"}), 401

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@routes.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()
 
    name = data.get("name")
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    datasets = data.get("datasets", [])
 
    if not all([name, username, email, password, datasets]):
        abort(400, description="All fields are required")
 
    if not isinstance(datasets, list):
        abort(400, description="Datasets must be provided as a list")
 
    if User.query.filter_by(username=username).first():
        abort(400, description="Username already exists")
    if User.query.filter_by(email=email).first():
        abort(400, description="Email already exists")
 
    for dataset_name in datasets:
        dataset = Dataset.query.get(dataset_name)
        if not dataset:
            abort(400, description=f"Invalid dataset: {dataset_name}")
 
    hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")
    new_user = User(name=name, username=username, email=email, password=hashed_password,role="User")
 
    # Add datasets to user
    for dataset_name in datasets:
        dataset = Dataset.query.get(dataset_name)
        new_user.datasets.append(dataset)
 
    db.session.add(new_user)
    db.session.commit()
 
    # Generate token for the new user
    # token = generate_token(new_user)
 
    return (
        jsonify(
            {
                "message": "User created successfully",
                # "token": token, if needed we can generate token as well
                "user": {
                    "id": new_user.id,
                    "name": new_user.name,
                    "username": new_user.username,
                    "email": new_user.email,
                    "datasets": [dataset.name for dataset in new_user.datasets],
                    "role": new_user.role
                },
            }
        ),
        201,
    )

@routes.route("/test-auth", methods=["GET"])
@jwt_required()
def test_auth():
    current_user = get_jwt_identity()  # Get the current user's email from the JWT
    return jsonify({"message": "Authentication successful", "user": current_user}), 200

@routes.route("/AllProduct", methods=["GET"])
@jwt_required()
def get_all_products():
    current_user_email = get_jwt_identity() 
    dataset_key = request.args.get("dataset")
    
    try:
        verify_dataset_access(dataset_key, current_user_email)
        
        dataset = load_dataset(dataset_key)
        
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))
        df = dataset["dataframe"]

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page

        if start_idx >= len(df):
            return jsonify({"products": []}), 200

        paginated_df = df[start_idx:end_idx]
        products = [
            {
                "id": row["id"],
                "sku": row["sku"],
                "name": row["name"],
                "price": row["price"],
                "description": str(row["description"]).replace('"', ""),
                "image": row["image"],
            }
            for _, row in paginated_df.iterrows()
        ]

        return jsonify({"products": products}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@routes.route("/search", methods=["GET"])
@jwt_required()
def search():
    current_user_email = get_jwt_identity()
    dataset_key = request.args.get("dataset")
    
    if not dataset_key:
        return jsonify({"error": "Dataset key is required."}), 400
    
    try:
        verify_dataset_access(dataset_key, current_user_email)
        dataset = load_dataset(dataset_key)
        query = request.args.get("query", "")
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))

        if not query:
            return jsonify({"error": "Query parameter is required."}), 400

        results = dataset["name_product"].search_name_products(query, page, per_page)

        if not results:
            return jsonify({"error": "No products found matching the query."}), 404

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        
        if start_idx >= len(results):
            return jsonify({"search_results": []}), 200
        
        paginated_results = results[start_idx:end_idx]
        
        return jsonify({"search_results": paginated_results}), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@routes.route("/similar_product", methods=["POST"])
@jwt_required()
def get_similar_products():
    # Retrieve the current user's email from the JWT token
    current_user_email = get_jwt_identity()  
    
    # Retrieve dataset key from the query parameters
    dataset_key = request.args.get("dataset")
    
    if not dataset_key:
        return jsonify({"error": "Dataset key is required."}), 400

    try:
        # Verify access to the dataset
        verify_dataset_access(dataset_key, current_user_email)
        
        # Load the dataset
        dataset = load_dataset(dataset_key)

        # Ensure the request contains JSON data
        if not request.is_json:
            return jsonify({"error": "Request must be JSON."}), 400

        # Retrieve the product ID from the request body
        data = request.get_json()
        product_id = data.get("product_id")
        
        if not product_id:
            return jsonify({"error": "Product ID is required."}), 400

        # Get similar products based on product_id
        results = dataset["recommend_product"].get_similar_products(product_id)

        # Check if there are results
        if not results:
            return jsonify({"error": "No similar products found."}), 404

        # Optionally, implement pagination for the results (if the list can be large)
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page

        if start_idx >= len(results):
            return jsonify({"similar_products": []}), 200

        paginated_results = results[start_idx:end_idx]

        # Return paginated similar products as JSON
        return jsonify({"similar_products": paginated_results}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@routes.route("/searchnames", methods=["GET"])
@jwt_required()
def searchname():
    current_user_email = get_jwt_identity()
    dataset_key = request.args.get("dataset")

    dataset_key = request.args.get("dataset")
    verify_dataset_access(dataset_key,current_user_email)
    dataset = load_dataset(dataset_key)

    query = request.args.get("query", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    if dataset_key == "totalboat" and re.match(
        r"^([A-Za-z0-9]+-)+[A-Za-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)

    elif dataset_key == "Montes" and re.match(r"^\d+(-[A-Za-z])?$", query):
        print(dataset_key ,"dataset_key")
        results = dataset["pass_product"].search_products(query, page, per_page)
        print(dataset_key ,"dataset_key")
    elif dataset_key == "southco" and re.match(r"^\d+(-[A-Za-z])?$", query):
        results = dataset["pass_product"].search_products(query, page, per_page)
    else:
        results = dataset["name_product"].search_name_products(query, page, per_page)

    return jsonify(results)

@routes.route("/get-datasets", methods=["POST"])
@jwt_required()
def get_datasets():
    if current_user.role != 'admin':
        return jsonify({"error": "Admin access required"}), 403

    data = request.get_json()
    user_email = data.get("user_email")

    if not user_email:
        return jsonify({"error": "User email is required"}), 400

    user = User.query.filter_by(email=user_email).first()
    if not user:
        return jsonify({"error": "User not found"}), 404

    datasets = [dataset.name for dataset in user.datasets]

    return jsonify({"datasets": datasets}), 200

@routes.route("/add-dataset", methods=["POST"])
@jwt_required()
def add_datasets():
    if current_user.role != 'admin':
        return jsonify({"error": "Admin access required"}), 403
 
    data = request.get_json()
    id = data.get("user_id")
    dataset_names = data.get("dataset_names")
 
    if not id or not dataset_names:
        return jsonify({"error": "Both user_email and dataset_names are required"}), 400
 
    if not isinstance(dataset_names, list):
        return jsonify({"error": "dataset_names must be a list"}), 400
 
    user = User.query.filter_by(id=id).first()
    if not user:
        return jsonify({"error": "User not found"}), 404
 
    assigned_datasets = []
    errors = []
 
    for dataset_name in dataset_names:
        dataset = Dataset.query.get(dataset_name)
        if not dataset:
            errors.append(f"Dataset '{dataset_name}' does not exist")
            continue
        if dataset in user.datasets:
            errors.append(f"Dataset '{dataset_name}' already assigned to user")
            continue
        user.datasets.append(dataset)
        assigned_datasets.append(dataset_name)
 
    db.session.commit()
 
    if errors:
        for error in errors:
            print(error)
 
    return jsonify({
        "message": "Datasets processed",
        "assigned_datasets": assigned_datasets,
        "errors": errors
    }), 200
 
@routes.route("/remove-dataset", methods=["POST"])
@jwt_required()
def remove_datasets():
    if current_user.role != 'admin':
        return jsonify({"error": "Admin access required"}), 403
 
    data = request.get_json()
    id = data.get("user_id")
    dataset_names = data.get("dataset_names")
 
    if not id or not dataset_names:
        return jsonify({"error": "Both user_id and dataset_names are required"}), 400
 
    if not isinstance(dataset_names, list):
        return jsonify({"error": "dataset_names must be a list"}), 400
 
    user = User.query.filter_by(id=id).first()
    if not user:
        return jsonify({"error": "User not found"}), 404
 
    removed_datasets = []
    errors = []
 
    for dataset_name in dataset_names:
        dataset = Dataset.query.get(dataset_name)
        if not dataset:
            errors.append(f"Dataset '{dataset_name}' does not exist")
            continue
        if dataset not in user.datasets:
            errors.append(f"Dataset '{dataset_name}' not assigned to user")
            continue
        user.datasets.remove(dataset)
        removed_datasets.append(dataset_name)
 
    db.session.commit()
 
    if errors:
        for error in errors:
            print(error)
 
    return jsonify({
        "message": "Datasets processed",
        "removed_datasets": removed_datasets,
        "errors": errors
    }), 200
    

@routes.route("/add-data-to-dataset", methods=["POST"])
@jwt_required()
def add_data_to_dataset():
    # if current_user.role != 'admin':
    #     return jsonify({"error": "Admin access required"}), 403
 
    data = request.get_json()
    dataset_name = data.get("dataset_name")
    new_data = {
        "id": data.get("id"),
        "sku": data.get("sku"),
        "name": data.get("name"),
        "price": data.get("price"),
        "description": data.get("description"),
        "image": data.get("image"),
    }
 
    if not all([dataset_name, new_data["id"], new_data["sku"], new_data["name"], new_data["price"], new_data["description"], new_data["image"]]):
        return jsonify({"error": "All fields are required"}), 400
 
    if dataset_name not in all_datasets:
        return jsonify({"error": f"Dataset '{dataset_name}' does not exist"}), 404
 
    dataset_path = all_datasets[dataset_name]
 
    df = pd.read_csv(dataset_path)
 
    if df['id'].astype(str).str.contains(new_data["id"]).any():
        return jsonify({"error": "ID already exists"}), 400
    if df['sku'].astype(str).str.contains(new_data["sku"]).any():
        return jsonify({"error": "SKU already exists"}), 400
 
    new_data_df = pd.DataFrame([new_data])
 
    df = pd.concat([df, new_data_df], ignore_index=True)
 
    df.to_csv(dataset_path, index=False)
 
    return jsonify({"message": "Data added to dataset successfully"}), 200

@routes.route("/update_dataset_name", methods=["PUT"])
@jwt_required()
def update_dataset_name():
    try:
        if current_user.role != 'admin':
            return jsonify({"error": "Admin access required"}), 403
 
        data = request.get_json()
        old_name = data.get("old_name")
        new_name = data.get("new_name")
 
        if not old_name or not new_name:
            return jsonify({"error": "Both old_name and new_name are required"}), 400
 
        # Check if the old dataset name exists
        dataset = Dataset.query.get(old_name)
        if not dataset:
            return jsonify({"error": "Dataset not found"}), 404
 
 
        # Add the new dataset name to the dataset table
        new_dataset = Dataset(name=new_name, path=dataset.path)
        db.session.add(new_dataset)
        db.session.commit()
 
        # Update the dataset name in the user_datasets table
        db.session.execute(
            text("UPDATE user_datasets SET dataset_name = :new_name WHERE dataset_name = :old_name"),
            {"new_name": new_name, "old_name": old_name}
        )
        db.session.commit()
 
        # Remove the old dataset name from the dataset table
        db.session.delete(dataset)
        db.session.commit()
 
        # Update the dictionaries in the files
        update_init_datasets(old_name, new_name)
        update_all_datasets_dict(old_name, new_name)
 
        return jsonify({"message": "Dataset name updated successfully"}), 200
 
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@routes.route("/get-all-datasets", methods=["GET"])
@jwt_required()
def get_all_datasets():
    if current_user.role != 'admin':
        return jsonify({"error": "Admin access required"}), 403
 
    datasets = Dataset.query.all()
    if not datasets:
        return jsonify({"error": "No datasets found"}), 404
 
    datasets_list = [dataset.name for dataset in datasets]
 
    return jsonify({"datasets": datasets_list}), 200

@routes.route('/update_csv_dataset', methods=['GET'])
def update_dataset():

    url = settings.URL_MONTES
    access_token = settings.ACCESS_TOKEN_MONTES


    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json',
    }

    all_items = []
    current_page = 1
    page_size = 1000

    while True:
        params = {
            'searchCriteria[currentPage]': current_page,
            'searchCriteria[filter_groups][0][filters][0][field]': 'website_id',
            'searchCriteria[filter_groups][0][filters][0][value]': 2,
            'searchCriteria[filter_groups][0][filters][0][condition_type]': 'eq',
            'searchCriteria[pageSize]': page_size,
        }

        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            return jsonify({"error": str(e)}), 500

        items = data.get('items', [])
        if not items:
            break

        all_items.extend(items)
        current_page += 1

        if current_page > 10:
            break

    extracted_data = []
    for item in all_items:
        custom_attributes = {attr['attribute_code']: attr['value'] for attr in item.get('custom_attributes', [])}
        extracted_data.append({
            'id': item.get('id'),
            'sku': item.get('sku'),
            'name': item.get('name'),
            'price': item.get('price'),
            'description': custom_attributes.get('description'),
            'image': custom_attributes.get('image')
        })

    df = pd.DataFrame(extracted_data)
    df['description'] = df['description'].apply(clean_description)
    dataset_path = all_datasets["Montes"]
    df.to_csv(dataset_path, index=False)

    return "Dataset successfully updated in CSV file"

@routes.route('/updates_csv_dataset', methods=['GET'])
def update_csv_dataset():
    dataset_key = request.args.get("dataset")
   
    if not dataset_key:
        return jsonify({"error": "Dataset is required"}), 400
 
    try:
        url, access_token, dataset_path = get_dataset_details(dataset_key)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
 
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json',
    }
 
    all_items = []
    current_page = 1
    page_size = 1000
 
    while True:
        params = {
            'searchCriteria[currentPage]': current_page,
            'searchCriteria[filter_groups][0][filters][0][field]': 'website_id',
            'searchCriteria[filter_groups][0][filters][0][value]': 2,
            'searchCriteria[filter_groups][0][filters][0][condition_type]': 'eq',
            'searchCriteria[pageSize]': page_size,
        }
 
        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            return jsonify({"error": str(e)}), 500
 
        items = data.get('items', [])
        if not items:
            break
 
        all_items.extend(items)
        current_page += 1
 
        if current_page > 10:
            break
 
    extracted_data = []
    for item in all_items:
        custom_attributes = {attr['attribute_code']: attr['value'] for attr in item.get('custom_attributes', [])}
        extracted_data.append({
            'id': item.get('id'),
            'sku': item.get('sku'),
            'name': item.get('name'),
            'price': item.get('price'),
            'description': custom_attributes.get('description'),
            'image': custom_attributes.get('image'),
            'url_key': custom_attributes.get('url_key')
        })
 
    df = pd.DataFrame(extracted_data)
    df['description'] = df['description'].apply(clean_description)
 
    df.to_csv(dataset_path, index=False)
 
    return "Dataset successfully updated in CSV file"
