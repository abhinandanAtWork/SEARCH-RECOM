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

# class SassProduct:
#     def __init__(self, data_file: str, file_type: str ='csv'):
#         self.df = self.load_data(data_file, file_type)
#         self.vectorizer = TfidfVectorizer()
#         self.df['name_lower']=self.df['name_lower'].fillna('')
#         self.tfidf_matrix = self.vectorizer.fit_transform(self.df['name_lower'])
#         self.word_mapping = {
#             "ds": "DZUS®",
#             "hnge": "Hinge",
#             "ro":"rotary",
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


#     def search_products(self, query, page, per_page):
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

#         search_results = []
#         normalized_query = '-'.join(part.lstrip('0') or '0' for part in query_lower.lstrip('-').split('-'))
#         flexible_sku_pattern = re.sub(r'(\d+)', r'0*\1', normalized_query)
#         # flexible_sku_pattern = re.sub(r'(\d+)', r'(\\d*)', normalized_query)
#         sku_matches = self.df[self.df['sku_lower'].str.contains(flexible_sku_pattern, regex=True)]
#         search_results = sku_matches.to_dict('records')


#         # sku_matches = self.df[self.df['sku_lower'].str.contains(query_lower, regex=False)]
#         # search_results.extend(sku_matches.to_dict('records'))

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


# FOR FUTURE REFERENCE < NOW IT IS USELESS

# FOR GROK 

# from flask import Flask, request, jsonify
# from flask_caching import Cache
# from sklearn.feature_extraction.text import TfidfVectorizer
# from sklearn.metrics.pairwise import cosine_similarity
# from rapidfuzz import fuzz
# import pandas as pd
# import re
# import json
# import numpy as np
# from joblib import Parallel, delayed
# from collections import defaultdict
# import difflib
 
# app = Flask(__name__)
# cache = Cache(app, config={'CACHE_TYPE': 'simple'})
 
# class NameProduct:
#     def __init__(self, data_file: str, file_type: str ='csv'):
#         self.df = self.load_data(data_file, file_type)
        
#         # Enhanced TF-IDF with better parameters
#         self.vectorizer = TfidfVectorizer(
#             ngram_range=(1, 3),  # Include unigrams, bigrams, and trigrams
#             min_df=1,
#             max_df=0.8,
#             stop_words=None,  # Keep all words for product names
#             lowercase=True,
#             analyzer='word',
#             token_pattern=r'\b\w+\b'
#         )
        
#         # Enhanced text processing for better matching
#         self.df['search_text'] = self._create_search_text()
#         self.tfidf_matrix = self.vectorizer.fit_transform(self.df['search_text'])
        
#         # Expanded word mapping for better synonym handling
#         self.word_mapping = {
#             "ds": "DZUS",
#             "hnge": "hinge",
#             "ro": "rotary",
#             "lach": "latch",
#             "pus": "push",
#             "puss": "push",
#             "btn": "button",
#             "sw": "switch",
#             "ctrl": "control",
#             "pnl": "panel",
#             "assy": "assembly",
#             "std": "standard",
#             "hvy": "heavy",
#             "lt": "light",
#             "med": "medium"
#         }
       
#         self.create_indexes()
        
#         # Precompute word frequencies for better scoring
#         self._precompute_word_stats()
 
#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
        
#         # Enhanced data cleaning
#         df['name_lower'] = df['name'].str.lower().str.strip()
#         df['description_lower'] = df['description'].fillna('').str.lower().str.strip()
        
#         # Remove extra whitespaces and normalize
#         df['name_lower'] = df['name_lower'].str.replace(r'\s+', ' ', regex=True)
#         df['description_lower'] = df['description_lower'].str.replace(r'\s+', ' ', regex=True)
        
#         return df[['id', 'name', 'name_lower', 'sku', 'price', 'image', 'description', 'description_lower']]  
 
#     def _create_search_text(self):
#         """Create enhanced search text combining name and description with proper weighting"""
#         search_texts = []
#         for _, row in self.df.iterrows():
#             name = str(row['name_lower'])
#             description = str(row['description_lower'])
            
#             # Give more weight to name by repeating it
#             search_text = f"{name} {name} {description}"
#             search_texts.append(search_text)
        
#         return search_texts
    
#     def _precompute_word_stats(self):
#         """Precompute word statistics for better scoring"""
#         self.word_freq = defaultdict(int)
#         all_words = []
        
#         for text in self.df['search_text']:
#             words = re.findall(r'\w+', text.lower())
#             all_words.extend(words)
#             for word in set(words):
#                 self.word_freq[word] += 1
        
#         self.total_docs = len(self.df)
#         self.vocab_size = len(set(all_words))

#     def create_indexes(self):
#         """Enhanced indexing for faster and more accurate searches"""
#         self.name_index = defaultdict(list)
#         self.word_positions = defaultdict(lambda: defaultdict(list))
        
#         for idx, row in self.df.iterrows():
#             name_words = re.findall(r'\w+', str(row['name_lower']))
#             desc_words = re.findall(r'\w+', str(row['description_lower']))
            
#             # Index name words with position information
#             for pos, word in enumerate(name_words):
#                 self.name_index[word].append(idx)
#                 self.word_positions[word][idx].append(('name', pos))
            
#             # Index description words
#             for pos, word in enumerate(desc_words):
#                 self.word_positions[word][idx].append(('desc', pos))

#     def _normalize_query(self, query):
#         """Enhanced query normalization with synonym replacement"""
#         query_lower = query.lower().strip()
        
#         # Replace synonyms and abbreviations
#         words = query_lower.split()
#         normalized_words = []
        
#         for word in words:
#             if word in self.word_mapping:
#                 normalized_words.append(self.word_mapping[word])
#             else:
#                 normalized_words.append(word)
        
#         return ' '.join(normalized_words)
    
#     def _calculate_fuzzy_scores(self, query_lower, batch_size=500):
#         """Optimized fuzzy matching with maintained accuracy"""
#         def calculate_batch_fuzzy(batch_indices):
#             batch_scores = []
#             for idx in batch_indices:
#                 row = self.df.iloc[idx]
#                 name = str(row['name_lower'])
#                 desc = str(row['description_lower'])
                
#                 # Keep all fuzzy algorithms for accuracy but optimize order
#                 name_partial = fuzz.partial_ratio(query_lower, name)
#                 name_token_set = fuzz.token_set_ratio(query_lower, name)
#                 name_token_sort = fuzz.token_sort_ratio(query_lower, name)
#                 name_ratio = fuzz.ratio(query_lower, name)
                
#                 name_score = max(name_ratio, name_partial, name_token_sort, name_token_set)
                
#                 if name_score >= 30:
#                     desc_score = 0  # No need to compute desc as it can't improve the max
#                 else:
#                     desc_partial = fuzz.partial_ratio(query_lower, desc)
#                     desc_ratio = fuzz.ratio(query_lower, desc)
#                     desc_score = max(desc_ratio, desc_partial) * 0.3
                
#                 combined_score = max(name_score, desc_score)
#                 batch_scores.append((idx, combined_score))
            
#             return batch_scores
        
#         # Process in optimized batches with parallel processing
#         all_indices = list(range(len(self.df)))
#         batches = [all_indices[i:i + batch_size] for i in range(0, len(all_indices), batch_size)]
        
#         # Use parallel processing for batches
#         all_batch_results = Parallel(n_jobs=-1, backend='threading')(
#             delayed(calculate_batch_fuzzy)(batch) for batch in batches
#         )
        
#         # Flatten results
#         all_scores = []
#         for batch_scores in all_batch_results:
#             all_scores.extend(batch_scores)
        
#         return all_scores
    
#     def _calculate_semantic_scores(self, query_lower):
#         """Maintained accuracy semantic similarity calculation"""
#         query_vec = self.vectorizer.transform([query_lower])
#         cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        
#         # Restore full boosting for accuracy but optimize the process
#         query_words = set(re.findall(r'\w+', query_lower))
#         boosted_scores = cosine_similarities.copy()
        
#         # Pre-compute name words for all products (vectorized approach)
#         if not hasattr(self, '_cached_name_words'):
#             self._cached_name_words = [
#                 set(re.findall(r'\w+', str(row['name_lower']))) 
#                 for _, row in self.df.iterrows()
#             ]
        
#         # Apply boosting to all products for maintained accuracy
#         for idx, name_words in enumerate(self._cached_name_words):
#             exact_matches = len(query_words.intersection(name_words))
#             if exact_matches > 0:
#                 boost_factor = 1 + (exact_matches * 0.2)
#                 boosted_scores[idx] *= boost_factor
        
#         return boosted_scores
    
#     def _calculate_position_scores(self, query_lower):
#         """Optimized position scoring with caching"""
#         query_words = re.findall(r'\w+', query_lower)
#         position_scores = defaultdict(float)
        
#         # Only calculate for words that exist in our index
#         relevant_words = [word for word in query_words if word in self.word_positions]
        
#         for word in relevant_words:
#             for doc_idx, positions in self.word_positions[word].items():
#                 score_increment = 0
#                 for field_type, pos in positions:
#                     field_weight = 1.0 if field_type == 'name' else 0.3
#                     position_weight = 1.0 / (pos + 1)
#                     score_increment += field_weight * position_weight
#                 position_scores[doc_idx] += score_increment
        
#         return position_scores
    
#     def _advanced_result_ranking(self, query_lower, semantic_scores, fuzzy_scores, position_scores):
#         """Restored full ranking for accuracy with optimized sorting"""
#         combined_scores = []
        
#         for idx in range(len(self.df)):
#             semantic_score = semantic_scores[idx]
#             fuzzy_score = fuzzy_scores[idx][1] / 100.0  # Normalize to 0-1
#             position_score = position_scores.get(idx, 0)
            
#             # Maintained original weighted combination
#             final_score = (
#                 semantic_score * 0.4 + 
#                 fuzzy_score * 0.35 + 
#                 position_score * 0.25
#             )
            
#             combined_scores.append((idx, final_score))
        
#         # Use numpy for faster sorting
#         scores_array = np.array([(idx, score) for idx, score in combined_scores])
#         sorted_indices = np.argsort(scores_array[:, 1])[::-1]  # Descending order
        
#         return [(int(scores_array[i, 0]), scores_array[i, 1]) for i in sorted_indices]
    
#     def _remove_duplicates_advanced(self, results):
#         """Advanced duplicate removal preserving best matches"""
#         seen_names = {}
#         unique_results = []
        
#         for product in results:
#             name_key = re.sub(r'\s+', ' ', product['name'].lower().strip())
            
#             if name_key not in seen_names:
#                 seen_names[name_key] = len(unique_results)
#                 unique_results.append(product)
#             else:
#                 # Keep the one with better score (if available) or first occurrence
#                 existing_idx = seen_names[name_key]
#                 # In this implementation, we keep the first (highest scored) occurrence
#                 continue
        
#         return unique_results
    
#     def search_name_products(self, query, page, per_page):
#         if not query or not query.strip():
#             return {
#                 "page": page,
#                 "per_page": per_page,
#                 "total_items": 0,
#                 "total_pages": 0,
#                 "products": []
#             }
        
#         query_lower = self._normalize_query(query)
#         print(f"Searching for: '{query_lower}'")
        
#         # Calculate all scoring metrics
#         semantic_scores = self._calculate_semantic_scores(query_lower)
#         fuzzy_scores = self._calculate_fuzzy_scores(query_lower)
#         position_scores = self._calculate_position_scores(query_lower)
        
#         # Advanced ranking combining all signals
#         ranked_results = self._advanced_result_ranking(
#             query_lower, semantic_scores, fuzzy_scores, position_scores
#         )
        
#         # Restored original quality threshold for accuracy
#         quality_threshold = 0.1
#         filtered_results = [
#             (idx, score) for idx, score in ranked_results 
#             if score >= quality_threshold
#         ]
        
#         # Restored to top 1000 results for better accuracy
#         top_results = filtered_results[:1000]
        
#         # Convert to product dictionaries
#         products = []
#         for idx, score in top_results:
#             product = self.df.iloc[idx]
#             products.append({
#                 "id": int(product["id"]),
#                 "sku": str(product.get("sku", "N/A")),
#                 "name": str(product.get("name", "Unnamed Product")),
#                 "price": float(product.get("price", 0)),
#                 "description": str(product.get("description", "No description")),
#                 "image": str(product.get("image", "No image")),
#                 "relevance_score": round(score, 4)  # Include score for debugging
#             })
        
#         # Advanced duplicate removal
#         unique_products = self._remove_duplicates_advanced(products)
        
#         # Pagination
#         total_items = len(unique_products)
#         total_pages = (total_items + per_page - 1) // per_page
        
#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = unique_products[start_idx:end_idx]
        
#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": paginated_results,
#             "search_info": {
#                 "query": query,
#                 "normalized_query": query_lower,
#                 "results_before_dedup": len(products),
#                 "quality_threshold": quality_threshold
#             }
#         }




