"""
Nutrition Knowledge Agent
Fetches and processes nutritional data from reliable sources
Uses RAG (Retrieval Augmented Generation) for food composition data
"""

import json
import logging
import re
from typing import Dict, List, Optional, Any
from watsonx_client import get_granite_client

logger = logging.getLogger(__name__)


# Comprehensive food nutrition database (USDA-based)
FOOD_NUTRITION_DB = {
    "apple": {
        "calories": 95, "protein": 0.5, "carbs": 25, "fat": 0.3,
        "fiber": 4.4, "sugar": 19, "vitamins": {"C": 14, "B6": 0.1},
        "minerals": {"potassium": 195, "calcium": 11},
        "serving": "1 medium (182g)", "glycemic_index": 36
    },
    "banana": {
        "calories": 105, "protein": 1.3, "carbs": 27, "fat": 0.4,
        "fiber": 3.1, "sugar": 14, "vitamins": {"C": 10, "B6": 0.4},
        "minerals": {"potassium": 422, "magnesium": 32},
        "serving": "1 medium (118g)", "glycemic_index": 51
    },
    "chicken breast": {
        "calories": 165, "protein": 31, "carbs": 0, "fat": 3.6,
        "fiber": 0, "sugar": 0, "vitamins": {"B12": 0.3, "B6": 1.0},
        "minerals": {"phosphorus": 220, "selenium": 27},
        "serving": "100g cooked", "glycemic_index": 0
    },
    "salmon": {
        "calories": 208, "protein": 20, "carbs": 0, "fat": 13,
        "fiber": 0, "sugar": 0, "vitamins": {"D": 447, "B12": 3.2},
        "minerals": {"omega3": 2260, "selenium": 36},
        "serving": "100g cooked", "glycemic_index": 0
    },
    "brown rice": {
        "calories": 216, "protein": 5, "carbs": 45, "fat": 1.8,
        "fiber": 3.5, "sugar": 0.7, "vitamins": {"B1": 0.2, "B3": 3.0},
        "minerals": {"magnesium": 84, "phosphorus": 162},
        "serving": "1 cup cooked (195g)", "glycemic_index": 50
    },
    "spinach": {
        "calories": 7, "protein": 0.9, "carbs": 1.1, "fat": 0.1,
        "fiber": 0.7, "sugar": 0.1, "vitamins": {"K": 145, "A": 469, "C": 8.4},
        "minerals": {"iron": 0.8, "calcium": 30},
        "serving": "1 cup raw (30g)", "glycemic_index": 15
    },
    "oatmeal": {
        "calories": 150, "protein": 5, "carbs": 27, "fat": 3,
        "fiber": 4, "sugar": 1, "vitamins": {"B1": 0.2, "B5": 0.5},
        "minerals": {"magnesium": 56, "phosphorus": 180},
        "serving": "1/2 cup dry (40g)", "glycemic_index": 55
    },
    "eggs": {
        "calories": 155, "protein": 13, "carbs": 1.1, "fat": 11,
        "fiber": 0, "sugar": 1.1, "vitamins": {"D": 82, "B12": 1.1, "A": 149},
        "minerals": {"selenium": 32, "phosphorus": 198},
        "serving": "2 large eggs (100g)", "glycemic_index": 0
    },
    "Greek yogurt": {
        "calories": 100, "protein": 17, "carbs": 6, "fat": 0.7,
        "fiber": 0, "sugar": 6, "vitamins": {"B12": 1.3, "B2": 0.3},
        "minerals": {"calcium": 187, "phosphorus": 194},
        "serving": "170g (6oz)", "glycemic_index": 11
    },
    "quinoa": {
        "calories": 222, "protein": 8, "carbs": 39, "fat": 3.5,
        "fiber": 5, "sugar": 1.6, "vitamins": {"B1": 0.2, "B2": 0.2},
        "minerals": {"magnesium": 118, "iron": 2.8},
        "serving": "1 cup cooked (185g)", "glycemic_index": 53
    },
    "avocado": {
        "calories": 234, "protein": 2.9, "carbs": 12, "fat": 21,
        "fiber": 10, "sugar": 0.9, "vitamins": {"K": 42, "C": 20, "B5": 3.5},
        "minerals": {"potassium": 975, "magnesium": 58},
        "serving": "1 whole (200g)", "glycemic_index": 10
    },
    "broccoli": {
        "calories": 55, "protein": 3.7, "carbs": 11, "fat": 0.6,
        "fiber": 5.1, "sugar": 2.6, "vitamins": {"C": 135, "K": 116, "A": 60},
        "minerals": {"calcium": 86, "iron": 1.1},
        "serving": "1 cup (91g)", "glycemic_index": 10
    },
    "sweet potato": {
        "calories": 103, "protein": 2.3, "carbs": 24, "fat": 0.1,
        "fiber": 3.8, "sugar": 7.4, "vitamins": {"A": 1403, "C": 22, "B6": 0.5},
        "minerals": {"potassium": 541, "manganese": 0.6},
        "serving": "1 medium (130g)", "glycemic_index": 44
    },
    "almonds": {
        "calories": 164, "protein": 6, "carbs": 6, "fat": 14,
        "fiber": 3.5, "sugar": 1.2, "vitamins": {"E": 7.4, "B2": 0.3},
        "minerals": {"magnesium": 76, "calcium": 76},
        "serving": "1 oz (28g)", "glycemic_index": 0
    },
    "lentils": {
        "calories": 230, "protein": 18, "carbs": 40, "fat": 0.8,
        "fiber": 16, "sugar": 3.6, "vitamins": {"B1": 0.3, "B9": 358},
        "minerals": {"iron": 6.6, "magnesium": 71},
        "serving": "1 cup cooked (198g)", "glycemic_index": 32
    },
    "milk": {
        "calories": 149, "protein": 8, "carbs": 12, "fat": 8,
        "fiber": 0, "sugar": 12, "vitamins": {"D": 115, "B12": 1.1, "A": 112},
        "minerals": {"calcium": 276, "phosphorus": 222},
        "serving": "1 cup (244ml)", "glycemic_index": 31
    },
    "white rice": {
        "calories": 206, "protein": 4.3, "carbs": 45, "fat": 0.4,
        "fiber": 0.6, "sugar": 0, "vitamins": {"B1": 0.2, "B3": 1.9},
        "minerals": {"magnesium": 19, "phosphorus": 68},
        "serving": "1 cup cooked (186g)", "glycemic_index": 73
    },
    "tofu": {
        "calories": 76, "protein": 8, "carbs": 2, "fat": 4,
        "fiber": 0.3, "sugar": 0.5, "vitamins": {"B1": 0.1, "B2": 0.1},
        "minerals": {"calcium": 350, "iron": 2.7},
        "serving": "100g firm", "glycemic_index": 15
    },
    "blueberries": {
        "calories": 84, "protein": 1.1, "carbs": 21, "fat": 0.5,
        "fiber": 3.6, "sugar": 15, "vitamins": {"C": 14, "K": 29},
        "minerals": {"manganese": 0.5, "copper": 0.1},
        "serving": "1 cup (148g)", "glycemic_index": 53
    },
    "olive oil": {
        "calories": 119, "protein": 0, "carbs": 0, "fat": 13.5,
        "fiber": 0, "sugar": 0, "vitamins": {"E": 1.9, "K": 8.1},
        "minerals": {"omega9": 9900},
        "serving": "1 tablespoon (13.5g)", "glycemic_index": 0
    }
}

# Disease-specific food recommendations
DISEASE_FOOD_GUIDE = {
    "diabetes": {
        "recommended": ["spinach", "broccoli", "eggs", "salmon", "almonds", "Greek yogurt", "quinoa", "sweet potato"],
        "avoid": ["white rice", "sugar", "refined flour", "processed foods", "fruit juice"],
        "target_gi": "< 55",
        "carb_limit": "45-60g per meal",
        "key_nutrients": ["fiber", "magnesium", "chromium", "omega-3"]
    },
    "heart_disease": {
        "recommended": ["salmon", "oatmeal", "avocado", "blueberries", "spinach", "almonds", "olive oil", "lentils"],
        "avoid": ["saturated fats", "trans fats", "excess sodium", "processed meats", "fried foods"],
        "sodium_limit": "< 1500mg/day",
        "key_nutrients": ["omega-3", "fiber", "potassium", "antioxidants"]
    },
    "hypertension": {
        "recommended": ["spinach", "sweet potato", "banana", "salmon", "Greek yogurt", "oatmeal"],
        "avoid": ["high-sodium foods", "processed foods", "alcohol", "caffeine"],
        "sodium_limit": "< 2300mg/day",
        "key_nutrients": ["potassium", "magnesium", "calcium", "fiber"]
    },
    "obesity": {
        "recommended": ["spinach", "broccoli", "eggs", "chicken breast", "Greek yogurt", "oatmeal", "lentils"],
        "avoid": ["high-calorie snacks", "sugary drinks", "fast food", "refined carbs"],
        "calorie_deficit": "500-750 kcal/day below TDEE",
        "key_nutrients": ["protein", "fiber", "water-rich foods"]
    },
    "anemia": {
        "recommended": ["lentils", "spinach", "tofu", "quinoa", "broccoli", "eggs"],
        "avoid": ["tea/coffee with meals", "calcium-rich foods at same time"],
        "key_nutrients": ["iron", "vitamin C", "folate", "B12"]
    }
}


class NutritionKnowledgeAgent:
    """
    Agent 1: Nutrition Knowledge Agent
    Fetches nutritional data, processes food queries using RAG
    """

    def __init__(self):
        self.ai_client = get_granite_client()
        self.food_db = FOOD_NUTRITION_DB
        self.disease_guide = DISEASE_FOOD_GUIDE
        self.agent_name = "Nutrition Knowledge Agent"
        logger.info(f"✅ {self.agent_name} initialized")

    def get_food_nutrition(self, food_name: str) -> Dict[str, Any]:
        """Retrieve nutritional data for a specific food"""
        food_lower = food_name.lower().strip()

        # Direct lookup
        if food_lower in self.food_db:
            data = self.food_db[food_lower].copy()
            data["food_name"] = food_name
            data["source"] = "USDA FoodData Central"
            return data

        # Partial match
        for key in self.food_db:
            if food_lower in key or key in food_lower:
                data = self.food_db[key].copy()
                data["food_name"] = food_name
                data["source"] = "USDA FoodData Central"
                return data

        # AI-powered lookup for unknown foods
        return self._ai_nutrition_lookup(food_name)

    def _ai_nutrition_lookup(self, food_name: str) -> Dict[str, Any]:
        """Use Granite AI to look up nutrition for unlisted foods"""
        system_prompt = """You are a nutrition expert with access to USDA FoodData Central database.
        Provide accurate nutritional information in JSON format."""

        user_prompt = f"""Provide detailed nutritional information for: {food_name}
        
        Return ONLY a JSON object with these exact fields:
        {{
            "food_name": "{food_name}",
            "calories": <number per 100g>,
            "protein": <grams per 100g>,
            "carbs": <grams per 100g>,
            "fat": <grams per 100g>,
            "fiber": <grams per 100g>,
            "sugar": <grams per 100g>,
            "serving": "<standard serving size>",
            "key_nutrients": "<important vitamins/minerals>",
            "health_benefits": "<2-3 main health benefits>",
            "source": "IBM Granite AI / USDA Reference"
        }}"""

        response = self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=512)

        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except (json.JSONDecodeError, AttributeError):
            pass

        return {
            "food_name": food_name,
            "calories": 150,
            "protein": 5,
            "carbs": 20,
            "fat": 5,
            "fiber": 2,
            "serving": "100g",
            "source": "IBM Granite AI Estimate",
            "note": f"Estimated values for {food_name}"
        }

    def search_nutrition_rag(self, query: str) -> str:
        """RAG-based nutrition knowledge retrieval and summarization"""
        # Identify foods mentioned in query
        mentioned_foods = []
        for food in self.food_db.keys():
            if food in query.lower():
                mentioned_foods.append(food)

        # Build context from database
        context_parts = []
        for food in mentioned_foods[:5]:
            data = self.food_db[food]
            context_parts.append(
                f"{food}: {data['calories']} cal, {data['protein']}g protein, "
                f"{data['carbs']}g carbs, {data['fat']}g fat per {data['serving']}"
            )

        context = "\n".join(context_parts) if context_parts else "Using general nutritional knowledge"

        system_prompt = """You are the Nutrition Knowledge Agent, powered by IBM Granite AI.
        You provide accurate, evidence-based nutritional information from USDA and WHO guidelines.
        Be concise, specific, and helpful."""

        user_prompt = f"""Query: {query}

Nutritional Data Context:
{context}

Provide a comprehensive, accurate nutritional answer with:
1. Direct answer to the query
2. Nutritional breakdown if applicable
3. Health implications
4. Practical recommendations"""

        return self.ai_client.generate_structured(system_prompt, user_prompt)

    def get_nutrient_comparison(self, foods: List[str]) -> Dict[str, Any]:
        """Compare nutritional profiles of multiple foods"""
        comparison = {}
        for food in foods:
            comparison[food] = self.get_food_nutrition(food)
        return comparison

    def get_disease_food_guide(self, condition: str) -> Dict[str, Any]:
        """Get food recommendations for specific health conditions"""
        condition_lower = condition.lower()
        for key in self.disease_guide:
            if key in condition_lower or condition_lower in key:
                guide = self.disease_guide[key].copy()
                guide["condition"] = condition
                # Enrich with detailed nutrition for recommended foods
                guide["food_details"] = {}
                for food in guide["recommended"][:5]:
                    if food in self.food_db:
                        guide["food_details"][food] = self.food_db[food]
                return guide

        # Use AI for unlisted conditions
        return self._ai_disease_guide(condition)

    def _ai_disease_guide(self, condition: str) -> Dict[str, Any]:
        """AI-generated disease-specific food guide"""
        system_prompt = "You are a clinical nutritionist specializing in therapeutic diets."
        user_prompt = f"""Create a dietary guide for managing: {condition}

Include:
1. 8-10 recommended foods with reasons
2. 5-6 foods to avoid with reasons
3. Key nutrients to focus on
4. Daily nutritional targets
5. Meal timing recommendations"""

        response = self.ai_client.generate_structured(system_prompt, user_prompt)
        return {
            "condition": condition,
            "ai_guide": response,
            "source": "IBM Granite AI - Clinical Nutrition Guidelines"
        }

    def calculate_daily_requirements(self, user_profile: Dict) -> Dict[str, Any]:
        """Calculate personalized daily nutritional requirements using Harris-Benedict equation"""
        age = user_profile.get("age", 30)
        gender = user_profile.get("gender", "male").lower()
        weight = user_profile.get("weight", 70)  # kg
        height = user_profile.get("height", 170)  # cm
        activity_level = user_profile.get("activity_level", "moderate")
        goal = user_profile.get("goal", "maintain")

        # Harris-Benedict BMR
        if gender == "female":
            bmr = 655.1 + (9.563 * weight) + (1.850 * height) - (4.676 * age)
        else:
            bmr = 66.47 + (13.75 * weight) + (5.003 * height) - (6.755 * age)

        # Activity multipliers
        activity_multipliers = {
            "sedentary": 1.2,
            "light": 1.375,
            "moderate": 1.55,
            "active": 1.725,
            "very_active": 1.9
        }

        tdee = bmr * activity_multipliers.get(activity_level, 1.55)

        # Adjust for goal
        if goal == "lose":
            target_calories = tdee - 500
        elif goal == "gain":
            target_calories = tdee + 300
        else:
            target_calories = tdee

        bmi = weight / ((height / 100) ** 2)

        return {
            "bmr": round(bmr),
            "tdee": round(tdee),
            "target_calories": round(target_calories),
            "bmi": round(bmi, 1),
            "bmi_category": self._get_bmi_category(bmi),
            "macros": {
                "protein_g": round(weight * 0.8),  # 0.8g per kg body weight
                "carbs_g": round(target_calories * 0.45 / 4),  # 45% of calories
                "fat_g": round(target_calories * 0.30 / 9),  # 30% of calories
                "fiber_g": 28 if gender == "male" else 25
            },
            "water_ml": round(weight * 35),  # 35ml per kg
            "user_profile": user_profile
        }

    def _get_bmi_category(self, bmi: float) -> str:
        if bmi < 18.5:
            return "Underweight"
        elif bmi < 25:
            return "Normal weight"
        elif bmi < 30:
            return "Overweight"
        else:
            return "Obese"
