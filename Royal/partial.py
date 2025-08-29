from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz
import pandas as pd
import re
import json
from joblib import Parallel, delayed
from collections import defaultdict
import nltk
from nltk import pos_tag
from nltk.tokenize import word_tokenize
from functools import lru_cache

nltk.download('punkt')
nltk.download('punkt_tab')
nltk.download('averaged_perceptron_tagger')
nltk.download('averaged_perceptron_tagger_eng')


class NameProduct:
    def __init__(self, data_file: str, file_type: str = "csv"):
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer(
            stop_words='english',
            ngram_range=(1, 2),
            max_df=0.9,
            min_df=2,
            sublinear_tf=True
        )

        # Precompute search text once
        self.df["search_text"] = (
            self.df["name_lower"].fillna("") + " " +
            self.df["description"].fillna("") + " " +
            self.df["short_description"].fillna("") + " " +
            self.df["material"].fillna("")
        )

        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["search_text"])

        # Precompile regex patterns for reuse
        self.number_pattern = re.compile(r"\b(?:no|number)?\s*(\d+)\b")
        self.word_pattern = re.compile(r"\w+")

        # Standard word mapping - convert to lowercase for faster lookup
        self.word_mapping = {
            "american trunk": "Royaloak Miami American Wooden Trunk",
            "american queen bed": "Royaloak Boston American Queen Bed",
            "bedsheet": "Royaloak Elina King Bedsheet - Brown",
            "sofa yellow": "Sofa Set",
            "yellow sofa": "Sofa Set",
            "cmlacht": "Cam Latch T",
        }

        # Product types to prioritize with corresponding tags
        self.furniture_types = {
            "sofa": "NN", "bed": "NN", "chair": "NN", "table": "NN",
            "desk": "NN", "cabinet": "NN", "trunk": "NN", "shelf": "NN",
            "couch": "NN", "bench": "NN", "stool": "NN", "wardrobe": "NN",
            "dresser": "NN", "bookcase": "NN", "nightstand": "NN", "ottoman": "NN",
            "sideboard": "NN", "side board": "NN"
        }
        
        # Extract furniture types once during initialization
        self.extract_furniture_types()
        self.create_indexes()

        # Precompute POS tags for furniture types for faster lookup
        self.furniture_pos_tags = set(self.furniture_types.values())

        # Pre-tokenize and tag common words to avoid repeated processing
        self.cached_tokens = {}
        self.cached_tags = {}

    def extract_furniture_types(self):
        """Extract furniture types from product names to enhance domain vocabulary"""
        all_names = " ".join(self.df["name_lower"].dropna().tolist())
        tokens = word_tokenize(all_names)
        tagged = pos_tag(tokens)

        # Extract nouns that appear frequently
        noun_count = defaultdict(int)
        for word, tag in tagged:
            if tag.startswith('NN') and len(word) > 3:  # Only consider nouns with length > 3
                noun_count[word] += 1

        # Add common furniture nouns that appear at least 5 times
        for word, count in noun_count.items():
            if count >= 5 and word not in self.furniture_types:
                self.furniture_types[word] = "NN"

    def load_data(self, data_file: str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        # Process all string columns at once
        df["name_lower"] = df["name"].str.lower()
        df["sku_lower"] = df["sku"].astype(str).str.lower()
        df["description"] = df["description"].str.lower().fillna("")
        df["short_description"] = df["short_description"].str.lower().fillna("")
        df["url_key"] = df["url_key"].str.lower().fillna("")
        df["material"] = df["material"].str.lower().fillna("")
        df["price"]=df["price"].fillna(0)
        df["image"]=df["image"].fillna("")
        df["category_ids"]=df["category_ids"].fillna("")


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
                "url_key",
                "material",
                "category_ids",
            ]
        ]

    def create_indexes(self):
        # Use more efficient data structures
        self.name_index = defaultdict(set)
        self.description_index = defaultdict(set)
        self.sku_index = {}

        # Create a set of furniture words for faster lookups
        self.furniture_words = set(self.furniture_types.keys())

        for idx, row in self.df.iterrows():
            # Index words from name
            name_words = self.word_pattern.findall(str(row["name_lower"]))
            for word in name_words:
                self.name_index[word].add(idx)

            # Index words from description - combine all text fields
            all_text = f"{row['description']} {row['short_description']} {row['material']}"
            desc_words = self.word_pattern.findall(all_text)
            for word in desc_words:
                self.description_index[word].add(idx)

            self.sku_index[row["sku_lower"]] = idx

    def analyze_query_with_ner(self, query):
        """
        Optimized NER analysis to identify furniture types in the query
        """
        query_lower = query.lower().strip()

        # Fast path: Check if query is in direct word mapping
        if query_lower in self.word_mapping:
            return self.word_mapping[query_lower], None

        # Skip processing if query is too short
        if len(query_lower) <= 3:
            return query_lower, None

        # Check cache for this query
        if query_lower in self.cached_tokens:
            tokens = self.cached_tokens[query_lower]
            tagged_tokens = self.cached_tags[query_lower]
        else:
            # Tokenize and tag query
            tokens = word_tokenize(query_lower)
            tagged_tokens = pos_tag(tokens)

            # Cache for future use
            self.cached_tokens[query_lower] = tokens
            self.cached_tags[query_lower] = tagged_tokens

        # Direct furniture type lookup - faster than extracting parts of speech
        for word in tokens:
            if word in self.furniture_words:
                # Construct query with furniture first
                other_words = [w for w in tokens if w != word]
                restructured_query = word + " " + " ".join(other_words)
                return restructured_query, word

        # If no direct furniture match, do POS tag analysis
        identified_furniture = None
        for word, tag in tagged_tokens:
            if tag.startswith('NN') and word in self.furniture_words:
                identified_furniture = word
                break

        if identified_furniture:
            # Construct query with furniture first
            other_words = [w for w in tokens if w != identified_furniture]
            restructured_query = identified_furniture + " " + " ".join(other_words)
            return restructured_query, identified_furniture

        return query_lower, None

    def search_name_products(self, query, page, per_page):
        query_lower = query.lower().strip()
        print(query_lower,"query_lower from partial")

        # Analyze query using NER to identify and prioritize furniture types
        analyzed_query, furniture_type = self.analyze_query_with_ner(query)
        query_lower = analyzed_query.lower().strip()

        # Check for exact SKU match - fast path
        
        if query_lower in self.sku_index:
            product = self.df.iloc[self.sku_index[query_lower]]
            return {
                "page": 1,
                "per_page": 1,
                "total_items": 1,
                "total_pages": 1,
                "products": [self._format_product(product)],
            }

        # Use sets to track IDs for faster membership testing
        result_ids = set()
        search_results = []

        # Search in SKUs - use mask operations
        sku_matches = self.df[self.df["sku_lower"].str.contains(query_lower, regex=False)]
        for product in sku_matches.to_dict("records"):
            if product["id"] not in result_ids:
                search_results.append(product)
                result_ids.add(product["id"])

        # Search for numbers in name and SKU
        number_match = self.number_pattern.search(query_lower)
        if number_match:
            number = number_match.group(1)
            number_mask = (
                (self.df["name_lower"].str.contains(rf"\b{number}\b", regex=True)) |
                (self.df["sku_lower"] == number)
            )
            exact_matches = self.df[number_mask]

            for product in exact_matches.to_dict("records"):
                if product["id"] not in result_ids:
                    search_results.append(product)
                    result_ids.add(product["id"])

        # Perform semantic search if we don't have enough results
        if len(search_results) < 50:
            # Get text field matches - combine into a single mask for better performance
            text_mask = (
                self.df["description"].str.contains(query_lower, case=False, na=False) |
                self.df["short_description"].str.contains(query_lower, case=False, na=False) |
                self.df["material"].str.contains(query_lower, case=False, na=False)
            )
            matches = self.df[text_mask]

            for product in matches.to_dict("records"):
                if product["id"] not in result_ids:
                    search_results.append(product)
                    result_ids.add(product["id"])

            # Calculate TF-IDF similarity
            query_vec = self.vectorizer.transform([query_lower])
            cosine_similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

            # Pre-calculate fuzzy match base scores
            fuzzy_base_scores = []

            # Chunk the dataframe for more efficient processing
            chunk_size = 100
            for chunk_start in range(0, len(self.df), chunk_size):
                chunk_end = min(chunk_start + chunk_size, len(self.df))
                chunk = self.df.iloc[chunk_start:chunk_end]

                for idx, row in enumerate(chunk.itertuples(), chunk_start):
                    # Skip if already in results
                    if row.id in result_ids:
                        continue

                    name = str(row.name_lower)
                    sku = str(row.sku_lower)
                    desc = str(row.description)
                    short_desc = str(row.short_description)
                    mat = str(row.material)

                    # Use fastest fuzzy matching algorithm - partial ratio is generally best for this use case
                    name_score = fuzz.partial_ratio(query_lower, name)

                    # Skip further processing if name score is too low
                    if name_score < 40 and idx not in result_ids:
                        continue

                    sku_score = fuzz.partial_ratio(query_lower, sku)
                    desc_score = fuzz.partial_ratio(query_lower, desc)
                    short_desc_score = fuzz.partial_ratio(query_lower, short_desc)
                    mat_score = fuzz.partial_ratio(query_lower, mat)

                    # Check if identified furniture type is in the name - fast check
                    furniture_bonus = 25 if (furniture_type and furniture_type in name) else 0

                    tfidf_score = cosine_similarities[idx]

                    fuzzy_base_scores.append((
                        idx,
                        name_score,
                        sku_score,
                        desc_score,
                        short_desc_score,
                        mat_score,
                        furniture_bonus,
                        tfidf_score
                    ))

            # Define weights
            name_weight = 0.50
            sku_weight = 0.20
            description_weight = 0.10
            short_description_weight = 0.17
            material_weight = 0.09
            furniture_type_weight = 0.30

            # Combine TF-IDF and weighted fuzzy scores
            combined_scores = [
                (
                    idx,
                    (
                        tfidf_score
                        + (
                            name_weight * name_score / 100
                            + sku_weight * sku_score / 100
                            + description_weight * desc_score / 100
                            + short_description_weight * short_desc_score / 100
                            + material_weight * mat_score / 100
                            + furniture_type_weight * furniture_bonus / 100
                        )
                    ) / 2,
                )
                for idx, name_score, sku_score, desc_score, short_desc_score, mat_score, furniture_bonus, tfidf_score in fuzzy_base_scores
            ]

            # Only sort and process scores above threshold
            sorted_results = sorted(
                [item for item in combined_scores if item[1] > 0.2333],
                key=lambda x: x[1],
                reverse=True
            )
            top_results = sorted_results[:250]

            # Add high-scoring results
            for idx, score in top_results:
                product_id = self.df.iloc[idx]["id"]
                if product_id not in result_ids:
                    search_results.append(self.df.iloc[idx].to_dict())
                    result_ids.add(product_id)

        # Early return if no results
        if not search_results:
            # Add remaining products as fallback
            remaining_products = self.df.sample(min(50, len(self.df))).to_dict("records")
            search_results = remaining_products

        # Final Sort with NER-based prioritization - use key function for better performance
        def sort_key(product):
            name = str(product["name_lower"])
            sku = str(product["sku_lower"])
            desc = str(product["description"])
            short_desc = str(product["short_description"])
            mat = str(product["material"])

            # First priority: If identified furniture type is in the name
            has_furniture = 0 if (furniture_type and furniture_type in name) else 1

            # Check for exact matches
            name_match = 0 if query_lower in name else 1
            sku_match = 0 if query_lower in sku else 1
            desc_match = 0 if query_lower in desc else 1
            mat_match = 0 if query_lower in mat else 1
            short_desc_match = 0 if query_lower in short_desc else 1

            # Fuzzy match score
            if query_lower in name:
                fuzzy_score = -len(name)
            else:
                fuzzy_score = -max(
                    fuzz.partial_ratio(query_lower, name),
                    fuzz.partial_ratio(query_lower, desc),
                    fuzz.partial_ratio(query_lower, short_desc),
                    fuzz.partial_ratio(query_lower, mat)
                )

            return (has_furniture, name_match, sku_match, desc_match, mat_match, short_desc_match, fuzzy_score)

        # Sort results using the key function
        search_results.sort(key=sort_key)

        # Only add remaining products if needed
        if len(search_results) < per_page:
            remaining_ids = set(self.df["id"]) - result_ids
            remaining_df = self.df[self.df["id"].isin(remaining_ids)]
            remaining_products = remaining_df.sample(min(per_page - len(search_results), len(remaining_df))).to_dict("records")
            search_results.extend(remaining_products)

        # Paginate results
        total_items = len(search_results)
        total_pages = (total_items + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_results = search_results[start_idx:end_idx]

        # Format results
        formatted_results = [self._format_product(product) for product in paginated_results]

        return {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "products": formatted_results,
        }

    def _format_product(self, product):
        """Helper method to format product data consistently"""
        return {
            "id": str(product["id"]),
            "sku": str(product.get("sku", " ")),
            "name": product.get("name", " "),
            "price": float(product.get("price", 0)),
            "description": str(product.get("description", " ")),
            "image": str(product.get("image", " ")),
            "url_key": str(product.get("url_key", "")),
            "material": str(product.get("material", "")),
            "category_ids": str(product.get("category_ids", "")),
            "short_description": str(product.get("short_description", "")),
        }