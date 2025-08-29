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
cache = Cache(app, config={'CACHE_TYPE': 'simple'})
 
class NameProduct:
    def __init__(self, data_file: str, file_type: str ='csv'):
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer()
        self.df['name_lower']=self.df['name_lower'].fillna('')
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df['name_lower'])
        self.word_mapping = {
            "ds": "DZUS®",
            "hnge": "Hinge",
            "ro":"rotary",
            "lach":"latch",
            "pus":"push",
            "puss":"push",
        }
       
        self.create_indexes()
 
    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        df['name_lower'] = df['name'].str.lower()  
        df['sku_lower'] = df['sku'].astype(str).str.lower()
        return df[['id', 'name', 'name_lower', 'sku', 'sku_lower', 'price','image','description']]  
 
    def create_indexes(self):
        self.name_index = defaultdict(list)
        self.sku_index = {}
        for idx, row in self.df.iterrows():
            name_words = re.findall(r'\w+', str(row['name_lower']))
            for word in name_words:
                self.name_index[word].append(idx)
            self.sku_index[row['sku_lower']] = idx
 
   
    def search_name_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        print(query_lower,"partial.py")
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]
 
        # Direct SKU match
        if query_lower in self.sku_index:
            product = self.df.iloc[self.sku_index[query_lower]]
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [{
                    "id": int(product["id"]),
                    "sku": str(product["sku"]),
                    "name": str(product["name"]),
                    "image": str(product.get("image", "No image")),
                    "price": float(product["price"])
                }]
            }
 
        search_results = []
        sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False)]
        search_results.extend(sku_matches.to_dict('records'))
 
        number_match = re.search(r'\b(?:no|number)?\s*(\d+)\b', query_lower)
        if number_match:
            number = number_match.group(1)
            exact_matches = self.df[
                (self.df['name_lower'].str.contains(rf'\b{number}\b', regex=True)) |
                (self.df['sku_lower'] == number)
            ]
            exact_results = exact_matches.to_dict('records')
            search_results = exact_results + [r for r in search_results if r['id'] not in [er['id'] for er in exact_results]]
 
        if len(search_results) < 50:
            query_vec = self.vectorizer.transform([query_lower])
            cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
 
            fuzzy_scores = [
                (idx, max(fuzz.partial_ratio(query_lower, name), fuzz.partial_ratio(query_lower, sku)))
                for idx, name, sku in zip(self.df.index, self.df['name_lower'], self.df['sku_lower'])
            ]
 
            combined_scores = [
                (idx, (cosine_similarities[idx] + score / 100) / 2)
                for idx, score in fuzzy_scores
            ]
 
            sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
            top_results = sorted_results[:250]
 
            search_results.extend(self.df.iloc[idx].to_dict() for idx, score in top_results if score > 0.3 and self.df.iloc[idx]['id'] not in {r['id'] for r in search_results})
 
        unique_results = {product['id']: product for product in search_results}.values()
        unique_results = sorted(unique_results, key=lambda product: (
            0 if query_lower in str(product['name_lower']) or query_lower in str(product['sku_lower']) else 1,
            -len(str(product['name_lower'])) if query_lower in str(product['name_lower']) else -fuzz.partial_ratio(query_lower, str(product['name_lower']))
        ))
 
        remaining_products = self.df[~self.df['id'].isin({product['id'] for product in unique_results})].sample(frac=1).to_dict('records')
        unique_results = list(unique_results) + remaining_products
 
        total_items = len(unique_results)
        total_pages = (total_items + per_page - 1) // per_page
 
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = unique_results[start_idx:end_idx]
 
        results = [{
            "id": int(product["id"]),
            "sku": str(product.get("sku", "N/A")),
            "name": product.get("name", "Unnamed Product"),
            "price": float(product.get("price", 0)),
            "description": str(product.get("description", "No description")),
            "image": str(product.get("image", "No image")),
 
        } for product in paginated_results]
 
 
        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": results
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
# cache = Cache(app, config={"CACHE_TYPE": "simple"})


# class SassProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)
#         self.df["name_lower"] = self.df["name_lower"].fillna("")
#         self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
#         self.tfidf_matrix = self.vectorizer.fit_transform(
#             self.df["name_lower"] + " " + self.df["sku_lower"]
#         )
#         self.word_mapping = {
#             "ds": "DZUS®",
#             "hnge": "Hinge",
#             "ro": "rotary",
#             "lach":"latch",
#         }
#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
        
#         df["name_lower"] = df["name"].str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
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
#             ]
#         ]

#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = defaultdict(set)
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r"\w+", str(row["name_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)
            
#             sku = str(row["sku_lower"])
#             self.sku_index[sku].add(idx)
            
#             # Create partial SKU indexes
#             sku_parts = re.split(r'(-)', sku)
#             for i in range(len(sku_parts)):
#                 if sku_parts[i].isdigit():
#                     for j in range(1, min(3, len(sku_parts[i]) + 1)):
#                         for combo in self.generate_combinations(sku_parts[i], j):
#                             partial_sku = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                             self.sku_index[partial_sku].add(idx)

#     def generate_combinations(self, s, n):
#         if n == 0:
#             yield s
#         else:
#             for i in range(len(s)):
#                 for c in self.generate_combinations(s[:i] + s[i+1:], n-1):
#                     yield c

#     def search_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]
        
#         if query_lower in self.sku_index:
#             matches = list(self.sku_index[query_lower])
#             if matches:
#                 product = self.df.iloc[matches[0]]
#                 return {
#                     "page": 1,
#                     "per_page": 1,
#                     "total_items": 1,
#                     "products": [{
#                         "id": int(product["id"]),
#                         "sku": str(product["sku"]),
#                         "name": str(product["name"]),
#                         "image": str(product["image"]),
#                         "description": str(product["description"]),
#                         "price": str(product["price"]),
#                     }]
#                 }

#         search_results = set()

#         # SKU search with missing digits
#         sku_matches = self.sku_index.get(query_lower, set())
#         if not sku_matches:
#             # Try partial SKU matching
#             sku_parts = re.split(r'(-)', query_lower)
#             for i in range(len(sku_parts)):
#                 if sku_parts[i].isdigit():
#                     for j in range(1, min(3, len(sku_parts[i]) + 1)):
#                         for combo in self.generate_combinations(sku_parts[i], j):
#                             partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                             sku_matches.update(self.sku_index.get(partial_query, set()))
#         search_results.update(sku_matches)

#         # Word-based matching
#         query_words = re.findall(r"\w+", query_lower)
#         if len(query_words) >= 3:
#             word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
#             search_results.update(word_matches)

#         # If we have less than 250 results, use fuzzy matching to get more
#         if len(search_results) < 250:
#             fuzzy_matches = self.df[
#                 (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 70)) |
#                 (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 70))
#             ].index
#             search_results.update(fuzzy_matches)

#         # If we still have less than 250 results, add more products until we reach 250 or run out of products
#         if len(search_results) < 250:
#             remaining_products = set(self.df.index) - search_results
#             search_results.update(list(remaining_products)[:250 - len(search_results)])

#         # Sort results
#         sorted_results = sorted(
#             search_results,
#             key=lambda idx: (
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "sku_lower"])),
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "name_lower"])),
#             )
#         )

#         # Pagination
#         total_items = len(sorted_results)
#         total_pages = (total_items + per_page - 1) // per_page
#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = sorted_results[start_idx:end_idx]

#         results = [
#             {
#                 "id": int(self.df.loc[idx, "id"]),
#                 "sku": str(self.df.loc[idx, "sku"]),
#                 "name": str(self.df.loc[idx, "name"]),
#                 "price": float(self.df.loc[idx, "price"]),
#                 "description": str(self.df.loc[idx, "description"]),
#                 "image": str(self.df.loc[idx, "image"]),
#             }
#             for idx in paginated_results
#         ]

#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": results,
#         }
# # GOOD for SKU ID SEARCH







