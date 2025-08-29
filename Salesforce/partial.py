from flask import Flask, request, jsonify
from flask_caching import Cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz
import pandas as pd
import re
import json
from joblib import Parallel, delayed
from collections import defaultdict

app = Flask(__name__)
cache = Cache(app, config={"CACHE_TYPE": "simple"})


class NameProduct:
    def __init__(self, data_file: str, file_type: str = "csv"):
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer()
        self.df["search_text"] = (
            self.df["name_lower"].fillna("") + " " + self.df["description"].fillna("")
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["search_text"])
        self.word_mapping = {
            "spun": "spoon",
            "sald": "salad",
            "try": "tray",
            "plater": "platter",
            "bnn": "bnana",
            "bna": "bnana",
            "dinerplate": "DinnerPlate",
            "cmlachT": "Cam Latch T",
        }

        self.create_indexes()

    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        df["name_lower"] = df["name"].str.lower()
        df["sku_lower"] = df["sku"].astype(str).str.lower()
        df["description"] = df["description"].str.lower().fillna("")
        return df[
            [
                "id",
                "name",
                "name_lower",
                "sku",
                "sku_lower",
                "price",
                "image",
                "description",
                "url_key",
            ]
        ]

    def create_indexes(self):
        self.name_index = defaultdict(list)
        self.description_index = defaultdict(list)
        self.sku_index = {}

        for idx, row in self.df.iterrows():
            # Index words from name
            name_words = re.findall(r"\w+", str(row["name_lower"]))
            for word in name_words:
                self.name_index[word].append(idx)

            # Index words from description
            desc_words = re.findall(r"\w+", str(row["description"]))
            for word in desc_words:
                self.description_index[word].append(idx)

            self.sku_index[row["sku_lower"]] = idx

    def search_name_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]

        # Check for exact SKU match
        if query_lower in self.sku_index:
            product = self.df.iloc[self.sku_index[query_lower]]
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [
                    {
                        "id": str(product["id"]),
                        "sku": str(product["sku"]),
                        "name": str(product["name"]),
                        "image": str(product.get("image", "No image")),
                        "price": float(product["price"]),
                        "url_key": str(product.get("url_key", "")),
                        "description": str(product.get("description", "")),
                    }
                ],
            }

        search_results = []

        # Search in SKUs
        sku_matches = self.df[
            self.df["sku_lower"].str.contains(query_lower, regex=False)
        ]
        search_results.extend(sku_matches.to_dict("records"))

        # Search for numbers in name and SKU
        number_match = re.search(r"\b(?:no|number)?\s*(\d+)\b", query_lower)
        if number_match:
            number = number_match.group(1)
            exact_matches = self.df[
                (self.df["name_lower"].str.contains(rf"\b{number}\b", regex=True))
                | (self.df["sku_lower"] == number)
            ]
            exact_results = exact_matches.to_dict("records")
            search_results = exact_results + [
                r
                for r in search_results
                if r["id"] not in [er["id"] for er in exact_results]
            ]

        # Perform semantic search if we don't have enough results
        if len(search_results) < 50:
            # Get description matches
            description_matches = self.df[
                self.df["description"].str.contains(query_lower, case=False, na=False)
            ]
            search_results.extend(description_matches.to_dict("records"))

            # Calculate TF-IDF similarity
            query_vec = self.vectorizer.transform([query_lower])
            cosine_similarities = cosine_similarity(
                query_vec, self.tfidf_matrix
            ).flatten()

            # Calculate fuzzy match scores for both name and description
            fuzzy_scores = [
                (
                    idx,
                    max(
                        fuzz.partial_ratio(query_lower, name),
                        fuzz.partial_ratio(query_lower, sku),
                        fuzz.partial_ratio(query_lower, desc),
                    ),
                )
                for idx, (name, sku, desc) in enumerate(
                    zip(
                        self.df["name_lower"],
                        self.df["sku_lower"],
                        self.df["description"],
                    )
                )
            ]

            # Combine TF-IDF and fuzzy scores
            combined_scores = [
                (idx, (cosine_similarities[idx] + score / 100) / 2)
                for idx, score in fuzzy_scores
            ]

            sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
            top_results = sorted_results[:250]

            # Add high-scoring results
            search_results.extend(
                self.df.iloc[idx].to_dict()
                for idx, score in top_results
                if score > 0.2231
                and self.df.iloc[idx]["id"] not in {r["id"] for r in search_results}
            )

        # Remove duplicates and sort results
        unique_results = {product["id"]: product for product in search_results}.values()
        unique_results = sorted(
            unique_results,
            key=lambda product: (
                (
                    0
                    if (
                        query_lower in str(product["name_lower"])
                        or query_lower in str(product["sku_lower"])
                        or query_lower in str(product["description"])
                    )
                    else 1
                ),
                (
                    -len(str(product["name_lower"]))
                    if query_lower in str(product["name_lower"])
                    else -max(
                        fuzz.partial_ratio(query_lower, str(product["name_lower"])),
                        fuzz.partial_ratio(query_lower, str(product["description"])),
                    )
                ),
            ),
        )

        # Add remaining products
        remaining_products = (
            self.df[~self.df["id"].isin({product["id"] for product in unique_results})]
            .sample(frac=1)
            .to_dict("records")
        )
        unique_results = list(unique_results) + remaining_products
        # Paginate results
        total_items = len(unique_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = unique_results[start_idx:end_idx]

        # Format results
        results = [
            {
                "id": str(product["id"]),
                "sku": str(product.get("sku", "N/A")),
                "name": product.get("name", "Unnamed Product"),
                "price": float(product.get("price", 0)),
                "description": str(product.get("description", "No description")),
                "image": str(product.get("image", "No image")),
                "url_key": str(product.get("url_key", "")),
            }
            for product in paginated_results
        ]

        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": results,
        }




# from flask import Flask, request, jsonify
# from flask_caching import Cache
# from sklearn.feature_extraction.text import TfidfVectorizer
# from sklearn.metrics.pairwise import cosine_similarity
# from fuzzywuzzy import fuzz
# import pandas as pd
# import re
# import json
# from joblib import Parallel, delayed
# from collections import defaultdict

# app = Flask(__name__)
# cache = Cache(app, config={'CACHE_TYPE': 'simple'})

# class NameProduct:
#     def __init__(self, data_file: str, file_type: str ='csv'):
#         self.df = self.load_data(data_file, file_type)
#         self.vectorizer = TfidfVectorizer()
#         self.df['name_lower']=self.df['name_lower'].fillna('')
#         self.tfidf_matrix = self.vectorizer.fit_transform(self.df['name_lower'])
#         self.word_mapping = {
#             "spun": "spoon",
#             "sald": "salad",
#             "try": "tray",
#             "plater":"platter",
#             "bnn":"bnana",
#             "bna":"bnana",
#             "dinerplate":"DinnerPlate",
#             "":"",
#             "cmlachT":"Cam Latch T",
#         }

#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
#         df['name_lower'] = df['name'].str.lower()
#         df['sku_lower'] = df['sku'].astype(str).str.lower()
#         return df[['id', 'name', 'name_lower', 'sku', 'sku_lower', 'price','image','description']]

#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = {}
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r'\w+', str(row['name_lower']))
#             for word in name_words:
#                 self.name_index[word].append(idx)
#             self.sku_index[row['sku_lower']] = idx


#     def search_name_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]

#         if query_lower in self.sku_index:
#             product = self.df.iloc[self.sku_index[query_lower]]
#             return {
#                 "page": 1,
#                 "per_page": 1,
#                 "total_items": 1,
#                 "total_pages": 1,
#                 "products": [{
#                     "id": str(product["id"]),
#                     "sku": str(product["sku"]),
#                     "name": str(product["name"]),
#                     "image": str(product.get("image", "No image")),
#                     "price": float(product["price"]),
#                     # "url_key": str(product.get("url_key", ""))
#                 }]
#             }

#         search_results = []
#         sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False)]
#         search_results.extend(sku_matches.to_dict('records'))

#         number_match = re.search(r'\b(?:no|number)?\s*(\d+)\b', query_lower)
#         if number_match:
#             number = number_match.group(1)
#             exact_matches = self.df[
#                 (self.df['name_lower'].str.contains(rf'\b{number}\b', regex=True)) |
#                 (self.df['sku_lower'] == number)
#             ]
#             exact_results = exact_matches.to_dict('records')
#             search_results = exact_results + [r for r in search_results if r['id'] not in [er['id'] for er in exact_results]]

#         if len(search_results) < 50:
#             query_vec = self.vectorizer.transform([query_lower])
#             cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

#             fuzzy_scores = [
#                 (idx, max(fuzz.partial_ratio(query_lower, name), fuzz.partial_ratio(query_lower, sku)))
#                 for idx, name, sku in zip(self.df.index, self.df['name_lower'], self.df['sku_lower'])
#             ]

#             combined_scores = [
#                 (idx, (cosine_similarities[idx] + score / 100) / 2)
#                 for idx, score in fuzzy_scores
#             ]

#             sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
#             top_results = sorted_results[:250]

#             search_results.extend(self.df.iloc[idx].to_dict() for idx, score in top_results if score > 0.3 and self.df.iloc[idx]['id'] not in {r['id'] for r in search_results})

#         unique_results = {product['id']: product for product in search_results}.values()
#         unique_results = sorted(unique_results, key=lambda product: (
#             0 if query_lower in str(product['name_lower']) or query_lower in str(product['sku_lower']) else 1,
#             -len(str(product['name_lower'])) if query_lower in str(product['name_lower']) else -fuzz.partial_ratio(query_lower, str(product['name_lower']))
#         ))

#         remaining_products = self.df[~self.df['id'].isin({product['id'] for product in unique_results})].sample(frac=1).to_dict('records')
#         unique_results = list(unique_results) + remaining_products

#         total_items = len(unique_results)
#         total_pages = (total_items + per_page - 1) // per_page

#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = unique_results[start_idx:end_idx]

#         results = [{
#             "id": str(product["id"]),
#             "sku": str(product.get("sku", "N/A")),
#             "name": product.get("name", "Unnamed Product"),
#             "price": float(product.get("price", 0)),
#             "description": str(product.get("description", "No description")),
#             "image": str(product.get("image", "No image")),
#             # "url_key":str(product.get("url_key", ""))

#         } for product in paginated_results]


#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": results
#         }

# from flask import Flask, request, jsonify
# from flask_caching import Cache
# from sklearn.feature_extraction.text import TfidfVectorizer
# from sklearn.metrics.pairwise import cosine_similarity
# from fuzzywuzzy import fuzz
# import pandas as pd
# import re
# import json
# from joblib import Parallel, delayed
# from collections import defaultdict

# app = Flask(__name__)
# cache = Cache(app, config={"CACHE_TYPE": "simple"})


# class NameProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)
#         self.vectorizer = TfidfVectorizer()
#         self.df["name_lower"] = (
#             self.df["name_lower"].fillna("") + " " + self.df["description"].fillna("")
#         )
#         self.tfidf_matrix = self.vectorizer.fit_transform(self.df["name_lower"])
#         self.word_mapping = {
#             "spun": "spoon",
#             "sald": "salad",
#             "try": "tray",
#             "plater": "platter",
#             "bnn": "bnana",
#             "bna": "bnana",
#             "dinerplate": "DinnerPlate",
#             # "ceramic pitcher":"pitcher",
#             "cmlachT": "Cam Latch T",
#         }

#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
#         df["name_lower"] = df["name"].str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
#         df["description"] = df["description"].str.lower().fillna("")
#         return df[
#             [
#                 "id",
#                 "name",
#                 "name_lower",
#                 "sku",
#                 "sku_lower",
#                 "price",
#                 "image",
#                 "description",
#                 "url_key",
#             ]
#         ]

#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = {}
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r"\w+", str(row["name_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)
#             self.sku_index[row["sku_lower"]] = idx

#     def search_name_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]

#         if query_lower in self.sku_index:
#             product = self.df.iloc[self.sku_index[query_lower]]
#             return {
#                 "page": 1,
#                 "per_page": 1,
#                 "total_items": 1,
#                 "total_pages": 1,
#                 "products": [
#                     {
#                         "id": str(product["id"]),
#                         "sku": str(product["sku"]),
#                         "name": str(product["name"]),
#                         "image": str(product.get("image", "No image")),
#                         "price": float(product["price"]),
#                         "url_key": str(product.get("url_key", "")),
#                     }
#                 ],
#             }

#         search_results = []
#         sku_matches = self.df[
#             self.df["sku_lower"].str.contains(query_lower, regex=False)
#         ]
#         search_results.extend(sku_matches.to_dict("records"))

#         number_match = re.search(r"\b(?:no|number)?\s*(\d+)\b", query_lower)
#         if number_match:
#             number = number_match.group(1)
#             exact_matches = self.df[
#                 (self.df["name_lower"].str.contains(rf"\b{number}\b", regex=True))
#                 | (self.df["sku_lower"] == number)
#             ]
#             exact_results = exact_matches.to_dict("records")
#             search_results = exact_results + [
#                 r
#                 for r in search_results
#                 if r["id"] not in [er["id"] for er in exact_results]
#             ]

#         if len(search_results) < 50:
#             query_vec = self.vectorizer.transform([query_lower])
#             cosine_similarities = cosine_similarity(
#                 query_vec, self.tfidf_matrix
#             ).flatten()

#             fuzzy_scores = [
#                 (
#                     idx,
#                     max(
#                         fuzz.partial_ratio(query_lower, name),
#                         fuzz.partial_ratio(query_lower, sku),
#                     ),
#                 )
#                 for idx, name, sku in zip(
#                     self.df.index, self.df["name_lower"], self.df["sku_lower"]
#                 )
#             ]

#             combined_scores = [
#                 (idx, (cosine_similarities[idx] + score / 100) / 2)
#                 for idx, score in fuzzy_scores
#             ]

#             sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
#             top_results = sorted_results[:250]

#             search_results.extend(
#                 self.df.iloc[idx].to_dict()
#                 for idx, score in top_results
#                 if score > 0.2231
#                 and self.df.iloc[idx]["id"] not in {r["id"] for r in search_results}
#             )
#             print(top_results,"top")


#         unique_results = {product["id"]: product for product in search_results}.values()
#         unique_results = sorted(
#             unique_results,
#             key=lambda product: (
#                 (
#                     0
#                     if query_lower in str(product["name_lower"])
#                     or query_lower in str(product["sku_lower"])
#                     else 1
#                 ),
#                 (
#                     -len(str(product["name_lower"]))
#                     if query_lower in str(product["name_lower"])
#                     else -fuzz.partial_ratio(query_lower, str(product["name_lower"]))
#                 ),
#             ),
#         )

#         remaining_products = (
#             self.df[~self.df["id"].isin({product["id"] for product in unique_results})]
#             .sample(frac=1)
#             .to_dict("records")
#         )
#         unique_results = list(unique_results) + remaining_products

#         total_items = len(unique_results)
#         total_pages = (total_items + per_page - 1) // per_page

#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = unique_results[start_idx:end_idx]

#         results = [
#             {
#                 "id": str(product["id"]),
#                 "sku": str(product.get("sku", "N/A")),
#                 "name": product.get("name", "Unnamed Product"),
#                 "price": float(product.get("price", 0)),
#                 "description": str(product.get("description", "No description")),
#                 "image": str(product.get("image", "No image")),
#                 "url_key": str(product.get("url_key", "")),
#             }
#             for product in paginated_results
#         ]

#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": results,
#         }
