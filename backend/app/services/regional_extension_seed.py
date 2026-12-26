"""
Curated regional extension catalog for Andhra Pradesh cities
(Visakhapatnam, Vijayawada, Guntur, Tirupati, Nellore, Kakinada).

Kept cleanly separate from `dataset/twiggy_genie_v1/` so the original competition
dataset (R001..R120, D0001..D3000, intents.json) remains 100% untouched.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, Restaurant

# 3 restaurants per AP city (R121..R138) with 10 authentic, allergen-annotated dishes each (D3001..D3180)
_AP_CITY_SPECS = [
    {
        "city": "Visakhapatnam",
        "lat": 17.6868,
        "lng": 83.2185,
        "restaurants": [
            {
                "id": "R121",
                "name": "Vizag Coastal Kitchen",
                "cuisine": "Biryani",
                "description": "Curated regional Andhra kitchen serving coastal biryanis, gongura bowls, and Vizag favourites.",
                "rating": 4.6,
                "open_hours": "10:00-23:00",
                "price_band": 2,
                "dlat": 0.012,
                "dlng": -0.008,
                "dishes": [
                    ("Avakaya Paneer Biryani", "veg", False, 3, ["dairy"], 249, 18, 4.6),
                    ("Andhra Veg Pulao", "veg", True, 2, ["dairy"], 219, 16, 4.5),
                    ("Ulavacharu Veg Biryani", "veg", False, 3, [], 259, 18, 4.5),
                    ("Gutti Vankaya Rice Bowl", "veg", False, 3, ["peanut", "tree_nut"], 229, 16, 4.4),
                    ("Coastal Prawn Fry Biryani", "nonveg", False, 4, ["shellfish", "dairy"], 369, 22, 4.7),
                    ("Gongura Chicken Biryani", "nonveg", False, 4, ["dairy"], 319, 20, 4.6),
                    ("Kodi Vepudu Biryani", "nonveg", False, 5, [], 329, 20, 4.5),
                    ("Egg Masala Pulav", "egg", False, 3, ["egg"], 245, 16, 4.3),
                    ("Jain Jeera Rice & Dal", "veg", True, 1, [], 189, 14, 4.4),
                    ("Curd Rice with Pomegranate", "veg", True, 0, ["dairy"], 139, 10, 4.5),
                ],
            },
            {
                "id": "R122",
                "name": "RK Beach Tiffin House",
                "cuisine": "South Indian",
                "description": "Curated regional Andhra tiffin kitchen specializing in crispy pesarattu, idli, and millet breakfasts.",
                "rating": 4.5,
                "open_hours": "07:00-22:30",
                "price_band": 1,
                "dlat": -0.010,
                "dlng": 0.014,
                "dishes": [
                    ("MLA Pesarattu Upma", "veg", False, 2, [], 149, 12, 4.7),
                    ("Crispy Plain Pesarattu", "veg", True, 1, [], 119, 10, 4.5),
                    ("Ghee Karam Idli", "veg", False, 3, ["dairy"], 129, 10, 4.6),
                    ("Andhra Punugulu Plate", "veg", False, 2, [], 99, 12, 4.5),
                    ("Mysore Bonda (4 pcs)", "veg", False, 1, ["gluten"], 109, 12, 4.4),
                    ("Onion Rava Dosa", "veg", False, 2, ["gluten"], 159, 14, 4.3),
                    ("Sattvik Sabudana Khichdi", "veg", True, 1, ["peanut"], 139, 14, 4.4),
                    ("Steamed Idli & Tomato Chutney", "veg", True, 1, [], 105, 10, 4.6),
                    ("Filter Coffee & Rava Kesari", "veg", True, 0, ["dairy", "gluten", "tree_nut"], 125, 10, 4.5),
                    ("Spicy Mirchi Bajji", "veg", False, 4, [], 95, 10, 4.4),
                ],
            },
            {
                "id": "R123",
                "name": "Waltair Healthy & Sweets",
                "cuisine": "Healthy",
                "description": "Curated regional kitchen crafting millet bowls, salads, and traditional coastal Andhra sweets.",
                "rating": 4.4,
                "open_hours": "10:00-23:00",
                "price_band": 2,
                "dlat": 0.007,
                "dlng": 0.011,
                "dishes": [
                    ("Ragi Sangati & Veg Korma", "veg", False, 2, ["tree_nut"], 229, 16, 4.5),
                    ("Foxtail Millet Lemon Bowl", "veg", True, 1, [], 189, 14, 4.5),
                    ("Fresh Sprout Kosambari Salad", "veg", True, 1, [], 159, 10, 4.4),
                    ("Atreyapuram Pootharekulu (4 pcs)", "veg", True, 0, ["dairy", "tree_nut"], 210, 10, 4.7),
                    ("Madugula Halwa Cup", "veg", True, 0, ["dairy", "gluten", "tree_nut"], 195, 10, 4.6),
                    ("Grilled Herb Chicken Salad", "nonveg", False, 2, [], 279, 16, 4.5),
                    ("Boiled Egg Pepper Protein Bowl", "egg", False, 2, ["egg"], 199, 12, 4.3),
                    ("Jain Quinoa Veg Khichdi", "veg", True, 1, [], 219, 15, 4.4),
                    ("Tender Coconut Chia Pudding", "veg", True, 0, [], 169, 10, 4.5),
                    ("Oats & Vegetable Pongal", "veg", True, 1, ["gluten"], 179, 14, 4.3),
                ],
            },
        ],
    },
    {
        "city": "Vijayawada",
        "lat": 16.5062,
        "lng": 80.6480,
        "restaurants": [
            {
                "id": "R124",
                "name": "Bezawada Spice & Thali",
                "cuisine": "South Indian",
                "description": "Curated regional Andhra restaurant known for homestyle Vijayawada meals, pappu, and spicy curries.",
                "rating": 4.7,
                "open_hours": "10:00-23:00",
                "price_band": 2,
                "dlat": 0.009,
                "dlng": -0.011,
                "dishes": [
                    ("Bezawada Special Veg Thali", "veg", False, 3, ["dairy"], 269, 16, 4.8),
                    ("Gutti Vankaya Masala", "veg", False, 4, ["peanut", "tree_nut"], 219, 15, 4.6),
                    ("Mudda Pappu Avakaya Rice", "veg", False, 2, ["dairy"], 189, 12, 4.7),
                    ("Pesarattu & Ginger Chutney", "veg", True, 1, [], 139, 12, 4.5),
                    ("Gongura Dal Tadka Bowl", "veg", True, 2, [], 179, 14, 4.6),
                    ("Vijayawada Boneless Chicken Biryani", "nonveg", False, 4, ["dairy"], 329, 20, 4.8),
                    ("Natukodi Pulusu with Ragi Mudda", "nonveg", False, 5, [], 349, 22, 4.7),
                    ("Egg Bhurji Andhra Style", "egg", False, 3, ["egg"], 199, 14, 4.4),
                    ("Jain Tomato Pappu & Rice", "veg", True, 1, [], 185, 14, 4.5),
                    ("Curd Semiya Bowl", "veg", True, 0, ["dairy", "gluten"], 129, 10, 4.5),
                ],
            },
            {
                "id": "R125",
                "name": "Kanaka Durga Street Treats",
                "cuisine": "Street Food",
                "description": "Curated regional street-food spot serving Vijayawada punugulu, bajji, and evening snacks.",
                "rating": 4.5,
                "open_hours": "11:00-23:00",
                "price_band": 1,
                "dlat": -0.008,
                "dlng": 0.009,
                "dishes": [
                    ("Vijayawada Crispy Punugulu", "veg", False, 3, [], 109, 12, 4.7),
                    ("Stuffed Mirchi Bajji", "veg", False, 4, ["peanut"], 119, 12, 4.6),
                    ("Tomato Slice Bajji", "veg", False, 3, [], 115, 12, 4.5),
                    ("Masala Pori & Chana", "veg", True, 2, ["peanut"], 95, 10, 4.4),
                    ("Jain Banana Bajji", "veg", True, 1, [], 110, 12, 4.5),
                    ("Paneer Kathi Roll", "veg", False, 2, ["dairy", "gluten"], 169, 14, 4.4),
                    ("Spicy Chilli Paneer Dry", "veg", False, 4, ["dairy", "soy"], 229, 16, 4.5),
                    ("Masala Egg Bonda", "egg", False, 3, ["egg"], 135, 12, 4.4),
                    ("Mini Samosa (4 pcs)", "veg", False, 2, ["gluten"], 99, 10, 4.3),
                    ("Badam Milk Chilled", "veg", True, 0, ["dairy", "tree_nut"], 119, 10, 4.6),
                ],
            },
            {
                "id": "R126",
                "name": "Krishna River Desserts & Cafe",
                "cuisine": "Desserts",
                "description": "Curated regional dessert kitchen offering authentic Andhra sweets and fresh puddings.",
                "rating": 4.6,
                "open_hours": "10:00-23:30",
                "price_band": 2,
                "dlat": 0.005,
                "dlng": 0.012,
                "dishes": [
                    ("Dry Fruit Pootharekulu", "veg", True, 0, ["dairy", "tree_nut"], 229, 10, 4.8),
                    ("Bobbatlu (Puran Poli, 2 pcs)", "veg", True, 0, ["dairy", "gluten"], 159, 12, 4.7),
                    ("Sunnundalu (Urad Laddu, 4 pcs)", "veg", True, 0, ["dairy"], 169, 10, 4.6),
                    ("Warm Gavvalu Jaggery", "veg", True, 0, ["gluten"], 149, 10, 4.5),
                    ("Fresh Mango Fruit Custard", "veg", True, 0, ["dairy"], 155, 10, 4.5),
                    ("Dark Chocolate Brownie", "veg", False, 0, ["dairy", "gluten", "egg"], 179, 12, 4.4),
                    ("Saffron Rasmalai", "veg", True, 0, ["dairy", "tree_nut"], 165, 10, 4.6),
                    ("Peanut Chikki Bar Pack", "veg", True, 0, ["peanut"], 120, 10, 4.4),
                    ("Veg Paneer Puff & Chai", "veg", False, 1, ["dairy", "gluten"], 139, 12, 4.3),
                    ("Rose Sabja Falooda", "veg", True, 0, ["dairy", "tree_nut"], 189, 12, 4.5),
                ],
            },
        ],
    },
    {
        "city": "Guntur",
        "lat": 16.3067,
        "lng": 80.4365,
        "restaurants": [
            {
                "id": "R127",
                "name": "Guntur Mirchi Curry House",
                "cuisine": "North Indian",
                "description": "Curated regional Guntur kitchen famous for bold chilli curries, paneer specials, and wholesome thalis.",
                "rating": 4.6,
                "open_hours": "10:00-23:00",
                "price_band": 2,
                "dlat": 0.010,
                "dlng": -0.007,
                "dishes": [
                    ("Guntur Chilli Paneer Gravy", "veg", False, 4, ["dairy"], 249, 16, 4.7),
                    ("Mirchi Kadai Paneer", "veg", False, 4, ["dairy"], 259, 16, 4.6),
                    ("Butter Phulka & Dal Tadka", "veg", True, 1, ["dairy", "gluten"], 199, 14, 4.5),
                    ("Jain Jeera Aloo & Roti", "veg", True, 1, ["gluten"], 189, 14, 4.5),
                    ("Paneer Tikka Masala", "veg", False, 2, ["dairy"], 269, 18, 4.6),
                    ("Guntur Chicken Fry", "nonveg", False, 5, [], 299, 20, 4.7),
                    ("Spicy Mutton Pepper Masala", "nonveg", False, 5, [], 369, 24, 4.6),
                    ("Egg Curry & Jeera Rice", "egg", False, 3, ["egg"], 219, 16, 4.4),
                    ("Sweet Lassi Tall", "veg", True, 0, ["dairy"], 109, 10, 4.5),
                    ("Crispy Veg Manchurian", "veg", False, 3, ["soy", "gluten"], 209, 15, 4.4),
                ],
            },
            {
                "id": "R128",
                "name": "Brodipet South Tiffins",
                "cuisine": "South Indian",
                "description": "Curated regional tiffin spot preparing hot dosas, ghee podi idli, and spicy Guntur chutneys.",
                "rating": 4.5,
                "open_hours": "07:30-22:30",
                "price_band": 1,
                "dlat": -0.009,
                "dlng": 0.008,
                "dishes": [
                    ("Guntur Karam Dosa", "veg", False, 4, ["dairy"], 145, 12, 4.7),
                    ("Classic Masala Dosa", "veg", False, 2, [], 135, 12, 4.6),
                    ("Plain Crispy Dosa", "veg", True, 1, [], 109, 10, 4.5),
                    ("Ghee Podi Thatte Idli", "veg", False, 3, ["dairy"], 125, 10, 4.6),
                    ("Steamed Idli Vada Combo", "veg", True, 1, [], 119, 10, 4.5),
                    ("Pongal & Peanut Chutney", "veg", False, 1, ["dairy", "peanut"], 129, 12, 4.4),
                    ("Rava Onion Uthappam", "veg", False, 2, ["gluten"], 149, 14, 4.4),
                    ("Jain Vegetable Upma", "veg", True, 1, ["gluten"], 115, 10, 4.3),
                    ("Semiya Upma Bowl", "veg", True, 1, ["gluten"], 115, 10, 4.3),
                    ("Tomato Rice & Raita", "veg", True, 2, ["dairy"], 149, 12, 4.5),
                ],
            },
            {
                "id": "R129",
                "name": "Arundelpet Wok & Biryani",
                "cuisine": "Chinese",
                "description": "Curated regional Indo-Chinese & spice-bowl kitchen delivering fast noodles and fried rice across Guntur.",
                "rating": 4.3,
                "open_hours": "11:00-23:30",
                "price_band": 2,
                "dlat": 0.006,
                "dlng": 0.011,
                "dishes": [
                    ("Guntur Schezwan Veg Fried Rice", "veg", False, 4, ["soy"], 209, 15, 4.5),
                    ("Veg Hakka Noodles", "veg", False, 2, ["soy", "gluten"], 199, 15, 4.4),
                    ("Crispy Honey Chilli Potato", "veg", False, 3, ["soy"], 189, 14, 4.4),
                    ("Kung Pao Paneer Bowl", "veg", False, 3, ["dairy", "peanut", "soy"], 249, 16, 4.5),
                    ("Clear Veg Sweet Corn Soup", "veg", True, 1, [], 139, 12, 4.4),
                    ("Steamed Veg Momos (6 pcs)", "veg", False, 2, ["gluten"], 159, 14, 4.3),
                    ("Egg Fried Rice", "egg", False, 2, ["egg", "soy"], 219, 15, 4.4),
                    ("Chilli Chicken Dry", "nonveg", False, 4, ["soy", "gluten"], 279, 18, 4.6),
                    ("Chicken Hakka Noodles", "nonveg", False, 3, ["soy", "gluten"], 269, 18, 4.5),
                    ("Jain Burnt Garlic Rice", "veg", True, 1, ["soy"], 195, 14, 4.2),
                ],
            },
        ],
    },
    {
        "city": "Tirupati",
        "lat": 13.6288,
        "lng": 79.4192,
        "restaurants": [
            {
                "id": "R130",
                "name": "Sapthagiri Pure Veg & Jain",
                "cuisine": "South Indian",
                "description": "Curated regional sattvik pure-veg and Jain restaurant serving temple-town meals, pongal, and tiffins.",
                "rating": 4.8,
                "open_hours": "07:00-22:30",
                "price_band": 1,
                "dlat": 0.008,
                "dlng": -0.009,
                "dishes": [
                    ("Tirupati Ven Pongal & Ghee", "veg", True, 1, ["dairy", "tree_nut"], 149, 12, 4.8),
                    ("Pure Veg Temple Thali", "veg", True, 1, ["dairy"], 239, 16, 4.8),
                    ("Jain Pulihora (Tamarind Rice)", "veg", True, 2, ["peanut", "tree_nut"], 159, 12, 4.7),
                    ("Oil-Free Steamed Idli (4 pcs)", "veg", True, 0, [], 109, 10, 4.7),
                    ("Jain Coconut Rice Bowl", "veg", True, 1, [], 149, 12, 4.6),
                    ("Crispy Medu Vada (3 pcs)", "veg", True, 1, [], 119, 12, 4.6),
                    ("Ghee Masala Dosa", "veg", False, 2, ["dairy"], 159, 12, 4.7),
                    ("Curd Rice with Curry Leaves", "veg", True, 0, ["dairy"], 135, 10, 4.7),
                    ("Rava Kesari Bhath", "veg", True, 0, ["dairy", "gluten", "tree_nut"], 125, 10, 4.6),
                    ("Lemon Semiya Bowl", "veg", True, 1, ["gluten"], 139, 12, 4.5),
                ],
            },
            {
                "id": "R131",
                "name": "Alipiri Biryani & Bowls",
                "cuisine": "Biryani",
                "description": "Curated regional kitchen serving Rayalaseema-spiced biryanis and family veg/nonveg bowls.",
                "rating": 4.5,
                "open_hours": "11:00-23:00",
                "price_band": 2,
                "dlat": -0.011,
                "dlng": 0.007,
                "dishes": [
                    ("Rayalaseema Paneer Biryani", "veg", False, 3, ["dairy"], 259, 18, 4.6),
                    ("Veg Dum Handi Biryani", "veg", False, 2, ["dairy", "tree_nut"], 239, 18, 4.5),
                    ("Mushroom Pepper Biryani", "veg", False, 3, [], 249, 18, 4.5),
                    ("Jain Cashew Pulao", "veg", True, 1, ["tree_nut", "dairy"], 229, 16, 4.4),
                    ("Tirupati Chicken Dum Biryani", "nonveg", False, 4, ["dairy"], 319, 20, 4.7),
                    ("Rayalaseema Mutton Biryani", "nonveg", False, 4, ["dairy"], 389, 24, 4.6),
                    ("Roasted Egg Biryani", "egg", False, 3, ["egg", "dairy"], 249, 16, 4.4),
                    ("Boondi Raita & Salan", "veg", True, 0, ["dairy"], 79, 8, 4.5),
                    ("Paneer Butter Masala Bowl", "veg", False, 2, ["dairy"], 269, 16, 4.6),
                    ("Gobi 65 Starter", "veg", False, 3, [], 189, 14, 4.5),
                ],
            },
            {
                "id": "R132",
                "name": "Srinivasa Sweets & Bakery",
                "cuisine": "Desserts",
                "description": "Curated regional sweet shop crafting laddus, mysore pak, and milk desserts in Tirupati.",
                "rating": 4.7,
                "open_hours": "09:00-22:30",
                "price_band": 1,
                "dlat": 0.004,
                "dlng": 0.010,
                "dishes": [
                    ("Ghee Boondi Laddu (4 pcs)", "veg", True, 0, ["dairy", "tree_nut"], 189, 10, 4.8),
                    ("Soft Milk Mysore Pak", "veg", True, 0, ["dairy"], 179, 10, 4.7),
                    ("Kaju Katli Gift Box", "veg", True, 0, ["tree_nut"], 249, 10, 4.8),
                    ("Hot Gulab Jamun (3 pcs)", "veg", True, 0, ["dairy", "gluten"], 119, 10, 4.6),
                    ("Fresh Fruit Salad & Cream", "veg", True, 0, ["dairy"], 149, 10, 4.5),
                    ("Badam Halwa Cup", "veg", True, 0, ["dairy", "tree_nut"], 169, 10, 4.6),
                    ("Dry Fruit Ragi Laddu", "veg", True, 0, ["tree_nut"], 159, 10, 4.5),
                    ("Chilled Mango Lassi", "veg", True, 0, ["dairy"], 115, 8, 4.6),
                    ("Jain Sweet Corn Chaat", "veg", True, 1, [], 119, 10, 4.4),
                    ("Vegetable Cutlet (2 pcs)", "veg", False, 2, ["gluten"], 109, 12, 4.3),
                ],
            },
        ],
    },
    {
        "city": "Nellore",
        "lat": 14.4426,
        "lng": 79.9865,
        "restaurants": [
            {
                "id": "R133",
                "name": "Nellore Chepala & Biryani Hub",
                "cuisine": "Seafood",
                "description": "Curated regional Nellore kitchen serving coastal fish pulusu, curries, and spiced rice meals.",
                "rating": 4.6,
                "open_hours": "11:00-23:00",
                "price_band": 2,
                "dlat": 0.009,
                "dlng": -0.008,
                "dishes": [
                    ("Nellore Chepala Pulusu & Rice", "nonveg", False, 4, [], 329, 22, 4.8),
                    ("Coastal Prawn Roast", "nonveg", False, 4, ["shellfish"], 359, 20, 4.7),
                    ("Tawa Fish Fry (2 pcs)", "nonveg", False, 3, [], 289, 18, 4.6),
                    ("Nellore Chicken Biryani", "nonveg", False, 4, ["dairy"], 309, 20, 4.6),
                    ("Gongura Veg Meal Bowl", "veg", True, 2, [], 199, 14, 4.5),
                    ("Avakaya Paneer Bowl", "veg", False, 3, ["dairy"], 229, 16, 4.5),
                    ("Jain Dal Fry & Steamed Rice", "veg", True, 1, [], 179, 14, 4.4),
                    ("Boiled Egg Pepper Roast", "egg", False, 3, ["egg"], 189, 14, 4.3),
                    ("Plain Curd & Jeera Rice", "veg", True, 0, ["dairy"], 145, 12, 4.5),
                    ("Fresh Lime Mint Cooler", "veg", True, 0, [], 89, 8, 4.5),
                ],
            },
            {
                "id": "R134",
                "name": "Penna Pure Veg Kitchen",
                "cuisine": "South Indian",
                "description": "Curated regional pure-veg kitchen known for Nellore karam dosa, vada, and homestyle meals.",
                "rating": 4.5,
                "open_hours": "07:30-22:30",
                "price_band": 1,
                "dlat": -0.007,
                "dlng": 0.009,
                "dishes": [
                    ("Nellore Ghee Karam Dosa", "veg", False, 4, ["dairy"], 149, 12, 4.7),
                    ("Nellore Malai Dosa", "veg", False, 2, ["dairy"], 159, 12, 4.6),
                    ("Idli Sambar Dip", "veg", True, 1, [], 105, 10, 4.5),
                    ("Pesarattu Plain", "veg", True, 1, [], 125, 12, 4.5),
                    ("Nellore Veg Mini Meals", "veg", False, 2, ["dairy"], 199, 15, 4.6),
                    ("Jain Kaju Tomato Curry & Rice", "veg", True, 1, ["tree_nut"], 219, 15, 4.4),
                    ("Crispy Onion Pakoda", "veg", False, 2, [], 115, 12, 4.4),
                    ("Malai Khaja Dessert", "veg", True, 0, ["dairy", "gluten"], 139, 10, 4.6),
                    ("Tomato Bath Bowl", "veg", True, 2, [], 129, 12, 4.4),
                    ("Sweet Pongal", "veg", True, 0, ["dairy", "tree_nut"], 135, 12, 4.5),
                ],
            },
            {
                "id": "R135",
                "name": "Magunta Healthy Bowls",
                "cuisine": "Healthy",
                "description": "Curated regional wellness kitchen serving millet khichdi, salads, and cold-pressed bowls in Nellore.",
                "rating": 4.4,
                "open_hours": "10:00-22:30",
                "price_band": 2,
                "dlat": 0.005,
                "dlng": -0.011,
                "dishes": [
                    ("Millet Veg Khichdi", "veg", True, 1, [], 189, 14, 4.5),
                    ("Quinoa Pomegranate Salad", "veg", True, 1, [], 199, 12, 4.5),
                    ("Roasted Paneer Tikka Salad", "veg", False, 2, ["dairy"], 239, 15, 4.6),
                    ("Herb Grilled Chicken Bowl", "nonveg", False, 2, [], 269, 16, 4.5),
                    ("Sprouted Moong Chaat", "veg", True, 2, [], 139, 10, 4.4),
                    ("Jain Vegetable Clear Soup", "veg", True, 1, [], 129, 12, 4.4),
                    ("Egg White Avocado Toast", "egg", False, 1, ["egg", "gluten"], 219, 12, 4.3),
                    ("Greek Yogurt Berry Bowl", "veg", True, 0, ["dairy"], 179, 10, 4.5),
                    ("Steamed Broccoli & Dal Bowl", "veg", True, 1, [], 169, 14, 4.3),
                    ("Watermelon Mint Bowl", "veg", True, 0, [], 119, 8, 4.6),
                ],
            },
        ],
    },
    {
        "city": "Kakinada",
        "lat": 16.9891,
        "lng": 82.2475,
        "restaurants": [
            {
                "id": "R136",
                "name": "Kakinada Kaja & Sweet Heritage",
                "cuisine": "Desserts",
                "description": "Curated regional Godavari sweet house renowned for Kakinada Gottam Kaja, Madatha Kaja, and traditional mithai.",
                "rating": 4.8,
                "open_hours": "09:00-22:30",
                "price_band": 1,
                "dlat": 0.008,
                "dlng": -0.006,
                "dishes": [
                    ("Kakinada Gottam Kaja (4 pcs)", "veg", True, 0, ["dairy", "gluten"], 159, 10, 4.9),
                    ("Madatha Kaja Traditional (4 pcs)", "veg", True, 0, ["dairy", "gluten"], 169, 10, 4.8),
                    ("Godavari Pootharekulu Pack", "veg", True, 0, ["dairy", "tree_nut"], 219, 10, 4.8),
                    ("Bellam Gavvalu Cup", "veg", True, 0, ["gluten"], 139, 10, 4.6),
                    ("Dry Fruit Rasmalai", "veg", True, 0, ["dairy", "tree_nut"], 165, 10, 4.7),
                    ("Warm Gulab Jamun (3 pcs)", "veg", True, 0, ["dairy", "gluten"], 119, 10, 4.6),
                    ("Chilled Rose Kheer", "veg", True, 0, ["dairy", "tree_nut"], 149, 10, 4.5),
                    ("Pure Veg Pesarattu Upma", "veg", False, 2, [], 139, 12, 4.6),
                    ("Jain Cashew Pongal", "veg", True, 1, ["dairy", "tree_nut"], 155, 12, 4.5),
                    ("Ginger Tea & Crispy Samosa", "veg", False, 2, ["gluten"], 109, 10, 4.5),
                ],
            },
            {
                "id": "R137",
                "name": "Godavari Coastal Biryani",
                "cuisine": "Seafood",
                "description": "Curated regional Godavari delta kitchen serving coastal curries, biryanis, and spicy Andhra bowls.",
                "rating": 4.6,
                "open_hours": "11:00-23:00",
                "price_band": 2,
                "dlat": -0.009,
                "dlng": 0.008,
                "dishes": [
                    ("Kakinada Prawn Pulao", "nonveg", False, 4, ["shellfish", "dairy"], 369, 22, 4.7),
                    ("Godavari Crab Masala", "nonveg", False, 4, ["shellfish"], 399, 24, 4.7),
                    ("Konaseema Chicken Biryani", "nonveg", False, 4, ["dairy"], 319, 20, 4.6),
                    ("Royyala Vepudu Starter", "nonveg", False, 5, ["shellfish"], 349, 18, 4.6),
                    ("Panasakaya (Jackfruit) Biryani", "veg", True, 3, ["dairy"], 259, 18, 4.7),
                    ("Gongura Paneer Pulao", "veg", False, 3, ["dairy"], 249, 18, 4.5),
                    ("Jain Vegetable Dum Biryani", "veg", True, 1, [], 229, 16, 4.4),
                    ("Spicy Egg Masala Biryani", "egg", False, 3, ["egg", "dairy"], 245, 16, 4.4),
                    ("Gutti Vankaya Curry & Rice", "veg", False, 3, ["peanut", "tree_nut"], 219, 16, 4.5),
                    ("Butter Milk & Mint Glass", "veg", True, 0, ["dairy"], 79, 6, 4.5),
                ],
            },
            {
                "id": "R138",
                "name": "Bhanugudi Tiffins & Meals",
                "cuisine": "South Indian",
                "description": "Curated regional Kakinada tiffin center preparing pesarattu, dibba rotti, and pure-veg meals.",
                "rating": 4.5,
                "open_hours": "07:00-22:30",
                "price_band": 1,
                "dlat": 0.006,
                "dlng": 0.011,
                "dishes": [
                    ("Godavari Dibba Rotti & Chutney", "veg", False, 2, [], 139, 14, 4.7),
                    ("Crispy Onion Pesarattu", "veg", False, 2, [], 135, 12, 4.6),
                    ("Steamed Idli (4 pcs)", "veg", True, 0, [], 99, 10, 4.6),
                    ("Konaseema Veg Meals", "veg", False, 2, ["dairy"], 219, 16, 4.6),
                    ("Jain Tomato Rice Bowl", "veg", True, 1, [], 145, 12, 4.5),
                    ("Curd Rice with Mango Pickle", "veg", False, 2, ["dairy"], 139, 10, 4.5),
                    ("Medu Vada Plate", "veg", True, 1, [], 115, 12, 4.5),
                    ("Ghee Karam Uttapam", "veg", False, 3, ["dairy"], 149, 12, 4.4),
                    ("Peanut Chutney & Plain Dosa", "veg", False, 1, ["peanut"], 119, 10, 4.4),
                    ("Filter Coffee Flask", "veg", True, 0, ["dairy"], 99, 8, 4.6),
                ],
            },
        ],
    },
]


def import_andhra_pradesh_extension(db: Session) -> dict[str, int]:
    """Idempotently seed curated Andhra Pradesh restaurants (R121..R138) and dishes (D3001..D3180)."""
    existing_rests = {
        r.id: r for r in db.scalars(select(Restaurant).where(Restaurant.id.like("R12%") | Restaurant.id.like("R13%"))).all()
    }
    existing_dishes = {
        d.id: d for d in db.scalars(select(Dish).where(Dish.id >= "D3001")).all()
    }

    rest_inserted = 0
    rest_updated = 0
    dish_inserted = 0
    dish_updated = 0

    dish_num = 3001
    pending_dishes: list[tuple[str, str, tuple]] = []

    for city_spec in _AP_CITY_SPECS:
        city_name = city_spec["city"]
        base_lat = city_spec["lat"]
        base_lng = city_spec["lng"]

        for rspec in city_spec["restaurants"]:
            rid = rspec["id"]
            existing_r = existing_rests.get(rid)
            r_lat = round(base_lat + rspec["dlat"], 5)
            r_lng = round(base_lng + rspec["dlng"], 5)
            r_rating = float(rspec["rating"])
            r_pb = int(rspec["price_band"])
            if existing_r is None:
                r_obj = Restaurant(
                    id=rid,
                    name=rspec["name"],
                    city=city_name,
                    cuisine=rspec["cuisine"],
                    description=rspec["description"],
                    lat=r_lat,
                    lng=r_lng,
                    rating=r_rating,
                    open_hours=rspec["open_hours"],
                    is_open=True,
                    price_band=r_pb,
                )
                db.add(r_obj)
                existing_rests[rid] = r_obj
                rest_inserted += 1
            elif (
                existing_r.name != rspec["name"]
                or existing_r.city != city_name
                or existing_r.cuisine != rspec["cuisine"]
                or existing_r.description != rspec["description"]
                or existing_r.lat != r_lat
                or existing_r.lng != r_lng
                or existing_r.rating != r_rating
                or existing_r.open_hours != rspec["open_hours"]
                or not existing_r.is_open
                or existing_r.price_band != r_pb
            ):
                existing_r.name = rspec["name"]
                existing_r.city = city_name
                existing_r.cuisine = rspec["cuisine"]
                existing_r.description = rspec["description"]
                existing_r.lat = r_lat
                existing_r.lng = r_lng
                existing_r.rating = r_rating
                existing_r.open_hours = rspec["open_hours"]
                existing_r.is_open = True
                existing_r.price_band = r_pb
                rest_updated += 1

            for d_tuple in rspec["dishes"]:
                did = f"D{dish_num:04d}"
                dish_num += 1
                pending_dishes.append((did, rid, d_tuple))

    if rest_inserted or rest_updated:
        db.flush()

    for did, rid, d_tuple in pending_dishes:
        name, veg_type, jain_friendly, spice_level, allergens, price, prep_min, rating = d_tuple
        allergens_list = list(allergens)
        existing_d = existing_dishes.get(did)
        if existing_d is None:
            d_obj = Dish(
                id=did,
                restaurant_id=rid,
                name=name,
                veg_type=veg_type,
                jain_friendly=jain_friendly,
                spice_level=spice_level,
                allergens=allergens_list,
                price=price,
                prep_minutes=prep_min,
                rating=rating,
                is_available=True,
            )
            db.add(d_obj)
            existing_dishes[did] = d_obj
            dish_inserted += 1
        elif (
            existing_d.restaurant_id != rid
            or existing_d.name != name
            or existing_d.veg_type != veg_type
            or existing_d.jain_friendly != jain_friendly
            or existing_d.spice_level != spice_level
            or list(existing_d.allergens or []) != allergens_list
            or existing_d.price != price
            or existing_d.prep_minutes != prep_min
            or existing_d.rating != rating
            or not existing_d.is_available
        ):
            existing_d.restaurant_id = rid
            existing_d.name = name
            existing_d.veg_type = veg_type
            existing_d.jain_friendly = jain_friendly
            existing_d.spice_level = spice_level
            existing_d.allergens = allergens_list
            existing_d.price = price
            existing_d.prep_minutes = prep_min
            existing_d.rating = rating
            existing_d.is_available = True
            dish_updated += 1

    if rest_inserted or rest_updated or dish_inserted or dish_updated:
        db.commit()
    total_rests = sum(len(c["restaurants"]) for c in _AP_CITY_SPECS)
    total_dishes = dish_num - 3001
    return {
        "ap_restaurants_total": total_rests,
        "ap_restaurants_inserted": rest_inserted,
        "ap_restaurants_updated": rest_updated,
        "ap_dishes_total": total_dishes,
        "ap_dishes_inserted": dish_inserted,
        "ap_dishes_updated": dish_updated,
    }
