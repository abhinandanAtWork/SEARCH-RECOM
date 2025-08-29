import pandas as pd
import numpy as np
from flask import Flask
from sklearn.feature_extraction.text import TfidfVectorizer
import faiss
from typing import List, Dict, Any
 
app = Flask(__name__)
 
class RecommendProduct:
    def __init__(self, data_file: str, file_type: str = 'csv'):
        self.df = self.load_data(data_file, file_type)
        self.vectorizer = TfidfVectorizer()
        self.df['text'] = (self.df['name'].fillna('').astype(str)
                           + ' ' +
                           self.df['description'].fillna('').astype(str)
                           + ' ' +
                           self.df['sku'].fillna('').astype(str))
       
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df['text'])
        self.index = faiss.IndexFlatL2(self.tfidf_matrix.shape[1])
        self.index.add(self.tfidf_matrix.toarray().astype(np.float32))
 
    def load_data(self, data_file   : str, file_type: str):
        if file_type == "csv":
            df = pd.read_csv(data_file)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        return df[['id', 'sku', 'name', 'description', 'price','image',"url_key"]]
 
 
    def get_similar_products(self, product_id: int, num_similar: int = 9) -> List[Dict[str, Any]]:
        if product_id not in self.df['id'].values:
            raise ValueError("Product not found")
       
        product_indexes = self.df.index[self.df['id'] == product_id].tolist()
       
        if not product_indexes:
            raise ValueError("Product not found")
       
        product_index = product_indexes[0]
 
        distances, indices = self.index.search(self.tfidf_matrix[product_index].toarray().astype(np.float32), num_similar + 1)
       
        similar_indices = indices[0][1:]  
 
        similar_products = self.df.iloc[similar_indices].copy().to_dict(orient='records')
       
        main_product = self.df.iloc[product_index].copy().to_dict()
       
        def format_product(product: Dict[str, Any]) -> Dict[str, Any]:
            return {
                "id": int(product.get("id", 0)),
                "sku": str(product.get("sku", "")),
                "name": str(product.get("name", "Unnamed Product")),  
                "price": float(product.get("price", 0.0)),  
                "image": str(product.get("image", "No image")),  
                "url_key": str(product.get("url_key", "")),
                "description": str(product.get("description", "No description available")),  
            }
 
        formatted_main_product = format_product(main_product)
 
        formatted_products = [format_product(product) for product in similar_products]
 
        return [formatted_main_product] + formatted_products