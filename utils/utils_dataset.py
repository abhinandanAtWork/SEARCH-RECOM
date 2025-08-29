import pandas as pd
from flask import abort
from flask_login import current_user
from flask_jwt_extended import get_jwt_identity
from bs4 import BeautifulSoup

import fileinput
import os
from config.config import settings

from models.models import Dataset
from models.models import User
from totalbot.recommend import RecommendProduct as AppRecommendProduct
from totalbot.namesearch import PassProduct as AppPassProduct
from totalbot.partial import NameProduct as AppNameProduct

from monteysearch.recommend import RecommendProduct as MonteysearchRecommendProduct
from monteysearch.namesearch import PassProduct as MonteysearchPasProduct
from monteysearch.partial import NameProduct as MonteysearchNameProduct

from southco.recommend import RecommendProduct as SoutcoRecommendProduct
from southco.namesearch import PassProduct as SouthcoSearchPasProduct
from southco.partial import NameProduct as SouthcosearchNameProduct

from southcochinese.recommend import RecommendProduct as SoutcoRecommendChineseProduct
from southcochinese.namesearch import PassProduct as SouthcoSearchPasChineseProduct
from southcochinese.partial import NameProduct as SouthcosearchNameChineseProduct

from southcoportuguese.recommend import RecommendProduct as SoutcoRecommendPortugueseProduct
from southcoportuguese.namesearch import PassProduct as SouthcoSearchPasPortugueseProduct
from southcoportuguese.partial import NameProduct as SouthcosearchNamePortugueseProduct

from southcogerman.recommend import RecommendProduct as SoutcoRecommendGermanProduct
from southcogerman.namesearch import PassProduct as SouthcoSearchPasGermanProduct
from southcogerman.partial import NameProduct as SouthcosearchNameGermanProduct

from southcoitalian.recommend import RecommendProduct as SoutcoRecommendItalianProduct
from southcoitalian.namesearch import PassProduct as SouthcoSearchPasItalianProduct
from southcoitalian.partial import NameProduct as SouthcosearchNameItalianProduct

from southcojapanese.recommend import RecommendProduct as SoutcoRecommendJapaneseProduct
from southcojapanese.namesearch import PassProduct as SouthcoSearchPasJapaneseProduct
from southcojapanese.partial import NameProduct as SouthcosearchNameJapaneseProduct

from southcokorean.recommend import RecommendProduct as SoutcoRecommendKoreanProduct
from southcokorean.namesearch import PassProduct as SouthcoSearchPasKoreanProduct
from southcokorean.partial import NameProduct as SouthcosearchNameKoreanProduct

from southcospanish.recommend import RecommendProduct as SoutcoRecommendSpanishProduct
from southcospanish.namesearch import PassProduct as SouthcoSearchPasSpanishProduct
from southcospanish.partial import NameProduct as SouthcosearchNameSpanishProduct

from southcofrench.recommend import RecommendProduct as SoutcoRecommendFrenchProduct
from southcofrench.namesearch import PassProduct as SouthcoSearchPasFrenchProduct
from southcofrench.partial import NameProduct as SouthcosearchNameFrenchProduct




from Arteriors.recommend import RecommendProduct as ArteRecommendProduct
from Arteriors.namesearch import PassProduct as ArtePassProduct
from Arteriors.partial import NameProduct as ArtesearchNameProduct

from Salesforce.recommend import RecommendProduct as SalesForceRecommendProduct
from Salesforce.namesearch import PassProduct as SalesForcePassProduct
from Salesforce.partial import NameProduct as SalesForceNameProduct

from Shopify.recommend import RecommendProduct as ShopifyRecommendProduct
from Shopify.namesearch import PassProduct as ShopifyPassProduct
from Shopify.partial import NameProduct as ShopifyNameProduct

from ShopifyTest.recommend import RecommendProduct as ShopifyTestRecommendProduct
from ShopifyTest.namesearch import PassProduct as ShopifyTestPassProduct
from ShopifyTest.partial import NameProduct as ShopifyTestNameProduct

from rough.recommend import RecommendProduct as RoughRecommendProduct
from rough.namesearch import PassProduct as RoughPassProduct
from rough.partial import NameProduct as RoughNameProduct

from Montes_Test.recommend import RecommendProduct as MontesRecommendProduct
from Montes_Test.namesearch import PassProduct as MontesPassProduct
from Montes_Test.partial import NameProduct as MontesNameProduct

from Royal.recommend import RecommendProduct as RoyalRecommendProduct
from Royal.namesearch import PassProduct as RoyalPassProduct
from Royal.partial import NameProduct as RoyalNameProduct

from Shopify_Starlight.namesearch import PassProduct as ShopifyStarlightPassProduct
from Shopify_Starlight.partial import NameProduct as ShopifyStarlightNameProduct
from Shopify_Starlight.recommend import RecommendProduct as ShopifyStarlightRecommendProduct

DATASET_CACHE = {}


all_datasets = {
    "totalboat": r"D:\Generic-Recomm\final.csv",
    "Monted": r"D:\Generic-Recomm\finals.csv",
    "Montes": r"C:\Generic_Recommendation\finals2.csv",
    "southco": r"D:\Generic-Recomm\southco_not_null - southco_not_null.csv",
    "southco_chinese":r"C:\Generic_Recommendation\southcochinese.csv",
    "Arteriors": r"C:\Generic_Recommendation\data_new.csv",
    "Salesforce": r"C:\Generic_Recommendation\utils\filtered1_products.csv",
    "Shopify": r"C:\Generic_Recommendation\utils\shopify_data.csv",
    "Rough": r"C:\Generic_Recommendation\finals2.csv",
    "Shopify_Test": r"C:\Generic_Recommendation\Shopify_Test.csv",
    "Montes_Test": r"C:\Generic_Recommendation\finals2.csv",
    "roylal_look": r"C:\Generic_Recommendation\royal_look.csv",
    "Shopify_Starlight":r"C:\Generic_Recommendation\Shopify_Starlight.csv",
    "southcoportuguese":r"C:\Generic_Recommendation\southcoportuguese.csv",
    "southcogerman":r"C:\Generic_Recommendation\southcogerman.csv",
    "southcofrench":r"C:\Generic_Recommendation\southcofrench.csv",
    "southcoitalian":r"C:\Generic_Recommendation\southcoitalian.csv",
    "southcojapanese":r"C:\Generic_Recommendation\southcojapanese.csv",
    "southcokorean":r"C:\Generic_Recommendation\southcokorean.csv",
    "southcospanish":r"C:\Generic_Recommendation\southcospanish.csv"
}


def load_dataset(dataset_key):
    """Load dataset and associated objects dynamically."""
    dataset = Dataset.query.get(dataset_key)
    print(dataset, "dataset",dataset_key)
    if not dataset:
        abort(400, description=f"Unknown dataset: {dataset_key}")

    if dataset_key not in DATASET_CACHE:
        if dataset_key == "Montes":
            NameProductClass = MonteysearchNameProduct
            PassProductClass = MonteysearchPasProduct
            RecommendProductClass = MonteysearchRecommendProduct

            usecols = [
                "id",
                "sku",
                "name",
                "description",
                "image",
                "price",
                "url_key",
                "status",
            ]

        elif dataset_key == "totalboat":
            NameProductClass = AppNameProduct
            PassProductClass = AppPassProduct
            RecommendProductClass = AppRecommendProduct

            usecols = ["id", "sku", "name", "description", "image", "price"]

        elif dataset_key == "Montes_Test":
            NameProductClass = MontesNameProduct
            PassProductClass = MonteysearchPasProduct
            RecommendProductClass = MontesRecommendProduct

            usecols = [
                "id",
                "sku",
                "name",
                "price",
                "status",
                "description",
                "short_description",
                "image",
                "url_key",
                "material",
                "category_ids",
                "stock_status",
            ]

        elif dataset_key == "Royal":
            NameProductClass = RoyalNameProduct
            PassProductClass = RoyalPassProduct
            RecommendProductClass = RoyalRecommendProduct

            usecols = [
                "id",
                "sku",
                "name",
                "price",
                "status",
                "description",
                "short_description",
                "image",
                "url_key",
                "material",
                "category_ids",
                # "stock_status",
            ]


        elif dataset_key == "southco":
            NameProductClass = SouthcosearchNameProduct
            PassProductClass = SouthcoSearchPasProduct
            RecommendProductClass = SoutcoRecommendProduct

            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southco_chinese":
            NameProductClass = SouthcosearchNameChineseProduct
            PassProductClass = SouthcoSearchPasChineseProduct
            RecommendProductClass = SoutcoRecommendChineseProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcoportuguese":

            NameProductClass = SouthcosearchNamePortugueseProduct
            PassProductClass = SouthcoSearchPasPortugueseProduct
            RecommendProductClass = SoutcoRecommendPortugueseProduct

            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcogerman":
            NameProductClass = SouthcosearchNameGermanProduct
            PassProductClass = SouthcoSearchPasGermanProduct
            RecommendProductClass = SoutcoRecommendGermanProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcofrench":
            NameProductClass = SouthcosearchNameFrenchProduct
            PassProductClass = SouthcoSearchPasFrenchProduct
            RecommendProductClass = SoutcoRecommendFrenchProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcoitalian":
            NameProductClass = SouthcosearchNameItalianProduct
            PassProductClass = SouthcoSearchPasItalianProduct
            RecommendProductClass = SoutcoRecommendItalianProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcojapanese":
            NameProductClass = SouthcosearchNameJapaneseProduct
            PassProductClass = SouthcoSearchPasJapaneseProduct
            RecommendProductClass = SoutcoRecommendJapaneseProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
            
        elif dataset_key == "southcokorean":
            NameProductClass = SouthcosearchNameKoreanProduct
            PassProductClass = SouthcoSearchPasKoreanProduct
            RecommendProductClass = SoutcoRecommendKoreanProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]
        
        elif dataset_key == "southcospanish":
            NameProductClass = SouthcosearchNameSpanishProduct
            PassProductClass = SouthcoSearchPasSpanishProduct
            RecommendProductClass = SoutcoRecommendSpanishProduct
            usecols = ["id", "sku", "name", "description", "image", "price"]




            
        elif dataset_key == "Arteriors":
            NameProductClass = ArtesearchNameProduct
            PassProductClass = ArtePassProduct
            RecommendProductClass = ArteRecommendProduct

            usecols = ["id", "sku", "name", "description", "image", "price"]

        elif dataset_key == "Salesforce":
            NameProductClass = SalesForceNameProduct
            PassProductClass = SalesForcePassProduct
            RecommendProductClass = SalesForceRecommendProduct

            usecols = ["id", "sku", "name", "description", "image", "price"]

        elif dataset_key == "Shopify":

            NameProductClass = ShopifyNameProduct
            PassProductClass = ShopifyPassProduct
            RecommendProductClass = ShopifyRecommendProduct

            usecols = [
                "id",
                "name",
                "url_key",
                "description",
                "status",
                "image",
                "sku",
                "price",
            ]

        elif dataset_key == "Shopify_Test":

            NameProductClass = ShopifyTestNameProduct
            PassProductClass = ShopifyTestPassProduct
            RecommendProductClass = ShopifyTestRecommendProduct

            usecols = [
                "id",
                "name",
                "description",
                "status",
                "image",
                "sku",
                "price",
            ]

        elif dataset_key == "Rough":
            NameProductClass = RoughNameProduct
            PassProductClass = RoughPassProduct
            RecommendProductClass = RoughRecommendProduct

            usecols = [
                "id",
                "sku",
                "name",
                "description",
                "image",
                "price",
                "url_key",
                "status",
            ]
            
        elif dataset_key == "Shopify_Starlight":
            NameProductClass = ShopifyStarlightNameProduct
            PassProductClass = ShopifyStarlightPassProduct
            RecommendProductClass = ShopifyStarlightRecommendProduct
            usecols = [
                "id",
                "sku",
                "name",
                "price",
                "status",
                "description",
                "handle",
                "image",
                "variant_names"
            ]


        else:
            abort(400, description=f"Unsupported dataset type: {dataset_key}")

        try:
            df = pd.read_csv(dataset.path, usecols=usecols).fillna("")

        except Exception as e:
            abort(500, description=f"Error loading dataset: {str(e)}")

        DATASET_CACHE[dataset_key] = {
            "dataframe": df,
            "name_product": NameProductClass(dataset.path),
            "pass_product": PassProductClass(dataset.path),
            "recommend_product": RecommendProductClass(dataset.path),
        }

    return DATASET_CACHE[dataset_key]


def verify_dataset_access(dataset_key, current_user_email):
    """Verify if current user has access to the dataset."""
    try:
        print(current_user_email, "current user", dataset_key)
        if not current_user_email:
            abort(402, description="Authentication required")

        user = User.query.filter_by(email=current_user_email).first()
        if not user:
            abort(401, description="User not found")

        dataset = Dataset.query.get(dataset_key)
        if not dataset or dataset not in user.datasets:
            abort(403, description="Access denied to this dataset")
    except Exception as e:
        print(f"Error in verify_dataset_access: {str(e)}")
        raise


def update_init_datasets(old_name, new_name):

    file_path = os.path.join(os.path.dirname(__file__), "..", "main.py")

    with fileinput.FileInput(file_path, inplace=True, backup=".bak") as file:
        for line in file:
            print(line.replace(f'"{old_name}":', f'"{new_name}":'), end="")


def update_all_datasets_dict(old_name, new_name):

    file_path = os.path.join(os.path.dirname(__file__), "..", "routes", "routes.py")

    with fileinput.FileInput(file_path, inplace=True, backup=".bak") as file:
        for line in file:
            print(line.replace(f'"{old_name}":', f'"{new_name}":'), end="")


def clean_description(description):
    """
    Removes HTML tags and double quotes from the description.
    """
    if pd.notnull(description):
        soup = BeautifulSoup(description, "html.parser")
        text = soup.get_text()
        text = text.replace("<p>", "")
        text = text.replace("</p>", "")
        return text.replace('"', "")
    return description


def get_dataset_details(dataset_key):
    url = getattr(settings, f"URL_{dataset_key.upper()}", None)
    access_token = getattr(settings, f"ACCESS_TOKEN_{dataset_key.upper()}", None)
    dataset_path = all_datasets.get(dataset_key, None)
    if not url or not access_token or not dataset_path:
        raise ValueError(f"Invalid dataset key: {dataset_key}")
    return url, access_token, dataset_path


def reload_dataset(dataset_key):
    """Reload the dataset to reflect newly added data."""
    try:
        if dataset_key in DATASET_CACHE:
            del DATASET_CACHE[dataset_key]
        load_dataset(dataset_key)
        print(f"Dataset reloaded: {dataset_key}")
    except Exception as e:
        raise RuntimeError(f"Failed to reload dataset: {str(e)}")
