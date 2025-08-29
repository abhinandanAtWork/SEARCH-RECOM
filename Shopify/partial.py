from flask import Flask, request, jsonify
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz
import pandas as pd
import re
import json
from collections import defaultdict
import nltk
from nltk.stem import PorterStemmer
from nltk.corpus import stopwords

# Download NLTK data (assumes it's pre-downloaded in the environment)
nltk.download('stopwords')
nltk.download('punkt')

app = Flask(__name__)

class NameProduct:
    def __init__(self, data_file: str, file_type: str = 'csv'):
        # Initialize stemmer and stop words
        self.stemmer = PorterStemmer()
        self.stop_words = set(stopwords.words('english'))
        
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer()
        self.df['name_lower'] = self.df['name_lower'].fillna('')
        self.df['name_processed'] = self.df['name_lower'].apply(self.preprocess_text)
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df['name_processed'])
        self.word_mapping = {
            "green shirt": "creased hunter green full sleeve shirt",
        }
        self.create_indexes()

    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        df['name_lower'] = df['name'].str.lower()
        df['sku_lower'] = df['sku'].astype(str).str.lower()
        df['description_lower'] = df['description'].astype(str).str.lower()
        return df[['id', 'name', 'name_lower', 'sku', 'sku_lower', 'price', 'image', 'description', 'description_lower', 'url_key']]

    def create_indexes(self):
        self.name_index = defaultdict(set)  # Use set for faster lookups
        self.sku_index = {}
        for idx, row in self.df.iterrows():
            name_words = re.findall(r'\w+', str(row['name_processed']))
            for word in name_words:
                self.name_index[word].add(idx)
            self.sku_index[row['sku_lower']] = idx

    def preprocess_text(self, text):
        words = re.findall(r'\w+', text.lower())
        words = [self.stemmer.stem(word) for word in words if word not in self.stop_words]
        return ' '.join(words)

    def compute_score(self, product, query_lower, query_words, tfidf_score, fuzzy_score):
        """Calculate a combined score for ranking products."""
        score = 0
        name_lower = product['name_lower']
        sku_lower = product['sku_lower']
        description_lower = product['description_lower']
        
        # Exact match boosts
        if query_lower == sku_lower:
            score += 5.0
        elif query_lower == name_lower:
            score += 4.0
        elif query_lower == description_lower:
            score += 3.5
        # Partial match boosts
        elif query_lower in sku_lower:
            score += 3.0
        elif query_lower in name_lower:
            score += 2.0
        elif query_lower in description_lower:
            score += 1.5
        # Query word matches
        name_words = set(name_lower.split())
        description_words = set(description_lower.split())
        matched_name_words = len(set(query_words) & name_words)
        matched_desc_words = len(set(query_words) & description_words)
        score += matched_name_words * 0.5 + matched_desc_words * 0.3
        # TF-IDF and fuzzy contributions
        score += tfidf_score * 1.5 + fuzzy_score / 100
        return score

    def search_name_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        if query_lower in self.word_mapping:
            query_lower = self.word_mapping[query_lower]

        query_processed = self.preprocess_text(query_lower)
        query_words = query_processed.split()

        # Exact SKU match - check this first for efficiency
        if query_lower in self.sku_index:
            product = self.df.iloc[self.sku_index[query_lower]]
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [{
                    "id": str(product["id"]),
                    "sku": str(product["sku"]),
                    "name": str(product["name"]),
                    "image": str(product.get("image", "No image")),
                    "price": float(product["price"]),
                    "description": str(product["description"]),
                    "url_key": str(product.get("url_key", "")),
                    "similarity": 100  # Perfect match for SKU
                }]
            }

        # If no exact SKU match, calculate similarity scores for all products' descriptions
        desc_results = []
        for _, product in self.df.iterrows():
            description = str(product['description_lower'])
            # Calculate different types of similarity scores
            ratio_score = fuzz.ratio(query_lower, description)
            partial_ratio = fuzz.partial_ratio(query_lower, description)
            token_sort_ratio = fuzz.token_sort_ratio(query_lower, description)
            
            # Combine scores with different weights
            similarity_score = (ratio_score * 0.4 + 
                             partial_ratio * 0.4 + 
                             token_sort_ratio * 0.2)
            
            # Include all products with their scores
            desc_results.append((product, similarity_score))
        
        # Sort by similarity score
        desc_results.sort(key=lambda x: x[1], reverse=True)
        
        # Take top matches for pagination
        total_items = len(desc_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total_items)
        
        # Format results
        products = [{
            "id": str(product["id"]),
            "sku": str(product["sku"]),
            "name": str(product["name"]),
            "price": float(product["price"]),
            "description": str(product["description"]),
            "image": str(product.get("image", "No image")),
            "url_key": str(product.get("url_key", "")),
            "similarity": score  # Including similarity score
        } for product, score in desc_results[start_idx:end_idx]]
        
        if len(desc_results) > 0:
            return {
                "page": page,
                "per_page": per_page,
                "total_items": total_items,
                "total_pages": total_pages,
                "products": products
            }

        # If no description matches, collect initial results
        search_results = set()  # Use set for unique IDs
        sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False, na=False)]
        search_results.update(sku_matches.index)

        # Number matches
        number_match = re.search(r'\b(?:no|number)?\s*(\d+)\b', query_lower)
        if number_match:
            number = number_match.group(1)
            exact_matches = self.df[
                (self.df['name_lower'].str.contains(rf'\b{number}\b', regex=True, na=False)) |
                (self.df['sku_lower'] == number)
            ]
            search_results.update(exact_matches.index)

        # Enhanced text search if needed
        if len(search_results) < 50:
            # TF-IDF similarity
            query_vec = self.vectorizer.transform([query_processed])
            cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

            # Fuzzy matching on processed names
            fuzzy_scores = [
                (idx, max(
                    fuzz.partial_ratio(query_lower, str(self.df.iloc[idx]['name_lower'])),
                    fuzz.partial_ratio(query_lower, str(self.df.iloc[idx]['sku_lower']))
                ))
                for idx in range(len(self.df))
            ]

            # Combine scores for all products
            combined_scores = []
            for idx in range(len(self.df)):
                product = self.df.iloc[idx]
                score = self.compute_score(
                    product,
                    query_lower,
                    query_words,
                    cosine_similarities[idx],
                    fuzzy_scores[idx][1]
                )
                if score > 0.1:  # Threshold to filter low-relevance results
                    combined_scores.append((idx, score))

            # Sort by score and limit results
            sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)[:250]
            search_results.update(idx for idx, score in sorted_results)

        # Convert to list of dictionaries
        unique_results = [self.df.iloc[idx].to_dict() for idx in search_results]

        # Sort with priority for exact matches and relevance
        unique_results.sort(key=lambda p: (
            0 if query_lower in str(p['name_lower']) or query_lower in str(p['sku_lower']) else 1,
            -self.compute_score(p, query_lower, query_words, 0, fuzz.partial_ratio(query_lower, str(p['name_lower'])))
        ))

        # Pagination
        total_items = len(unique_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total_items)
        paginated_results = unique_results[start_idx:end_idx]

        # Format results
        results = [{
            "id": str(product["id"]),
            "sku": str(product.get("sku", "N/A")),
            "name": product.get("name", "Unnamed Product"),
            "price": float(product.get("price", 0)),
            "description": str(product.get("description", "No description")),
            "image": str(product.get("image", "No image")),
            "url_key": str(product.get("url_key", ""))
        } for product in paginated_results]

        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": results
        }