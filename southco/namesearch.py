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
#             "44-0-1-0": "44-10-16",
#             "D2-6B":"D2-GP-6B",
#             "hnge": "Hinge",
#             "ro": "rotary",
#             "lach": "latch",
#         }
#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")

#         df["name_lower"] = df["name"].str.lower()
#         df["sku_lower"] = df["sku"].astype(str).str.lower()

#         df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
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

#         search_results = set()

#         # Enhanced SKU search
#         if self.is_valid_sku(query_lower):
#             sku_matches = self.sku_index.get(query_lower, set())
#             if not sku_matches:
#                 # Try partial SKU matching
#                 sku_parts = re.split(r'(-)', query_lower)
#                 for i in range(len(sku_parts)):
#                     if sku_parts[i].isalnum():
#                         for j in range(1, len(sku_parts[i])):
#                             for combo in self.generate_combinations(sku_parts[i], j):
#                                 partial_query = ''.join(sku_parts[:i] + [combo] + sku_parts[i+1:])
#                                 sku_matches.update(self.sku_index.get(partial_query, set()))
#             search_results.update(sku_matches)

#         # If SKU search didn't yield results, fall back to word-based matching
#         if not search_results:
#             query_words = re.findall(r"\w+", query_lower)
#             if len(query_words) >= 3:
#                 word_matches = set.intersection(*[set(self.name_index.get(word, [])) for word in query_words[:3]])
#                 search_results.update(word_matches)

#         # If we have less than 250 results, use fuzzy matching to get more
#         if len(search_results) < 250:
#             fuzzy_matches = self.df[
#                 (self.df["sku_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85)) |
#                 (self.df["name_lower"].apply(lambda x: fuzz.partial_ratio(query_lower, x) > 85))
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
#                 "price": self.df.loc[idx, "price"],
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
            "44-0-1-0": "44-10-16",
            "D2-6B":"D2-GP-6B",
            "hnge": "Hinge",
            "ro": "rotary",
            "lach": "latch",
        }
        self.create_indexes()

    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        df["name_lower"] = df["name"].str.lower()
        df["sku_lower"] = df["sku"].astype(str).str.lower()

        df["price"] = df["price"].astype(str).apply(self.clean_price).astype(float)
        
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
        """Create SKU-only indexes for fast searching"""
        self.sku_index = defaultdict(set)
        self.prefix_index = defaultdict(set)
        self.pattern_index = defaultdict(set)
        
        for idx, row in self.df.iterrows():
            sku = str(row["sku_lower"])
            self.sku_index[sku].add(idx)

            # Create dynamic prefix indexes
            self._create_prefix_patterns(sku, idx)
            
            # Create pattern indexes for hyphenated SKUs
            self._create_pattern_indexes(sku, idx)

    def _create_prefix_patterns(self, sku, idx):
        """Create all meaningful prefixes for a SKU"""
        # Handle different separator types
        separators = ['-', '_', '.', ' ']
        
        for sep in separators:
            if sep in sku:
                parts = sku.split(sep)
                # Create cumulative prefixes
                for i in range(1, len(parts) + 1):
                    prefix = sep.join(parts[:i])
                    if len(prefix) >= 2:  # Only meaningful prefixes
                        self.prefix_index[prefix].add(idx)
                        # Also add with trailing separator for exact matching
                        if i < len(parts):
                            self.prefix_index[prefix + sep].add(idx)

    def _create_pattern_indexes(self, sku, idx):
        """Create pattern-based indexes for flexible matching"""
        # Extract alphanumeric segments
        segments = re.findall(r'[a-zA-Z0-9]+', sku)
        
        for segment in segments:
            if len(segment) >= 2:
                # Add full segment
                self.pattern_index[segment].add(idx)
                
                # Add meaningful substrings (3+ chars for letters, 2+ for numbers)
                if segment.isalpha() and len(segment) >= 3:
                    for i in range(len(segment) - 2):
                        self.pattern_index[segment[i:i+3]].add(idx)
                elif segment.isdigit() and len(segment) >= 2:
                    for i in range(len(segment) - 1):
                        self.pattern_index[segment[i:i+2]].add(idx)

    def _get_dynamic_pattern_matches(self, query):
        """Find matches based on dynamic pattern recognition"""
        matches = set()
        query_clean = query.lower().strip()
        
        # Direct prefix matching
        if query_clean in self.prefix_index:
            matches.update(self.prefix_index[query_clean])
        
        # Pattern-based matching for partial queries
        query_segments = re.findall(r'[a-zA-Z0-9]+', query_clean)
        
        for segment in query_segments:
            if segment in self.pattern_index:
                matches.update(self.pattern_index[segment])
        
        # Handle queries ending with separator (like "p2-", "44-")
        if query_clean.endswith('-') or query_clean.endswith('_'):
            base_query = query_clean[:-1]
            # Find all SKUs that start with this pattern
            for sku in self.df['sku_lower']:
                if str(sku).startswith(query_clean):
                    idx = self.df[self.df['sku_lower'] == sku].index
                    if not idx.empty:
                        matches.update(idx)
        
        return matches

    def _calculate_relevance_score(self, query, sku):
        """Calculate relevance score based only on SKU matching"""
        query_lower = query.lower()
        sku_lower = str(sku).lower()
        
        score = 0
        
        # Exact SKU match gets highest score
        if query_lower == sku_lower:
            score += 1000
        
        # SKU starts with query gets high score
        elif sku_lower.startswith(query_lower):
            score += 800
        
        # Query starts with SKU (partial input) gets high score
        elif query_lower.startswith(sku_lower.split('-')[0]) and '-' in sku_lower:
            score += 700
        
        # Partial matching within SKU
        elif query_lower in sku_lower:
            score += 500
        
        # Position-based scoring (earlier matches get higher scores)
        if query_lower in sku_lower:
            position = sku_lower.find(query_lower)
            score += max(0, 100 - position * 5)  # Earlier positions get more points
        
        return score

    def search_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        print(f"Searching for SKU: {query_lower}")
        
        # Apply word mapping if exists
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]

        search_results = set()

        # 1. Dynamic pattern-based search for SKUs
        pattern_matches = self._get_dynamic_pattern_matches(query_lower)
        search_results.update(pattern_matches)

        # 2. Enhanced SKU exact and partial matching
        if self.is_valid_sku(query_lower):
            # Direct SKU lookup
            if query_lower in self.sku_index:
                search_results.update(self.sku_index[query_lower])
            
            # Prefix matching for SKUs
            for sku in self.df['sku_lower']:
                sku_str = str(sku)
                if sku_str.startswith(query_lower) or query_lower in sku_str:
                    idx = self.df[self.df['sku_lower'] == sku].index
                    if not idx.empty:
                        search_results.update(idx)

        # If no relevant SKU matches found, return empty results
        if not search_results:
            return {
                "page": page,
                "per_page": per_page,
                "total_items": 0,
                "total_pages": 0,
                "products": [],
            }

        # Convert to list and calculate SKU relevance scores
        results_with_scores = []
        for idx in search_results:
            try:
                row = self.df.loc[idx]
                score = self._calculate_relevance_score(
                    query_lower, 
                    row["sku_lower"]
                )
                # Only include results with meaningful scores
                if score > 0:
                    results_with_scores.append((idx, score))
            except KeyError:
                continue

        # Sort by relevance score (descending)
        results_with_scores.sort(key=lambda x: x[1], reverse=True)
        sorted_results = [idx for idx, score in results_with_scores]

        # Pagination
        total_items = len(sorted_results)
        total_pages = (total_items + per_page - 1) // per_page if total_items > 0 else 1
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = sorted_results[start_idx:end_idx]

        # Format results
        results = []
        for idx in paginated_results:
            try:
                row = self.df.loc[idx]
                results.append({
                    "id": int(row["id"]),
                    "sku": str(row["sku"]),
                    "name": str(row["name"]),
                    "price": row["price"],
                    "description": str(row["description"]),
                    "image": str(row["image"]),
                })
            except (KeyError, ValueError):
                continue

        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": results,
        }
