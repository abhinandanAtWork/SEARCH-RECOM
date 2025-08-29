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
        self.df["search_text"] = self.df["name_lower"].fillna("") + " " + self.df["description"].fillna("")
        self.vectorizer = TfidfVectorizer()
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["search_text"])
        self.word_mapping = {
            "marshmallow": "marshmallow",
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

    def clean_price(self, price_str):
        price_str = re.sub(r'[^\d.,]', '', price_str)
        price_str = price_str.replace(',', '.')
        try:
            return float(price_str)
        except ValueError:
            return float('0.0')

    def create_indexes(self):
        self.name_index = defaultdict(list)
        self.sku_index = {}
        for idx, row in self.df.iterrows():
            name_words = re.findall(r"\w+", str(row["name_lower"]))
            for word in name_words:
                self.name_index[word].append(idx)
            self.sku_index[row["sku_lower"]] = idx

    def search_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        print(f"Query: {query_lower}")
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]

        # Exact SKU match
        if query_lower in self.sku_index:
            idx = self.sku_index[query_lower]
            product = self.df.iloc[idx]
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [{
                    "id": int(product["id"]),
                    "sku": str(product["sku"]),
                    "name": str(product["name"]),
                    "price": product["price"],
                    "description": str(product["description"]),
                    "image": str(product["image"]),
                    "url_key": str(product["url_key"]),
                }]
            }

        search_results = []
        # SKU partial matches
        sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False, na=False)]
        search_results.extend(sku_matches.to_dict('records'))

        # Number matches
        number_match = re.search(r'\b(?:no|number)?\s*(\d+)\b', query_lower)
        if number_match:
            number = number_match.group(1)
            exact_matches = self.df[
                (self.df['name_lower'].str.contains(rf'\b{number}\b', regex=True, na=False)) |
                (self.df['sku_lower'] == number)
            ]
            exact_results = exact_matches.to_dict('records')
            search_results = exact_results + [r for r in search_results if r['id'] not in [er['id'] for er in exact_results]]

        # TF-IDF and fuzzy matching if needed
        if len(search_results) < 50:
            query_vec = self.vectorizer.transform([query_lower])
            cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

            fuzzy_scores = [
                (idx, max(fuzz.partial_ratio(query_lower, str(search_text)), fuzz.partial_ratio(query_lower, str(sku))))
                for idx, search_text, sku in zip(self.df.index, self.df['search_text'], self.df['sku_lower'])
            ]

            combined_scores = [
                (idx, (cosine_similarities[idx] + score / 100) / 2)
                for idx, score in fuzzy_scores
            ]

            sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
            top_results = sorted_results[:250]

            search_results.extend(
                self.df.iloc[idx].to_dict()
                for idx, score in top_results
                if score > 0.3 and self.df.iloc[idx]['id'] not in {r['id'] for r in search_results}
            )

        # Remove duplicates and sort
        unique_results = {product['id']: product for product in search_results}.values()
        unique_results = sorted(unique_results, key=lambda product: (
            0 if query_lower in str(product['search_text']) or query_lower in str(product['sku_lower']) else 1,
            -len(str(product['search_text'])) if query_lower in str(product['search_text']) else -fuzz.partial_ratio(query_lower, str(product['search_text']))
        ))

        # Add remaining products
        remaining_products = self.df[~self.df['id'].isin({product['id'] for product in unique_results})].sample(frac=1).to_dict('records')
        unique_results = list(unique_results) + remaining_products

        # Pagination
        total_items = len(unique_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = unique_results[start_idx:end_idx]

        results = [
            {
                "id": int(product["id"]),
                "sku": str(product["sku"]),
                "name": str(product["name"]),
                "price": product["price"],
                "description": str(product["description"]),
                "image": str(product["image"]),
                "url_key": str(product["url_key"]),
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