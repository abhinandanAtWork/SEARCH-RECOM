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
# from annoy import AnnoyIndex  # Import Annoy
# import numpy as np
# import spacy # Import Spacy
# from fuzzywuzzy import process #Import FuzzyWuzzy process


# app = Flask(__name__)
# cache = Cache(app, config={"CACHE_TYPE": "simple"})

# # Load spaCy model with word vectors (Load only once!)
# nlp = spacy.load("en_core_web_md")


# def clean_text(text):
#     text = str(text).lower()
#     text = re.sub(r'\s+', ' ', text).strip()  # Normalize whitespace
#     text = re.sub(r'[^\w\s]', '', text)  # Remove non-ASCII
#     text = re.sub(r'&[a-z]+;', '', text)  # Remove HTML entities
#     return text


# class NameProduct:
#     def __init__(self, data_file: str, file_type: str = "csv"):
#         self.df = self.load_data(data_file, file_type)

#         self.product_categories = self.extract_product_categories() # ADDED: Extract Categories

#         self.vectorizer = TfidfVectorizer(
#             stop_words='english',
#             ngram_range=(1, 2),
#             max_df=0.9,
#             min_df=2,
#             sublinear_tf=True
#         )
#         self.df["search_text"] = (
#             self.df["name_lower"].fillna("") + " " + self.df["description"].fillna("")+ " " + self.df["short_description"].fillna("")+self.df["material"].fillna("")
#         )
#         temp= usecols = ["id","sku,name","price","status,description","short_description","image","url_key","material","category_ids","stock_status"]
#         self.tfidf_matrix = self.vectorizer.fit_transform(self.df["search_text"])
#         self.tfidf_dim = self.tfidf_matrix.shape[1]  # Get the TF-IDF vector dimension
#         self.annoy_index = AnnoyIndex(self.tfidf_dim, 'angular') # Use angular distance for cosine similarity

#         # Build the Annoy index
#         for i in range(self.tfidf_matrix.shape[0]):
#             self.annoy_index.add_item(i, self.tfidf_matrix[i].toarray().flatten())  # Flatten the sparse matrix

#         self.annoy_index.build(10)  # 10 trees, more trees gives higher precision
#         self.annoy_index.save('product_tfidf.ann')  # Save the index

#         self.word_mapping = {
#             "spun": "spoon",
#             "sald": "salad",
#             "try": "tray",
#             "plater": "platter",
#             "bnn": "bnana",
#             "bna": "bnana",
#             "dinerplate": "DinnerPlate",
#             "cmlachT": "Cam Latch T",
#         }


#         self.create_indexes()

#     def load_data(self, data_file: str, file_type: str):
#         if file_type == "csv":
#             df = pd.read_csv(data_file)
#         else:
#             raise ValueError(f"Unsupported file type: {file_type}")
#         df["name_lower"] = df["name"].apply(clean_text)
#         df["sku_lower"] = df["sku"].astype(str).str.lower()
#         df["description"] = df["description"].apply(clean_text).fillna("")
#         df["short_description"] = df["short_description"].apply(clean_text).fillna("")
#         df["url_key"] = df["url_key"].str.lower().fillna("")
#         df["material"] = df["material"].apply(clean_text).fillna("")
#         df["stock_status"] = df["stock_status"].str.lower().fillna("")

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
#                 "url_key",
#                 "material",
#                 "category_ids",
#                 "stock_status"
#             ]
#         ]

#     def create_indexes(self):
#         self.name_index = defaultdict(list)
#         self.description_index = defaultdict(list)
#         self.sku_index = {}

#         for idx, row in self.df.iterrows():
#             # Index words from name
#             name_words = re.findall(r"\w+", str(row["name_lower"]))
#             for word in name_words:
#                 self.name_index[word].append(idx)

#             # Index words from description
#             desc_words = re.findall(r"\w+", str(row["description"]))
#             for word in desc_words:
#                 self.description_index[word].append(idx)

#             desc_words = re.findall(r"\w+", str(row["short_description"]))
#             for word in desc_words:
#                 self.description_index[word].append(idx)

#             desc_words = re.findall(r"\w+", str(row["material"]))
#             for word in desc_words:
#                 self.description_index[word].append(idx)

#             self.sku_index[row["sku_lower"]] = idx

#     def extract_product_categories(self):
#         """
#         Create a dictionary of product categories from the dataset
#         """
#         # Extract individual words from product names
#         all_words = []
#         for name in self.df['name'].apply(clean_text):
#             words = name.split()
#             all_words.extend(words)

#         # Count word frequencies
#         word_freq = Counter(all_words)

#         # Filter out common words and very rare words
#         common_words = {'i', 'need', 'want', 'looking', 'for', 'a', 'an', 'the', 'below', 'above',
#                        'under', 'over', 'between', 'and', 'around', 'about', 'approximately',
#                        'with', 'without', 'in', 'on', 'at', 'to', 'of', 'from', 'by'}

#         # Keep words that appear more than once and aren't in common_words
#         product_categories = {word for word, count in word_freq.items()
#                             if count > 1 and word not in common_words}

#         return product_categories

#     def find_best_category_match(self, word, threshold=85):  # Increased threshold from 65 to 85
#         """
#         Find the best matching category using multiple fuzzy matching algorithms
#         """
#         categories = self.product_categories
#         word = clean_text(word)
#         if not word or not categories:
#             return None, 0

#         # Try different matching algorithms
#         matches = []

#         # First check for exact matches
#         if word in categories:
#             return word, 100

#         # Regular ratio with higher weight
#         ratio_match = process.extractOne(word, categories, scorer=fuzz.ratio)
#         if ratio_match:
#             matches.append((ratio_match[0], ratio_match[1] * 1.2, 'ratio'))  # Give more weight to exact matches

#         # Partial ratio with lower weight
#         partial_match = process.extractOne(word, categories, scorer=fuzz.partial_ratio)
#         if partial_match:
#             matches.append((partial_match[0], partial_match[1] * 0.8, 'partial'))

#         # Token sort ratio
#         token_sort_match = process.extractOne(word, categories, scorer=fuzz.token_sort_ratio)
#         if token_sort_match:
#             matches.append((token_sort_match[0], token_sort_match[1], 'token_sort'))

#         if not matches:
#             return None, 0

#         # Get the best match across all algorithms
#         best_match = max(matches, key=lambda x: x[1])

#         # Only return a match if it's very close to the original word
#         if best_match[1] >= threshold:
#             # Additional check: don't suggest words that are too different in length
#             if abs(len(word) - len(best_match[0])) <= 3:  # Maximum 3 character length difference
#                 return best_match[0], best_match[1]
#         return None, 0

#     def extract_query_info(self, query):
#         # Get product categories
#         product_categories = self.product_categories

#         # Clean query
#         query_lower = clean_text(query)

#         # Extract price information
#         min_price, max_price = None, None
#         price_matches = re.findall(r"\d+", query_lower)
#         price_values = [int(price) for price in price_matches]

#         if "under" in query_lower or "below" in query_lower:
#             max_price = price_values[0] if price_values else None
#         elif "above" in query_lower or "over" in query_lower:
#             min_price = price_values[0] if price_values else None
#         elif "between" in query_lower and "and" in query_lower and len(price_values) >= 2:
#             min_price, max_price = price_values[0], price_values[1]

#         # Clean query for category extraction
#         words = query_lower.split()
#         ignore_words = {'i', 'need', 'want', 'looking', 'for', 'a', 'an', 'the', 'below', 'above',
#                        'under', 'over', 'between', 'and', 'around', 'about', 'approximately'}

#         # Find potential category words
#         potential_categories = [word for word in words
#                               if word not in ignore_words
#                               and not word.isdigit()]

#         # Try to find the best category match
#         best_category = None
#         best_score = 0
#         original_word = None

#         for word in potential_categories:
#             category, score = self.find_best_category_match(word)
#             if category and score > best_score:
#                 best_category = category
#                 best_score = score
#                 original_word = word

#         if best_category and original_word != best_category:
#             print(f"📝 Corrected category: '{original_word}' -> '{best_category}'")

#         category = best_category if best_category else (potential_categories[0] if potential_categories else None)

#         print(f"🔍 Extracted -> Category: {category}, Min Price: {min_price}, Max Price: {max_price}")
#         return category, min_price, max_price

#     def search_exact_name(self, category, df):
#         """
#         Search for exact matches in product names
#         """
#         if not category:
#             return df, False

#         category = clean_text(category)

#         # Try exact match first (case-insensitive)
#         exact_matches = df[df['name'].apply(clean_text).str.contains(rf"\b{re.escape(category)}\b", regex=True, na=False)]

#         return exact_matches, not exact_matches.empty

#     def search_description(self, category, df):
#         """
#         Search for matches in product descriptions
#         """
#         if not category:
#             return df, False

#         category = clean_text(category)

#         # Search in description (case-insensitive)
#         desc_matches = df[df['description'].apply(clean_text).str.contains(rf"\b{re.escape(category)}\b", regex=True, na=False)]

#         return desc_matches, not desc_matches.empty

#     def find_related_items(self, category, df):
#         """
#         Find related items using fuzzy matching and semantic similarity
#         """
#         if not category:
#             return pd.DataFrame()

#         category = clean_text(category)

#         # Calculate fuzzy match scores
#         df['match_score'] = df['name'].apply(lambda x: fuzz.partial_ratio(category, clean_text(str(x))))

#         # Calculate semantic similarity using spaCy
#         category_doc = nlp(category)
#         df['semantic_score'] = df['name'].apply(lambda x: nlp(clean_text(str(x))).similarity(category_doc))

#         # Combine scores (weighted average)
#         df['final_score'] = (df['match_score'] * 0.7 + df['semantic_score'] * 100 * 0.3)

#         # Get top matches
#         related_items = df.nlargest(5, 'final_score')[["id", "sku", "name", "price"]]

#         # Clean up temporary columns
#         df.drop(['match_score', 'semantic_score', 'final_score'], axis=1, inplace=True)

#         return related_items

#     def get_products(self, query):
#         category, min_price, max_price = self.extract_query_info(query)

#         if not category:
#             print("\n⚠ No product category found in query.")
#             return []

#         filtered_df = self.df.copy()

#         # Apply price filters first
#         if min_price is not None:
#             filtered_df = filtered_df[filtered_df["price"] >= min_price]
#         if max_price is not None:
#             filtered_df = filtered_df[filtered_df["price"] <= max_price]

#         print(f"\n🔍 Query: {query}")

#         # Step 1: Try exact name match
#         exact_matches, found_exact = self.search_exact_name(category, filtered_df)
#         if found_exact:
#             print("\n✅ Found exact matches in product names:")
#             print(exact_matches[["id", "sku", "name", "price"]])
#             return exact_matches.to_dict('records')

#         # Step 2: Try description search
#         desc_matches, found_desc = self.search_description(category, filtered_df)
#         if found_desc:
#             print("\n📝 Found matches in product descriptions:")
#             print(desc_matches[["id", "sku", "name", "price"]])
#             return desc_matches.to_dict('records')

#         # Step 3: Find related items
#         print("\n💡 No exact matches found. Here are some related items:")
#         related_items = self.find_related_items(category, filtered_df)
#         if not related_items.empty:
#             print(related_items)
#             return related_items.to_dict('records')
#         else:
#             print("⚠ No related items found.")
#             return []


#     def search_name_products(self, query, page, per_page):
#         extracted_products = self.get_products(query)

#         if extracted_products:
#             # Format the extracted products to include all required fields
#             formatted_products = self.format_results(extracted_products)

#             total_items = len(formatted_products)
#             total_pages = (total_items + per_page - 1) // per_page
#             start_idx = (page - 1) * per_page
#             end_idx = start_idx + per_page
#             paginated_results = formatted_products[start_idx:end_idx]

#             return {
#                 "page": page,
#                 "per_page": per_page,
#                 "total_items": total_items,
#                 "total_pages": total_pages,
#                 "products": paginated_results,
#             }


#         query_lower = query.lower().strip()
#         if query_lower in self.word_mapping:
#             query_lower = self.word_mapping[query_lower]

#         # Check for exact SKU match
#         if query_lower in self.sku_index:
#             product = self.df.iloc[self.sku_index[query_lower]]
#             return {
#                 "page": 1,
#                 "per_page": 1,
#                 "total_items": 1,
#                 "total_pages": 1,
#                 "products": [self.format_product(product.to_dict())],
#             }

#         search_results = []

#         # Search in SKUs
#         sku_matches = self.df[
#             self.df["sku_lower"].str.contains(query_lower, regex=False)
#         ]
#         search_results.extend(sku_matches.to_dict("records"))

#         # Search for numbers in name and SKU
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

#         # Perform semantic search if we don't have enough results
#         if len(search_results) < 50:
#             # Get description matches
#             description_matches = self.df[
#                 self.df["description"].str.contains(query_lower, case=False, na=False)
#             ]
#             search_results.extend(description_matches.to_dict("records"))

#             short_description_matches = self.df[
#                 self.df["short_description"].str.contains(query_lower, case=False, na=False)
#             ]
#             search_results.extend(short_description_matches.to_dict("records"))

#             material = self.df[
#                 self.df["material"].str.contains(query_lower, case=False, na=False)
#             ]
#             search_results.extend(material.to_dict("records"))
#             # Use Annoy to find the nearest neighbors
#             query_vec = self.vectorizer.transform([query_lower]).toarray().flatten()
#             n_neighbors = 100  # Find the top N neighbors
#             neighbor_indices = self.annoy_index.get_nns_by_vector(query_vec, n_neighbors)

#             # Get the documents corresponding to the neighbor indices
#             annoy_matches = self.df.iloc[neighbor_indices].to_dict('records')
#             search_results.extend(annoy_matches)

#             # Calculate TF-IDF similarity
#             query_vec = self.vectorizer.transform([query_lower])
#             cosine_similarities = cosine_similarity(
#                 query_vec, self.tfidf_matrix
#             ).flatten()

#             # Calculate fuzzy match scores for each field
#             # In search_name_products:

#             fuzzy_scores = [
#                 (
#                     idx,
#                     fuzz.partial_ratio(query_lower, self.df.loc[idx, "name_lower"]), # Name Score
#                     fuzz.partial_ratio(query_lower, self.df.loc[idx, "sku_lower"]),  # SKU Score
#                     fuzz.partial_ratio(query_lower, self.df.loc[idx, "description"]), # Description Score
#                     fuzz.partial_ratio(query_lower, self.df.loc[idx, "material"]),  # Material Score
#                     fuzz.partial_ratio(query_lower, self.df.loc[idx, "short_description"]) # Short Description Score
#                 )
#                 for idx in self.df.index
#             ]


#             # Define weights
#             name_weight = 0.50
#             sku_weight = 0.20
#             description_weight = 0.10
#             material_weight = 0.10
#             short_description_weight = 0.10

#             # Combine TF-IDF and weighted fuzzy scores
#             combined_scores = [
#                 (
#                     idx,
#                     (
#                         cosine_similarities[idx]
#                         + (
#                             name_weight * name_score / 100
#                             + sku_weight * sku_score / 100
#                             + description_weight * desc_score / 100
#                             + material_weight * mat_score / 100
#                             + short_description_weight * short_desc_score / 100
#                         )
#                     ) / 2,
#                 )
#                 for idx, name_score, sku_score, desc_score, mat_score, short_desc_score in fuzzy_scores
#             ]

#             sorted_results = sorted(combined_scores, key=lambda x: x[1], reverse=True)
#             top_results = sorted_results[:250]

#             # Add high-scoring results
#             search_results.extend(
#                 self.df.iloc[idx].to_dict()
#                 for idx, score in top_results
#                 if score > 0.2231
#                 and self.df.iloc[idx]["id"] not in {r["id"] for r in search_results}
#             )

#         # Remove duplicates and sort results
#         unique_results = {product["id"]: product for product in search_results}.values()

#         #Final Sort :
#         unique_results = sorted(
#             unique_results,
#             key=lambda product: (
#                  # Prioritize exact matches in name
#                 0 if query_lower in str(product["name_lower"]) else 1,
#                 # Sort by SKU match if name match is not exact
#                 0 if query_lower in str(product["sku_lower"]) else 1,
#                 #Then Sort by Desc, Material and short desc
#                  0 if query_lower in str(product["description"]) else 1,
#                  0 if query_lower in str(product["material"]) else 1,
#                   0 if query_lower in str(product["short_description"]) else 1,
#                 #Length of name:
#                   -len(str(product["name_lower"])) if query_lower in str(product["name_lower"])
#                     else -max(
#                         fuzz.partial_ratio(query_lower, str(product["name_lower"])),
#                         fuzz.partial_ratio(query_lower, str(product["description"])),
#                         fuzz.partial_ratio(query_lower, str(product["short_description"])),
#                         fuzz.partial_ratio(query_lower, str(product["material"])),
#                     ),

#                 )

#         )

#         # Add remaining products
#         remaining_products = (
#             self.df[~self.df["id"].isin({product["id"] for product in unique_results})]
#             .sample(frac=1)
#             .to_dict("records")
#         )
#         unique_results = list(unique_results) + remaining_products
#         # Paginate results
#         total_items = len(unique_results)
#         total_pages = (total_items + per_page - 1) // per_page
#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
#         paginated_results = [self.format_product(product) for product in unique_results[start_idx:end_idx]]

#         return {
#             "page": page,
#             "per_page": per_page,
#             "total_items": total_items,
#             "total_pages": total_pages,
#             "products": paginated_results,
#         }

#     def format_product(self, product):
#         """Formats a single product dictionary to include all expected fields."""
#         return {
#             "id": str(product.get("id", "N/A")),
#             "sku": str(product.get("sku", "N/A")),
#             "name": product.get("name", "Unnamed Product"),
#             "price": float(product.get("price", 0)),
#             "description": str(product.get("description", "No description")),
#             "image": str(product.get("image", "No image")),
#             "url_key": str(product.get("url_key", "")),
#             "material": str(product.get("material", "")),
#             "category_ids": str(product.get("category_ids", "")),
#             "stock_status": str(product.get("stock_status", "")),
#             "short_description": str(product.get("short_description", "")),
#         }

#     def format_results(self, product_list):
#         """Formats the results into the structure expected by your API"""
#         results = []
#         for product in product_list:
#             results.append(self.format_product(product))
#         return results












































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