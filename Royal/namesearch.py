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
# import itertools
 
# app = Flask(__name__)
# cache = Cache(app, config={"CACHE_TYPE": "simple"})
 
 
# class PassProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)
#         self.df["name_lower"] = self.df["name_lower"].fillna("")
#         self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
#         self.tfidf_matrix = self.vectorizer.fit_transform(
#              self.df["sku_lower"]
#         )
#         self.word_mapping = {
#             "S003": "ST-003",
#             "sald": "salad",
#             "try": "tray",
#             "lach": "latch",
#         }
#         self.create_indexes()
 
#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
 
#         df["name_lower"] = df["name"].str.lower()
#         df["url_key"] = df["url_key"].str.replace(r"\W+", "-").str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
 
#         df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
#         df["short_description"] = df["short_description"]
#         df["category_ids"] = df["category_ids"]
#         df["material"] = df["material"]
#         # df["stock_status"] = df["stock_status"]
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
#                 "short_description",
#                 "category_ids",
#                 "material",
#                 "url_key",
#                 # "stock_status"
#             ]
#         ]
       
#     def clean_price(self, price_str):
#         price_str = re.sub(r'[^\d.,]', '', price_str)
#         price_str = price_str.replace(',', '.')
#         try:
#             return float(price_str)
#         except ValueError:
#             return float('0.0')
   
#     def is_valid_sku(self, sku):
#         return re.match(r'^[a-zA-Z0-9-]+$', sku) is not None
 
#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = defaultdict(set)
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r"\w+", str(row["sku_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)
 
#             sku = str(row["sku_lower"])
#             self.sku_index[sku].add(idx)
 
#             # Create partial SKU indexes
#             sku_parts = re.split(r'(-)', sku)
#             for i in range(len(sku_parts)):
#                 if sku_parts[i].isalnum():
#                     for j in range(1, len(sku_parts[i])):
#                         for combo in self.generate_combinations(sku_parts[i], j):
#                             partial_sku = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                             self.sku_index[partial_sku].add(idx)
 
#     def generate_combinations(self, s, n):
#         return [''.join(c) for c in itertools.combinations(s, len(s) - n)]
 
#     def search_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         print(query_lower,"query_lower")
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]
#             print(query_lower,"query_lowersssssss")
 
#         search_results = set()
 
#         # Enhanced SKU search
#         if self.is_valid_sku(query_lower):
#             sku_matches = self.sku_index.get(query_lower, set())
#             if not sku_matches:
#                 sku_parts = re.split(r'(-)', query_lower)
#                 for i in range(len(sku_parts)):
#                     if sku_parts[i].isalnum():
#                         for j in range(1, len(sku_parts[i])):
#                             for combo in self.generate_combinations(sku_parts[i], j):
#                                 partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                                 sku_matches.update(self.sku_index.get(partial_query, set()))
#             search_results.update(sku_matches)
 
#         if not search_results:
#             query_words = re.findall(r"\w+", query_lower)
#             if len(query_words) >= 3:
#                 word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
#                 search_results.update(word_matches)
 
#         if len(search_results) < 250:
#             fuzzy_matches = self.df[
#                 (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85)) |
#                 (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85))
#             ].index
#             search_results.update(fuzzy_matches)
 
#         if len(search_results) < 250:
#             remaining_products = set(self.df.index) - search_results
#             search_results.update(list(remaining_products)[:250 - len(search_results)])
 
#         sorted_results = sorted(
#             search_results,
#             key=lambda idx: (
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "sku_lower"])),
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "name_lower"])),
#             )
#         )
 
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
#                 "price": self.df.loc[idx, "price"],
#                 "description": str(self.df.loc[idx, "description"]),
#                 "short_description": str(self.df.loc[idx, "short_description"]),
#                 "category_ids": str(self.df.loc[idx, "category_ids"]),
#                 "material": str(self.df.loc[idx, "material"]),
#                 # "stock_status": str(self.df.loc[idx, "stock_status"]),
#                 "image": str(self.df.loc[idx, "image"]),
#                 "url_key": str(self.df.loc[idx, "url_key"]),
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
# import itertools
 
# app = Flask(__name__)
# cache = Cache(app, config={"CACHE_TYPE": "simple"})
 
 
# class PassProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)
#         self.df["name_lower"] = self.df["name_lower"].fillna("")
#         self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
#         self.tfidf_matrix = self.vectorizer.fit_transform(
#              self.df["sku_lower"]
#         )
#         self.word_mapping = {
#             "S003": "ST-003",
#             "sald": "salad",
#             "try": "tray",
#             "lach": "latch",
#         }
#         self.create_indexes()
 
#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
 
#         df["name_lower"] = df["name"].str.lower()
#         df["url_key"] = df["url_key"].str.replace(r"\W+", "-").str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
 
#         df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
#         df["short_description"] = df["short_description"]
#         df["category_ids"] = df["category_ids"]
#         df["material"] = df["material"]
#         # df["stock_status"] = df["stock_status"]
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
#                 "short_description",
#                 "category_ids",
#                 "material",
#                 "url_key",
#                 # "stock_status"
#             ]
#         ]
       
#     def clean_price(self, price_str):
#         price_str = re.sub(r'[^\d.,]', '', price_str)
#         price_str = price_str.replace(',', '.')
#         try:
#             return float(price_str)
#         except ValueError:
#             return float('0.0')
   
#     def is_valid_sku(self, sku):
#         return re.match(r'^[a-zA-Z0-9-]+$', sku) is not None
 
#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = defaultdict(set)
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r"\w+", str(row["sku_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)
 
#             sku = str(row["sku_lower"])
#             self.sku_index[sku].add(idx)
 
#             # Create partial SKU indexes
#             sku_parts = re.split(r'(-)', sku)
#             for i in range(len(sku_parts)):
#                 if sku_parts[i].isalnum():
#                     for j in range(1, len(sku_parts[i])):
#                         for combo in self.generate_combinations(sku_parts[i], j):
#                             partial_sku = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                             self.sku_index[partial_sku].add(idx)
 
#     def generate_combinations(self, s, n):
#         return [''.join(c) for c in itertools.combinations(s, len(s) - n)]
 
#     def search_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         print(query_lower,"query_lower")
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]
#             print(query_lower,"query_lowersssssss")
 
#         search_results = set()

#         # Direct SKU Match
#         direct_sku_match = self.df[self.df['sku_lower'] == query_lower].index.tolist()
#         if direct_sku_match:
#             search_results.update(direct_sku_match)
            
#         # Enhanced SKU search -  only execute if direct match fails.
#         if not direct_sku_match:
#             if self.is_valid_sku(query_lower):
#                 sku_matches = self.sku_index.get(query_lower, set())
#                 if not sku_matches:
#                     sku_parts = re.split(r'(-)', query_lower)
#                     for i in range(len(sku_parts)):
#                         if sku_parts[i].isalnum():
#                             for j in range(1, len(sku_parts[i])):
#                                 for combo in self.generate_combinations(sku_parts[i], j):
#                                     partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                                     sku_matches.update(self.sku_index.get(partial_query, set()))
#                 search_results.update(sku_matches)
 
#         if not search_results:
#             query_words = re.findall(r"\w+", query_lower)
#             if len(query_words) >= 3:
#                 word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
#                 search_results.update(word_matches)
 
#         if len(search_results) < 250:
#             fuzzy_matches = self.df[
#                 (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85)) |
#                 (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85))
#             ].index
#             search_results.update(fuzzy_matches)
 
#         if len(search_results) < 250:
#             remaining_products = set(self.df.index) - search_results
#             search_results.update(list(remaining_products)[:250 - len(search_results)])
 
#         sorted_results = sorted(
#             search_results,
#             key=lambda idx: (
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "sku_lower"])),
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "name_lower"])),
#             )
#         )
 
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
#                 "price": self.df.loc[idx, "price"],
#                 "description": str(self.df.loc[idx, "description"]),
#                 "short_description": str(self.df.loc[idx, "short_description"]),
#                 "category_ids": str(self.df.loc[idx, "category_ids"]),
#                 "material": str(self.df.loc[idx, "material"]),
#                 # "stock_status": str(self.df.loc[idx, "stock_status"]),
#                 "image": str(self.df.loc[idx, "image"]),
#                 "url_key": str(self.df.loc[idx, "url_key"]),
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
# import itertools
 
# app = Flask(__name__)
# cache = Cache(app, config={"CACHE_TYPE": "simple"})
 
 
# class PassProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)
#         self.df["name_lower"] = self.df["name_lower"].fillna("")
#         self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
#         self.tfidf_matrix = self.vectorizer.fit_transform(
#              self.df["sku_lower"]
#         )
#         self.word_mapping = {
#             "S003": "ST-003",
#             "sald": "salad",
#             "try": "tray",
#             "lach": "latch",
#         }
#         self.create_indexes()
 
#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
 
#         df["name_lower"] = df["name"].str.lower()
#         df["url_key"] = df["url_key"].str.replace(r"\W+", "-").str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
 
#         df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
#         df["short_description"] = df["short_description"]
#         df["category_ids"] = df["category_ids"]
#         df["material"] = df["material"]
#         # df["stock_status"] = df["stock_status"]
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
#                 "short_description",
#                 "category_ids",
#                 "material",
#                 "url_key",
#                 # "stock_status"
#             ]
#         ]
       
#     def clean_price(self, price_str):
#         price_str = re.sub(r'[^\d.,]', '', price_str)
#         price_str = price_str.replace(',', '.')
#         try:
#             return float(price_str)
#         except ValueError:
#             return float('0.0')
   
#     def is_valid_sku(self, sku):
#         return re.match(r'^[a-zA-Z0-9-]+$', sku) is not None
 
#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.sku_index = defaultdict(set)
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r"\w+", str(row["sku_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)
 
#             sku = str(row["sku_lower"])
#             self.sku_index[sku].add(idx)
 
#             # Create partial SKU indexes
#             sku_parts = re.split(r'(-)', sku)
#             for i in range(len(sku_parts)):
#                 if sku_parts[i].isalnum():
#                     for j in range(1, len(sku_parts[i])):
#                         for combo in self.generate_combinations(sku_parts[i], j):
#                             partial_sku = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                             self.sku_index[partial_sku].add(idx)
 
#     def generate_combinations(self, s, n):
#         return [''.join(c) for c in itertools.combinations(s, len(s) - n)]
 
#     def search_products(self, query, page, per_page):
#         query_lower = query.lower().strip()
#         print(query_lower,"query_lower")
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]
#             print(query_lower,"query_lowersssssss")
 
#         # Direct SKU Match - Immediate Return
#         direct_sku_match = self.df[self.df['sku_lower'] == query_lower].index.tolist()
#         if direct_sku_match:
#             idx = direct_sku_match[0]  # Take the first match, if multiple exist (shouldn't)
#             product = {
#                 "id": int(self.df.loc[idx, "id"]),
#                 "sku": str(self.df.loc[idx, "sku"]),
#                 "name": str(self.df.loc[idx, "name"]),
#                 "price": self.df.loc[idx, "price"],
#                 "description": str(self.df.loc[idx, "description"]),
#                 "short_description": str(self.df.loc[idx, "short_description"]),
#                 "category_ids": str(self.df.loc[idx, "category_ids"]),
#                 "material": str(self.df.loc[idx, "material"]),
#                 "image": str(self.df.loc[idx, "image"]),
#                 "url_key": str(self.df.loc[idx, "url_key"]),
#             }
#             return {
#                 "page": 1,
#                 "per_page": 1,
#                 "total_items": 1,
#                 "total_pages": 1,
#                 "products": [product],
#             }

#         search_results = set()

#         # Enhanced SKU search -  only execute if direct match fails.

#         if self.is_valid_sku(query_lower):
#             sku_matches = self.sku_index.get(query_lower, set())
#             if not sku_matches:
#                 sku_parts = re.split(r'(-)', query_lower)
#                 for i in range(len(sku_parts)):
#                     if sku_parts[i].isalnum():
#                         for j in range(1, len(sku_parts[i])):
#                             for combo in self.generate_combinations(sku_parts[i], j):
#                                 partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                                 sku_matches.update(self.sku_index.get(partial_query, set()))
#             search_results.update(sku_matches)

#         if not search_results:
#             query_words = re.findall(r"\w+", query_lower)
#             if len(query_words) >= 3:
#                 word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
#                 search_results.update(word_matches)

#         if len(search_results) < 250:
#             fuzzy_matches = self.df[
#                 (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85)) |
#                 (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85))
#             ].index
#             search_results.update(fuzzy_matches)

#         if len(search_results) < 250:
#             remaining_products = set(self.df.index) - search_results
#             search_results.update(list(remaining_products)[:250 - len(search_results)])

#         sorted_results = sorted(
#             search_results,
#             key=lambda idx: (
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "sku_lower"])),
#                 -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "name_lower"])),
#             )
#         )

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
#                 "price": self.df.loc[idx, "price"],
#                 "description": str(self.df.loc[idx, "description"]),
#                 "short_description": str(self.df.loc[idx, "short_description"]),
#                 "category_ids": str(self.df.loc[idx, "category_ids"]),
#                 "material": str(self.df.loc[idx, "material"]),
#                 # "stock_status": str(self.df.loc[idx, "stock_status"]),
#                 "image": str(self.df.loc[idx, "image"]),
#                 "url_key": str(self.df.loc[idx, "url_key"]),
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
import itertools
 
app = Flask(__name__)
cache = Cache(app, config={"CACHE_TYPE": "simple"})
 
 
class PassProduct:
    def __init__(self, data_file: str, file_type: str = "csv"):
        self.df = self.load_data(data_file, file_type)
        self.df["name_lower"] = self.df["name_lower"].fillna("")
        self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3))
        self.tfidf_matrix = self.vectorizer.fit_transform(
             self.df["sku_lower"]
        )
        self.word_mapping = {
            "S003": "ST-003",
            "sald": "salad",
            "try": "tray",
            "lach": "latch",
        }
        self.create_indexes()
 
    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
 
        df["name_lower"] = df["name"].str.lower()
        df["url_key"] = df["url_key"].str.replace(r"\W+", "-").str.lower()
        df["sku_lower"] = df["sku"].astype(str).str.lower()
 
        df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
        df["short_description"] = df["short_description"]
        df["category_ids"] = df["category_ids"]
        df["material"] = df["material"]
        # df["stock_status"] = df["stock_status"]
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
                "short_description",
                "category_ids",
                "material",
                "url_key",
                # "stock_status"
            ]
        ]
       
    def clean_price(self, price_str):
        price_str = re.sub(r'[^\d.,]', '', price_str)
        price_str = price_str.replace(',', '.')
        try:
            return float(price_str)
        except ValueError:
            return float('0.0')
   
    def is_valid_sku(self, sku):
        return re.match(r'^[a-zA-Z0-9-]+$', sku) is not None
 
    def create_indexes(self):
        self.name_index = defaultdict(list)
        self.sku_index = defaultdict(set)
        for idx, row in self.df.iterrows():
            name_words = re.findall(r"\w+", str(row["sku_lower"]))
            for word in name_words:
                self.name_index[word].append(idx)
 
            sku = str(row["sku_lower"])
            self.sku_index[sku].add(idx)
 
            # Create partial SKU indexes
            sku_parts = re.split(r'(-)', sku)
            for i in range(len(sku_parts)):
                if sku_parts[i].isalnum():
                    for j in range(1, len(sku_parts[i])):
                        for combo in self.generate_combinations(sku_parts[i], j):
                            partial_sku = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
                            self.sku_index[partial_sku].add(idx)
 
    def generate_combinations(self, s, n):
        return [''.join(c) for c in itertools.combinations(s, len(s) - n)]
 
    def search_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        print(query_lower,"query_lower")
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]
            print(query_lower,"query_lowersssssss")
 
        # Direct SKU Match - Immediate Return
        direct_sku_match = self.df[self.df['sku_lower'] == query_lower].index.tolist()
        if direct_sku_match:
            idx = direct_sku_match[0]  # Take the first match, if multiple exist (shouldn't)
            product = {
                "id": int(self.df.loc[idx, "id"]),
                "sku": str(self.df.loc[idx, "sku"]),
                "name": str(self.df.loc[idx, "name"]),
                "price": self.df.loc[idx, "price"],
                "description": str(self.df.loc[idx, "description"]),
                "short_description": str(self.df.loc[idx, "short_description"]),
                "category_ids": str(self.df.loc[idx, "category_ids"]),
                "material": str(self.df.loc[idx, "material"]),
                "image": str(self.df.loc[idx, "image"]),
                "url_key": str(self.df.loc[idx, "url_key"]),
            }
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [product],
            }

        search_results = set()

        # Enhanced SKU search -  only execute if direct match fails.

        if self.is_valid_sku(query_lower):
            sku_matches = self.sku_index.get(query_lower, set())
            if not sku_matches:
                # Generate similar SKU combinations only if direct match fails
                sku_parts = re.split(r'(-)', query_lower)
                for i in range(len(sku_parts)):
                    if sku_parts[i].isalnum():
                        for j in range(1, len(sku_parts[i])):
                            for combo in self.generate_combinations(sku_parts[i], j):
                                partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
                                sku_matches.update(self.sku_index.get(partial_query, set()))
            search_results.update(sku_matches)

        if not search_results:
            query_words = re.findall(r"\w+", query_lower)
            if len(query_words) >= 3:
                word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
                search_results.update(word_matches)

        if len(search_results) < 250:
            fuzzy_matches = self.df[
                (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85)) |
                (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85))
            ].index
            search_results.update(fuzzy_matches)

        if len(search_results) < 250:
            remaining_products = set(self.df.index) - search_results
            search_results.update(list(remaining_products)[:250 - len(search_results)])

        sorted_results = sorted(
            search_results,
            key=lambda idx: (
                -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "sku_lower"])),
                -fuzz.partial_ratio(query_lower, str(self.df.loc[idx, "name_lower"])),
            )
        )

        total_items = len(sorted_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = sorted_results[start_idx:end_idx]

        results = [
            {
                "id": int(self.df.loc[idx, "id"]),
                "sku": str(self.df.loc[idx, "sku"]),
                "name": str(self.df.loc[idx, "name"]),
                "price": self.df.loc[idx, "price"],
                "description": str(self.df.loc[idx, "description"]),
                "short_description": str(self.df.loc[idx, "short_description"]),
                "category_ids": str(self.df.loc[idx, "category_ids"]),
                "material": str(self.df.loc[idx, "material"]),
                # "stock_status": str(self.df.loc[idx, "stock_status"]),
                "image": str(self.df.loc[idx, "image"]),
                "url_key": str(self.df.loc[idx, "url_key"]),
            }
            for idx in paginated_results
        ]
        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": results,
        }