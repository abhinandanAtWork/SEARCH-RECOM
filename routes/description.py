# class DescriptionFilter:
#     def __init__(self, products):
#         self.products = products
#         print("DescriptionFilter initialized with products",products[0])
        
#     def filter_by_description(self, description, page=1, per_page=20):
#         """Filter products by exact description match"""
#         filtered_products = []
        
#         # Filter products that match the exact description
#         for product in self.products:
#             if product.get('description', '') == description:
#                 filtered_products.append(product)
        
#         # Calculate pagination
#         total_matches = len(filtered_products)
#         start_idx = (page - 1) * per_page
#         end_idx = start_idx + per_page
        
#         return {
#             'products': filtered_products[start_idx:end_idx],
#             'metadata': {
#                 'total_matches': total_matches,
#                 'current_page': page,
#                 'per_page': per_page,
#                 'total_pages': (total_matches + per_page - 1) // per_page
#             }
#         }

import re

class DescriptionFilter:
    def __init__(self, products):
        self.products = products
        print("DescriptionFilter initialized with products", products[0] if products else "No products")
        # Log unique descriptions for debugging
        unique_descriptions = set(product.get('description', '') for product in products)
        print("Unique descriptions:", unique_descriptions)
        
    def filter_by_description(self, description, page=1, per_page=20, match_type="like"):
        """Filter products by description with exact or partial matching"""
        filtered_products = []
        
        # Normalize input description
        description = description.strip().lower()
        
        # Filter products based on match_type
        for product in self.products:
            product_desc = product.get('description', '').lower()
            if match_type == "exact":
                print("description coming form user",description)
                if product_desc == description:
                    filtered_products.append(product)
            elif match_type == "like":
                if description in product_desc:  # Substring match
                    filtered_products.append(product)
            elif match_type == "regex":
                if re.search(re.escape(description), product_desc, re.IGNORECASE):
                    filtered_products.append(product)
        
        # Calculate pagination
        total_matches = len(filtered_products)
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        
        return {
            'products': filtered_products[start_idx:end_idx],
            'metadata': {
                'total_matches': total_matches,
                'current_page': page,
                'per_page': per_page,
                'total_pages': (total_matches + per_page - 1) // per_page
            }
        }