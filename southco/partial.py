from flask import Flask, request, jsonify
from flask_caching import Cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz
import pandas as pd
import re
import json
from collections import defaultdict
import logging
from typing import List, Dict, Any, Tuple
import numpy as np
 
# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
cache = Cache(app, config={'CACHE_TYPE': 'simple'})

class NameProduct:
    def __init__(self, data_file: str, file_type: str = 'csv'):
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer(stop_words='english', max_features=5000)
        self.df['combined_text'] = self.df['name_lower'].fillna('') + ' ' + self.df['description'].fillna('')
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df['combined_text'])
        
        self.word_mapping = {
            "ds": "DZUS®",
            "hnge": "Hinge",
            "ro": "rotary",
            "lach": "latch",
            "pus": "push",
            "tive": "captive",
            "puss": "push",
        }
       
        self.create_indexes()
        logger.info(f"Initialized NameProduct with {len(self.df)} products")
 
    def load_data(self, data_file: str, file_type: str) -> pd.DataFrame:
        """Load and preprocess data"""
        try:
            if file_type == "csv":
                df = pd.read_csv(data_file)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")
            
            # Preprocess columns
            df['name_lower'] = df['name'].astype(str).str.lower()
            df['sku_lower'] = df['sku'].astype(str).str.lower()
            df['description_lower'] = df['description'].astype(str).str.lower()
            
            # Select and return required columns
            required_columns = ['id', 'name', 'name_lower', 'sku', 'sku_lower', 'price', 'image', 'description']
            return df[required_columns].copy()
            
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            raise
 
    def create_indexes(self) -> None:
        """Create search indexes for optimization"""
        try:
            self.name_index = defaultdict(list)
            self.sku_index = {}
            
            for idx, row in self.df.iterrows():
                # Index name words
                name_words = re.findall(r'\w+', str(row['name_lower']))
                for word in name_words:
                    if len(word) > 2:  # Only index meaningful words
                        self.name_index[word].append(idx)
                
                # Index SKU
                self.sku_index[row['sku_lower']] = idx
                
            logger.info("Search indexes created successfully")
            
        except Exception as e:
            logger.error(f"Error creating indexes: {e}")
            raise
    
    def extract_key_terms(self, product_name: str, product_desc: str = "") -> Dict[str, Any]:
        """Extract key identifying terms from product name and description"""
        try:
            combined_text = f"{product_name} {product_desc}".lower()
            
            # Extract key characteristics
            characteristics = {
                'base_terms': [],
                'technical_specs': [],
                'brand': '',
                'series': '',
                'material': '',
                'finish': ''
            }
            
            # Base product terms (most important for matching)
            base_terms = []
            if 'captive' in combined_text and 'screw' in combined_text:
                base_terms.append('captive_screw')
            elif 'latch' in combined_text:
                base_terms.append('latch')
            elif 'hinge' in combined_text:
                base_terms.append('hinge')
            elif 'handle' in combined_text:
                base_terms.append('handle')
            elif 'screw' in combined_text:
                base_terms.append('screw')
            elif 'fastener' in combined_text:
                base_terms.append('fastener')
            
            characteristics['base_terms'] = base_terms
            
            # Technical specifications
            tech_specs = []
            # Thread sizes
            thread_match = re.search(r'(\d+/\d+-\d+|\d+\.\d+mm|m\d+)', combined_text)
            if thread_match:
                tech_specs.append(thread_match.group(1))
            
            # Class/Series numbers
            class_match = re.search(r'(\d+)\s*class', combined_text)
            if class_match:
                characteristics['series'] = f"{class_match.group(1)}_class"
                tech_specs.append(f"{class_match.group(1)}_class")
            
            characteristics['technical_specs'] = tech_specs
            
            # Brand extraction
            if 'southco' in combined_text:
                characteristics['brand'] = 'southco'
            elif 'dzus' in combined_text:
                characteristics['brand'] = 'dzus'
            
            # Material
            materials = ['stainless', 'steel', 'aluminum', 'brass', 'zinc']
            for material in materials:
                if material in combined_text:
                    characteristics['material'] = material
                    break
            
            # Finish
            finishes = ['bright', 'chrome', 'black', 'passivated', 'plated']
            for finish in finishes:
                if finish in combined_text:
                    characteristics['finish'] = finish
                    break
            
            return characteristics
            
        except Exception as e:
            logger.error(f"Error extracting key terms: {e}")
            return {'base_terms': [], 'technical_specs': [], 'brand': '', 'series': '', 'material': '', 'finish': ''}
    
    def calculate_product_similarity(self, ref_chars: Dict, prod_chars: Dict) -> float:
        """Calculate how similar two products are based on their characteristics"""
        try:
            score = 0.0
            
            # Base terms matching (highest weight)
            if ref_chars['base_terms'] and prod_chars['base_terms']:
                common_base_terms = set(ref_chars['base_terms']) & set(prod_chars['base_terms'])
                if common_base_terms:
                    score += 0.5  # 50% for matching base terms
            
            # Technical specs matching
            if ref_chars['technical_specs'] and prod_chars['technical_specs']:
                common_specs = set(ref_chars['technical_specs']) & set(prod_chars['technical_specs'])
                if common_specs:
                    score += 0.2  # 20% for matching technical specs
            
            # Series matching
            if ref_chars['series'] and ref_chars['series'] == prod_chars['series']:
                score += 0.15  # 15% for same series
            
            # Brand matching
            if ref_chars['brand'] and ref_chars['brand'] == prod_chars['brand']:
                score += 0.1  # 10% for same brand
            
            # Material matching
            if ref_chars['material'] and ref_chars['material'] == prod_chars['material']:
                score += 0.03  # 3% for same material
            
            # Finish matching
            if ref_chars['finish'] and ref_chars['finish'] == prod_chars['finish']:
                score += 0.02  # 2% for same finish
            
            return score
            
        except Exception as e:
            logger.error(f"Error calculating similarity: {e}")
            return 0.0
    
    def find_similar_products(self, reference_product: Dict, all_products: List[Dict], max_results: int = 50) -> List[Dict]:
        """Find products similar to the reference product"""
        try:
            ref_chars = self.extract_key_terms(
                reference_product.get('name', ''), 
                reference_product.get('description', '')
            )
            
            logger.info(f"Reference product characteristics: {ref_chars}")
            
            similar_products = []
            
            for product in all_products:
                if product['id'] == reference_product['id']:
                    continue  # Skip the reference product itself
                
                prod_chars = self.extract_key_terms(
                    product.get('name', ''), 
                    product.get('description', '')
                )
                
                similarity_score = self.calculate_product_similarity(ref_chars, prod_chars)
                
                if similarity_score >= 0.3:  # Minimum 30% similarity
                    similar_products.append({
                        'product': product,
                        'similarity_score': similarity_score
                    })
            
            # Sort by similarity score (highest first)
            similar_products.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            # Return top results
            result_products = [item['product'] for item in similar_products[:max_results]]
            
            logger.info(f"Found {len(result_products)} similar products (from {len(similar_products)} candidates)")
            
            return result_products
            
        except Exception as e:
            logger.error(f"Error finding similar products: {e}")
            return []
    
    def perform_fuzzy_search(self, query_lower: str, existing_ids: set, limit: int = 200) -> List[Dict]:
        """Perform fuzzy search without parallel processing (Windows-compatible)"""
        try:
            query_vec = self.vectorizer.transform([query_lower])
            cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
            
            results = []
            
            # Process in smaller chunks to avoid memory issues
            chunk_size = 500
            total_products = len(self.df)
            
            for start_idx in range(0, total_products, chunk_size):
                end_idx = min(start_idx + chunk_size, total_products)
                chunk_df = self.df.iloc[start_idx:end_idx]
                
                for idx, (_, row) in enumerate(chunk_df.iterrows()):
                    actual_idx = start_idx + idx
                    
                    # Skip if already in results
                    if row['id'] in existing_ids:
                        continue
                    
                    # Calculate fuzzy scores
                    name_score = fuzz.partial_ratio(query_lower, str(row['name_lower']))
                    sku_score = fuzz.partial_ratio(query_lower, str(row['sku_lower']))
                    max_fuzzy_score = max(name_score, sku_score)
                    
                    # Combine with cosine similarity
                    combined_score = (cosine_similarities[actual_idx] * 0.6 + (max_fuzzy_score / 100) * 0.4)
                    
                    if combined_score > 0.25:  # Lower threshold for broader results
                        results.append({
                            'product': row.to_dict(),
                            'score': combined_score
                        })
                
                # Sort and limit results periodically to control memory
                if len(results) > limit * 2:
                    results.sort(key=lambda x: x['score'], reverse=True)
                    results = results[:limit]
            
            # Final sort and limit
            results.sort(key=lambda x: x['score'], reverse=True)
            return [item['product'] for item in results[:limit]]
            
        except Exception as e:
            logger.error(f"Error in fuzzy search: {e}")
            return []
   
    def search_name_products(self, query: str, page: int, per_page: int) -> Dict[str, Any]:
        """Enhanced search with exact matching priority"""
        try:
            query_lower = query.lower().strip()
            logger.info(f"Searching for: '{query_lower}'")
            
            # Apply word mapping
            if query_lower in self.word_mapping:
                mapped_query = self.word_mapping[query_lower]
                logger.info(f"Mapped '{query_lower}' to '{mapped_query}'")
                query_lower = mapped_query.lower()
 
            # Direct SKU match
            if query_lower in self.sku_index:
                product = self.df.iloc[self.sku_index[query_lower]]
                return self._format_single_product_response(product)
 
            # Collect initial search results
            search_results = []
            existing_ids = set()
            
            # 1. SKU partial matches
            sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False, na=False)]
            for _, row in sku_matches.iterrows():
                search_results.append(row.to_dict())
                existing_ids.add(row['id'])
 
            # 2. Direct name matches
            name_matches = self.df[self.df['name_lower'].str.contains(query_lower, regex=False, na=False)]
            for _, row in name_matches.iterrows():
                if row['id'] not in existing_ids:
                    search_results.append(row.to_dict())
                    existing_ids.add(row['id'])
 
            # 3. Number-based search
            number_match = re.search(r'\b(?:no|number)?\s*(\d+)\b', query_lower)
            if number_match:
                number = number_match.group(1)
                number_matches = self.df[
                    (self.df['name_lower'].str.contains(rf'\b{number}\b', regex=True, na=False)) |
                    (self.df['sku_lower'] == number)
                ]
                for _, row in number_matches.iterrows():
                    if row['id'] not in existing_ids:
                        search_results.append(row.to_dict())
                        existing_ids.add(row['id'])
 
            # 4. Fuzzy search if we need more results
            if len(search_results) < 100:
                fuzzy_results = self.perform_fuzzy_search(query_lower, existing_ids, 200)
                search_results.extend(fuzzy_results)
                existing_ids.update([p['id'] for p in fuzzy_results])
 
            # 5. Sort initial results by relevance
            search_results = self._sort_by_relevance(search_results, query_lower)
 
            # 6. Add random remaining products if needed
            if len(search_results) < 1000:
                remaining_df = self.df[~self.df['id'].isin(existing_ids)]
                if len(remaining_df) > 0:
                    sample_size = min(1000 - len(search_results), len(remaining_df))
                    remaining_sample = remaining_df.sample(n=sample_size, random_state=42)
                    search_results.extend(remaining_sample.to_dict('records'))
 
            search_results = search_results[:1000]  # Limit total results
            
            if not search_results:
                return self._format_empty_response(page, per_page)
            
            # Get the first (best matching) product
            first_product = search_results[0]
            logger.info(f"First product: {first_product.get('name', 'N/A')} (ID: {first_product.get('id', 'N/A')})")
            
            # Find similar products to the first one
            similar_products = self.find_similar_products(first_product, search_results[1:], 30)
            
            # Reorder: first_product + similar_products + remaining_products
            remaining_products = [p for p in search_results[1:] if p['id'] not in [sp['id'] for sp in similar_products]]
            final_results = [first_product] + similar_products + remaining_products
            
            logger.info(f"Final ordering: 1 first + {len(similar_products)} similar + {len(remaining_products)} others")
            
            return self._format_response(final_results, page, per_page, len(similar_products))
            
        except Exception as e:
            logger.error(f"Error in search_name_products: {e}")
            return self._format_error_response(str(e))
    
    def _sort_by_relevance(self, products: List[Dict], query: str) -> List[Dict]:
        """Sort products by relevance to query"""
        def relevance_score(product):
            name = str(product.get('name_lower', '')).lower()
            sku = str(product.get('sku_lower', '')).lower()
            
            # Exact matches get highest priority
            if query in name or query in sku:
                return 0
            
            # Partial matches
            name_ratio = fuzz.partial_ratio(query, name)
            sku_ratio = fuzz.partial_ratio(query, sku)
            
            # Return negative for descending sort
            return -(max(name_ratio, sku_ratio))
        
        return sorted(products, key=relevance_score)
    
    def _format_single_product_response(self, product: pd.Series) -> Dict[str, Any]:
        """Format response for single product match"""
        product_dict = {
            "id": int(product["id"]),
            "sku": str(product["sku"]),
            "name": str(product["name"]),
            "image": str(product.get("image", "No image")),
            "price": float(product["price"]),
            "description": str(product.get("description", "No description"))
        }
        
        return {
            "page": 1,
            "per_page": 1,
            "total_items": 1,
            "total_pages": 1,
            "similar_products_count": 0,
            "products": [product_dict]
        }
    
    def _format_response(self, products: List[Dict], page: int, per_page: int, similar_count: int) -> Dict[str, Any]:
        """Format the final response"""
        total_items = len(products)
        total_pages = (total_items + per_page - 1) // per_page
 
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = products[start_idx:end_idx]
 
        formatted_products = [{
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
            "similar_products_count": similar_count,
            "products": formatted_products
        }
    
    def _format_empty_response(self, page: int, per_page: int) -> Dict[str, Any]:
        """Format response when no products found"""
        return {
            "page": page,
            "per_page": per_page,
            "total_items": 0,
            "total_pages": 0,
            "similar_products_count": 0,
            "products": []
        }
    
    def _format_error_response(self, error_message: str) -> Dict[str, Any]:
        """Format error response"""
        return {
            "error": True,
            "message": error_message,
            "page": 1,
            "per_page": 0,
            "total_items": 0,
            "total_pages": 0,
            "similar_products_count": 0,
            "products": []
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
# import numpy as np

# app = Flask(__name__)
# cache = Cache(app, config={'CACHE_TYPE': 'simple'})

# class NameProduct:
#     def __init__(self, data_file: str, file_type: str = 'csv'):
#         self.df = self.load_data(data_file, file_type)
#         self.name_vectorizer = TfidfVectorizer()
#         self.description_vectorizer = TfidfVectorizer()
#         self.df['name_lower'] = self.df['name_lower'].fillna('')
#         self.df['description_lower'] = self.df['description_lower'].fillna('')
#         self.name_tfidf_matrix = self.name_vectorizer.fit_transform(self.df['name_lower'])
#         self.description_tfidf_matrix = self.description_vectorizer.fit_transform(self.df['description_lower'])
#         self.word_mapping = {
#             "ds": "DZUS®",
#             "hnge": "Hinge",
#             "ro": "rotary",
#             "lach": "latch",
#             "pus": "push",
#             "puss": "push",
#         }
#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
#         df['name_lower'] = df['name'].str.lower()
#         df['sku_lower'] = df['sku'].astype(str).str.lower()
#         df['description_lower'] = df['description'].str.lower()
#         return df[['id', 'name', 'name_lower', 'sku', 'sku_lower', 'price', 'image', 'description', 'description_lower']]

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

#         # Direct SKU match
#         if query_lower in self.sku_index:
#             product = self.df.iloc[self.sku_index[query_lower]]
#             return {
#                 "page": 1,
#                 "per_page": 1,
#                 "total_items": 1,
#                 "total_pages": 1,
#                 "products": [{
#                     "id": int(product["id"]),
#                     "sku": str(product["sku"]),
#                     "name": str(product["name"]),
#                     "image": str(product.get("image", "No image")),
#                     "price": float(product["price"])
#                 }]
#             }

#         # Calculate TF-IDF similarities for name and description
#         query_vec = self.name_vectorizer.transform([query_lower])
#         name_cosine_similarities = cosine_similarity(query_vec, self.name_tfidf_matrix).flatten()
#         description_query_vec = self.description_vectorizer.transform([query_lower])
#         description_cosine_similarities = cosine_similarity(description_query_vec, self.description_tfidf_matrix).flatten()

#         # Calculate fuzzy scores for name, SKU, and description
#         fuzzy_scores = [
#             max(fuzz.partial_ratio(query_lower, name), fuzz.partial_ratio(query_lower, sku), fuzz.partial_ratio(query_lower, description))
#             for name, sku, description in zip(self.df['name_lower'], self.df['sku_lower'], self.df['description_lower'])
#         ]

#         # Combined scores: max of TF-IDF and fuzzy scores
#         combined_scores = [
#             max(name_cosine_similarities[idx], description_cosine_similarities[idx], fuzzy_scores[idx] / 100)
#             for idx in range(len(self.df))
#         ]

#         # Create a list of (product, score, priority)
#         products_with_scores = []
#         for idx, row in self.df.iterrows():
#             product = row.to_dict()
#             score = combined_scores[idx]
#             if query_lower == str(product['sku_lower']):
#                 priority = 0  # Exact SKU match
#             elif query_lower in str(product['sku_lower']):
#                 priority = 1  # Partial SKU match
#             elif query_lower in str(product['name_lower']):
#                 priority = 2  # Name match
#             elif query_lower in str(product['description_lower']):
#                 priority = 3  # Description match
#             else:
#                 priority = 4  # Other
#             products_with_scores.append((product, score, priority))

#         # Sort products: first by priority, then by score descending
#         sorted_products = sorted(products_with_scores, key=lambda x: (x[2], -x[1]))

#         # Extract just the products
#         unique_results = [p for p, score, priority in sorted_products]

#         # Pagination
#         total_items = len(unique_results)
#         total_pages = (total_items + per_page - 1) // per_page
#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = unique_results[start_idx:end_idx]

#         results = [{
#             "id": int(product["id"]),
#             "sku": str(product.get("sku", "N/A")),
#             "name": product.get("name", "Unnamed Product"),
#             "price": float(product.get("price", 0)),
#             "description": str(product.get("description", "No description")),
#             "image": str(product.get("image", "No image")),
#         } for product in paginated_results]

#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": results
#         }