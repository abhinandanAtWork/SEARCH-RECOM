from flask import Blueprint, request, jsonify, abort
from flask_bcrypt import Bcrypt
import re
import os
from utils.utils_dataset import load_dataset
import pandas as pd
from flask import Flask, request, jsonify, Blueprint
from southco.recommend import RecommendProduct
from southco.namesearch import PassProduct
from southco.partial import NameProduct
from flask import Flask, request, jsonify, abort
from dotenv import load_dotenv
from utils.utils_dataset import (
    load_dataset,
    verify_dataset_access,
    clean_description,
    get_dataset_details,
    reload_dataset,
)
import requests

staticMontes = Blueprint("staticMontes", __name__)

bcrypt = Bcrypt()
import nltk
from nltk import pos_tag, ne_chunk
from nltk.tokenize import word_tokenize

nltk.download('words')
nltk.download('maxent_ne_chunker')
nltk.download('averaged_perceptron_tagger')
nltk.download('maxent_ne_chunker_tab') 

all_datasets = {
    "totalboat": r"D:\Generic-Recomm\final.csv",
    "Monted": r"D:\Generic-Recomm\finals.csv",
    "Montes": r"C:\Generic_Recommendation\finals2.csv",
    "southco": r"D:\Generic-Recomm\southco_not_null - southco_not_null.csv",
    "Arteriors": r"C:\Generic_Recommendation\data_new.csv",
    "Salesforce": r"C:\Generic_Recommendation\utils\filtered1_products.csv",
    "Shopify": r"C:\Generic_Recommendation\utils\shopify_data.csv",
    "Rough": r"C:\Generic_Recommendation\finals2.csv",
    "Shopify_Test": r"C:\Generic_Recommendation\Shopify_Test.csv",
    "roylal_look": r"C:\Generic_Recommendation\royal_look.csv",
    "Shopify_Starlight":r"C:\Generic_Recommendation\Shopify_Starlight.csv",
    "southcoportuguese":r"C:\Generic_Recommendation\southcoportuguese.csv",
    "southcogerman":r"C:\Generic_Recommendation\southcogerman.csv",
    "southcofrench":r"C:\Generic_Recommendation\southcofrench.csv",
    "southcoitalian":r"C:\Generic_Recommendation\southcoitalian.csv",
    "southcojapanese":r"C:\Generic_Recommendation\southcojapanese.csv",
    "southcokorean":r"C:\Generic_Recommendation\southcokorean.csv",
    "southcospanish":r"C:\Generic_Recommendation\southcospanish.csv"
}


@staticMontes.route("/Openapi/AllProduct", methods=["GET"])
def get_all_product():
    dataset_key = request.args.get("dataset")
    try:
        dataset = load_dataset(dataset_key)
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))
        df = dataset["dataframe"]

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page

        if start_idx >= len(df):
            return jsonify({"products": []}), 200

        paginated_df = df[start_idx:end_idx]

        products = []
        for _, row in paginated_df.iterrows():
            product = {
                "id": row["id"],
                "sku": row["sku"],
                "name": row["name"],
                "price": row["price"],
                "description": str(row["description"]).replace('"', ""),
                "image": row["image"],
            }
            # Add `url_key` only if dataset is Montes and url_key is not NaN
            if (
                dataset_key == "Montes"
                and "url_key" in df.columns
                and pd.notna(row["url_key"])
            ):
                product["url_key"] = row["url_key"]

            if (
                dataset_key == "Shopify"
                and "url_key" in df.columns
                and pd.notna(row["url_key"])
            ):
                product["url_key"] = row["url_key"]

            if (
                dataset_key == "Montes_Test"
                and {
                    "url_key",
                    "short_description",
                    "category_ids",
                    "material",
                }.issubset(df.columns)
                and all(
                    pd.notna(row[col])
                    for col in [
                        "url_key",
                        "short_description",
                        "category_ids",
                        "material",
                    ]
                )
            ):
                product["url_key"] = row["url_key"]
                product["short_description"] = row["short_description"]
                product["category_ids"] = row["category_ids"]
                product["material"] = row["material"]
                product["stock_status"] = row["stock_status"]
                
            if (
                dataset_key == "Royal"
                and {
                    "url_key",
                    "short_description",
                    "category_ids",
                    "material",
                }.issubset(df.columns)
                and all(
                    pd.notna(row[col])
                    for col in [
                        "url_key",
                        "short_description",
                        "category_ids",
                        "material",
                    ]
                )
            ):
                product["url_key"] = row["url_key"]
                product["short_description"] = row["short_description"]
                product["category_ids"] = row["category_ids"]
                product["material"] = row["material"]
            if (
                dataset_key == "Shopify_Starlight"
                and "handle" in df.columns
                and pd.notna(row["handle"])
                and "variant_names" in df.columns
                and pd.notna(row["variant_names"])
            ):
                product["handle"] = row["handle"]
                product["variant_names"]=row["variant_names"]
       

            products.append(product)

        return jsonify({"products": products}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@staticMontes.route("/Openapi/search", methods=["GET"])
def search():
    dataset_key = request.args.get("dataset")

    if not dataset_key:
        return jsonify({"error": "Dataset key is required."}), 400

    try:
        dataset = load_dataset(dataset_key)
        query = request.args.get("query", "")
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))

        # Get filter parameters
        filters = {
            "price_min": request.args.get("price_min", type=float),
            "price_max": request.args.get("price_max", type=float),
            "status": request.args.get("status", type=int),
            "material": request.args.getlist("material"),
            "category_ids": request.args.getlist("category_ids")
        }

        if not query:
            return jsonify({"error": "Query parameter is required."}), 400

        # Get initial search results
        results = dataset["name_product"].search_name_products(query, page, per_page)
        
        # Apply filters if they exist
        if any(filters.values()):
            filtered_results = []
            for product in results:
                include_product = True
                
                # Price filter
                if filters["price_min"] is not None and float(product.get("price", 0)) < filters["price_min"]:
                    include_product = False
                if filters["price_max"] is not None and float(product.get("price", 0)) > filters["price_max"]:
                    include_product = False
                
                # Status filter
                if filters["status"] is not None and product.get("status") != filters["status"]:
                    include_product = False
                
                # Material filter
                if filters["material"] and product.get("material") not in filters["material"]:
                    include_product = False
                
                # Category filter
                if filters["category_ids"] and not any(cat in product.get("category_ids", "").split(",") for cat in filters["category_ids"]):
                    include_product = False
                
                if include_product:
                    filtered_results.append(product)
            
            results = filtered_results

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


@staticMontes.route("/Openapi/similar_product", methods=["POST"])
def get_similar_product():

    dataset_key = request.args.get("dataset")

    if not dataset_key:
        return jsonify({"error": "Dataset key is required."}), 400

    try:

        dataset = load_dataset(dataset_key)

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

@staticMontes.route("/Openapi/searchnames", methods=["GET"])
def searchnames():
    dataset_key = request.args.get("dataset")
    dataset = load_dataset(dataset_key)
 
    query = request.args.get("query", "").lower()
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20)) 
    
    if len(query) <= 2:
        return jsonify({"error": "Please enter at least 3 characters or more for search"}), 400
    
    if not query:
        return jsonify({"error": "Query parameter is required"}), 400
 
    if dataset_key == "totalboat" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query  # Updated regex to match lowercase
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
 
    elif dataset_key == "Montes" and re.match(r"^([a-z0-9]+-)+[a-z0-9]*$", query):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "Shopify" and re.match(r"^([a-z0-9]+-)+[a-z0-9]*$", query):
        results = dataset["pass_product"].search_products(query, page, per_page)

    elif dataset_key == "southco" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "southco_chinese" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "southcoportuguese" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "southcogerman" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "southcofrench" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "southcojapanese" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)

    elif dataset_key == "southcokorean" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
    
    elif dataset_key == "southcoitalian" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)


    elif dataset_key == "southcospanish" and re.match(
        r"^([a-z0-9]+-)+[a-z0-9]*$", query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)

    elif dataset_key == "Royal" and re.match(
        r'^([A-Za-z0-9]+-)+[A-Za-z0-9]+$', query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
        
    elif dataset_key == "Shopify_Starlight" and re.match(
        r'^([A-Za-z0-9]+-)+[A-Za-z0-9]+$', query
    ):
        results = dataset["pass_product"].search_products(query, page, per_page)
    else:
        results = dataset["name_product"].search_name_products(query, page, per_page)
    
    return jsonify(results)

@staticMontes.route("/Openapi/AllProduct_csv_data_Montes", methods=["GET"])
def update_csv_dataset():
    dataset_key = request.args.get("dataset")

    if not dataset_key:
        return jsonify({"error": "Dataset is required"}), 400

    try:
        url, access_token, dataset_path = get_dataset_details(dataset_key)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    all_items = []
    current_page = 1
    page_size = 1000

    while True:
        params = {
            "searchCriteria[currentPage]": current_page,
            "searchCriteria[filter_groups][0][filters][0][field]": "website_id",
            "searchCriteria[filter_groups][0][filters][0][value]": 2,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq",
            "searchCriteria[pageSize]": page_size,
        }

        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            return jsonify({"error": str(e)}), 500

        items = data.get("items", [])
        if not items:
            break

        all_items.extend(items)
        current_page += 1

        if current_page > 10:
            break

    extracted_data = []
    for item in all_items:
        status = item.get("status")

        if status != 1:
            continue

        custom_attributes = {
            attr["attribute_code"]: attr["value"]
            for attr in item.get("custom_attributes", [])
        }
        stock_status = item.get("extension_attributes", {}).get("stock_status")
        extracted_data.append(
            {
                "id": item.get("id"),
                "sku": item.get("sku"),
                "name": item.get("name"),
                "price": item.get("price"),
                "status": status,
                "description": custom_attributes.get("description"),
                "short_description": custom_attributes.get("short_description"),
                "image": custom_attributes.get("image"),
                "url_key": custom_attributes.get("url_key"),
                "material": custom_attributes.get("material"),
                "category_ids": custom_attributes.get("category_ids"),
                "stock_status": stock_status,
            }
        )

    df = pd.DataFrame(extracted_data)
    print(df.columns, "columns")
    df["description"] = df["description"].apply(clean_description)
    df["short_description"] = df["short_description"].apply(clean_description)

    df.to_csv(dataset_path, index=False)

    return "Dataset successfully updated in CSV file"

@staticMontes.route("/Openapi/add-data-to-dataset", methods=["POST"])
def add_data_to_dataset():
    data = request.get_json()
    dataset_name = data.get("dataset_name")

    # Get SKU and ID from request
    sku = data.get("sku")
    id_value = data.get("id")

    # If dataset is "Salesforce" and id is missing, assign id = sku
    if dataset_name == "Salesforce":
        if not id_value:
            id_value = sku  # Dynamically set ID to SKU if ID is not provided
        elif id_value != sku:
            return jsonify({"error": "For 'Salesforce' dataset, SKU must be the same as ID"}), 400

    new_data = {
        "id": id_value,
        "sku": sku,
        "name": data.get("name"),
        "price": data.get("price"),
        "description": data.get("description"),
        "image": data.get("image"),
        "url_key": data.get("url_key"),
        "status": data.get("status"),
    }

    # Validate that all fields are provided
    if not all([dataset_name, new_data["id"], new_data["sku"], new_data["name"], 
                new_data["price"], new_data["description"], new_data["image"], 
                new_data["url_key"], new_data["status"]]):
        return jsonify({"error": "All fields are required, including status and url_key"}), 400

    # Validate that status is 1
    if new_data["status"] != 1:
        return jsonify({"error": "Only products with status 1 can be added"}), 400

    if dataset_name not in all_datasets:
        return jsonify({"error": f"Dataset '{dataset_name}' does not exist"}), 404

    dataset_path = all_datasets[dataset_name]

    df = pd.read_csv(dataset_path)

    # Check for duplicate id or sku
    if new_data["id"] in df['id'].tolist():
        return jsonify({"error": "ID already exists"}), 400
    if new_data["sku"] in df['sku'].tolist():
        return jsonify({"error": "SKU already exists"}), 400

    # Add the new data
    new_data_df = pd.DataFrame([new_data])

    df = pd.concat([df, new_data_df], ignore_index=True)

    df.to_csv(dataset_path, index=False)
    
    reload_dataset(dataset_name)

    return jsonify({"message": "Data added to dataset successfully"}), 200

def reload_dataset(dataset_name):
    print(f"Reloading dataset: {dataset_name}") 

@staticMontes.route("/Openapi/delete-product", methods=["DELETE"])
def delete_product():
    data = request.get_json()
    dataset_name = data.get("dataset_name")
    product_id = data.get("id")

    # Validate input fields
    if not dataset_name or not product_id:
        return jsonify({"error": "Dataset name and product ID are required"}), 400

    # Check if the dataset exists
    if dataset_name not in all_datasets:
        return jsonify({"error": f"Dataset '{dataset_name}' does not exist"}), 404

    dataset_path = all_datasets[dataset_name]

    # Load the dataset
    try:
        df = pd.read_csv(dataset_path)
    except Exception as e:
        return jsonify({"error": f"Failed to load dataset: {str(e)}"}), 500

    # Check if the exact product_id exists
    if int(product_id) not in df["id"].tolist():
        return jsonify({"error": f"Product with ID '{product_id}' does not exist"}), 404

    # Delete the product with the exact ID match
    df = df[df["id"] != int(product_id)]

    # Save the updated dataset
    try:
        df.to_csv(dataset_path, index=False)
    except Exception as e:
        return jsonify({"error": f"Failed to save dataset: {str(e)}"}), 500

    # Reload the dataset
    reload_dataset(dataset_name)

    return (
        jsonify({"message": f"Product with ID '{product_id}' successfully deleted"}),
        200,
    )

@staticMontes.route("/Openapi/update-product", methods=["PUT"])
def update_product():
    data = request.get_json()

    dataset_name = data.get("dataset_name")
    product_id = data.get("id")
    updated_fields = {
        "name": data.get("name"),
        "price": data.get("price"),
        "image": data.get("image"),
        "description": data.get("description"),
        "sku": data.get("sku"),
    }

    if not dataset_name or not product_id:
        return jsonify({"error": "Dataset name and Product ID are required"}), 400

    if dataset_name not in all_datasets:
        return jsonify({"error": f"Dataset '{dataset_name}' does not exist"}), 404

    dataset_path = all_datasets[dataset_name]

    try:
        df = pd.read_csv(dataset_path)
    except Exception as e:
        return jsonify({"error": f"Failed to load dataset: {str(e)}"}), 500

    # Check if the product exists in the dataset
    if not df["id"].astype(str).str.contains(str(product_id)).any():
        return jsonify({"error": f"Product with ID '{product_id}' does not exist"}), 404

    # Update only the fields that are provided
    for field, value in updated_fields.items():
        if value is not None:
            df.loc[df["id"].astype(str) == str(product_id), field] = value

    # Save the updated dataset back to the file
    try:
        df.to_csv(dataset_path, index=False)
    except Exception as e:
        return jsonify({"error": f"Failed to save dataset: {str(e)}"}), 500

    reload_dataset(dataset_name)

    return (
        jsonify({"message": f"Product with ID '{product_id}' updated successfully"}),
        200,
    )

@staticMontes.route("/Openapi/AllProduct_csv_data_Royaloak", methods=["GET"])
def update_csv_dataset_royaloak():
    dataset_key = request.args.get("dataset")
    
    if dataset_key != "roylal_look":
        return jsonify({"error": "Invalid dataset key"}), 400
 
    try:
        url, access_token, dataset_path = get_dataset_details(dataset_key)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
 
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
 
    all_items = []
    current_page = 1
    page_size = 1000
 
    while True:
        params = {
            "searchCriteria[currentPage]": current_page,
            "searchCriteria[filter_groups][0][filters][0][field]": "status",
            "searchCriteria[filter_groups][0][filters][0][value]": 1,
            "searchCriteria[filter_groups][0][filters][0][condition_type]": "eq",
            "searchCriteria[pageSize]": page_size,
        }
 
        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            return jsonify({"error": str(e)}), 500
 
        items = data.get("items", [])
        if not items:
            break
 
        all_items.extend(items)
        current_page += 1
 
        if current_page > 10:
            break
 
    extracted_data = []
    for item in all_items:
        custom_attributes = {
            attr["attribute_code"]: attr["value"]
            for attr in item.get("custom_attributes", [])
        }
 
        extracted_data.append(
            {
                "id": item.get("id"),
                "sku": item.get("sku"),
                "name": item.get("name"),
                "price": item.get("price"),
                "status": item.get("status"),
                "description": custom_attributes.get("description"),
                "short_description": custom_attributes.get("short_description"),
                "image": custom_attributes.get("image"),
                "url_key": custom_attributes.get("url_key"),
                "category_ids": custom_attributes.get("category_ids"),
                # "meta_description": custom_attributes.get("meta_description"),
                "dimensions": custom_attributes.get("dimensions"),
            }
        )
 
    df = pd.DataFrame(extracted_data)
    print(df.columns, "columns")
    df["description"] = df["description"].apply(clean_description)
    df["short_description"] = df["short_description"].apply(clean_description)
 
    df.to_csv(dataset_path, index=False)
 
    return "Dataset successfully updated in CSV file"