"""
Diet Recommendation Agent
Generates personalized meal plans based on user profile, preferences, and health goals
"""

import json
import logging
from typing import Dict, List, Optional, Any
from watsonx_client import get_granite_client

logger = logging.getLogger(__name__)


MEAL_TEMPLATES = {
    "weight_loss": {
        "breakfast": [
            "Greek yogurt with berries and chia seeds (280 cal)",
            "Egg white omelette with spinach and mushrooms (220 cal)",
            "Oatmeal with apple and cinnamon (280 cal)",
            "Avocado toast on whole grain with poached egg (310 cal)"
        ],
        "lunch": [
            "Grilled chicken salad with mixed greens and vinaigrette (350 cal)",
            "Lentil vegetable soup with whole grain roll (320 cal)",
            "Tuna wrap with lettuce, tomato, cucumber (340 cal)",
            "Quinoa bowl with roasted vegetables and chickpeas (380 cal)"
        ],
        "dinner": [
            "Baked salmon with steamed broccoli and cauliflower (380 cal)",
            "Turkey meatballs with zucchini noodles and marinara (360 cal)",
            "Stir-fried tofu with mixed vegetables and brown rice (400 cal)",
            "Grilled white fish with asparagus and sweet potato (370 cal)"
        ],
        "snacks": [
            "Apple slices with 1 tbsp almond butter (160 cal)",
            "Handful of almonds and 1 orange (200 cal)",
            "Hummus with carrot and cucumber sticks (150 cal)",
            "Low-fat cottage cheese with pineapple (160 cal)"
        ]
    },
    "muscle_gain": {
        "breakfast": [
            "Protein smoothie: banana, protein powder, oats, milk (480 cal)",
            "4 scrambled eggs with whole grain toast and avocado (520 cal)",
            "Greek yogurt parfait with granola, nuts, and honey (450 cal)",
            "Oatmeal with whey protein, peanut butter, banana (500 cal)"
        ],
        "lunch": [
            "Chicken breast with brown rice and roasted vegetables (550 cal)",
            "Beef stir-fry with quinoa and stir-fried vegetables (580 cal)",
            "Tuna salad sandwich with whole grain bread and avocado (520 cal)",
            "Lentil and rice bowl with grilled chicken (560 cal)"
        ],
        "dinner": [
            "Grilled salmon with sweet potato and green beans (600 cal)",
            "Beef steak with roasted potatoes and salad (650 cal)",
            "Chicken pasta with pesto and cherry tomatoes (580 cal)",
            "Pork loin with wild rice and mixed vegetables (620 cal)"
        ],
        "snacks": [
            "Protein bar and banana (280 cal)",
            "Cottage cheese with nuts and honey (250 cal)",
            "Peanut butter and banana sandwich (350 cal)",
            "Hard-boiled eggs with whole grain crackers (220 cal)"
        ]
    },
    "diabetes_friendly": {
        "breakfast": [
            "Steel-cut oats with cinnamon, walnuts, and berries (300 cal)",
            "Veggie omelette with whole grain toast (280 cal)",
            "Chia pudding with almond milk and berries (250 cal)",
            "Greek yogurt (plain) with flaxseeds and apple (270 cal)"
        ],
        "lunch": [
            "Grilled chicken salad with olive oil dressing (350 cal)",
            "Lentil soup with whole grain bread (340 cal)",
            "Turkey and vegetable stuffed bell pepper (320 cal)",
            "Quinoa tabbouleh with grilled fish (360 cal)"
        ],
        "dinner": [
            "Baked salmon with roasted Brussels sprouts and quinoa (400 cal)",
            "Chicken stir-fry with non-starchy vegetables (350 cal)",
            "Tofu and vegetable curry with cauliflower rice (330 cal)",
            "Grilled tilapia with steamed greens and barley (370 cal)"
        ],
        "snacks": [
            "Small handful of nuts (mixed) (160 cal)",
            "Celery sticks with almond butter (120 cal)",
            "Cheese slice with cucumber (110 cal)",
            "Plain Greek yogurt with cinnamon (90 cal)"
        ]
    },
    "heart_healthy": {
        "breakfast": [
            "Oatmeal with ground flaxseed, blueberries, walnuts (350 cal)",
            "Whole grain toast with avocado and smoked salmon (380 cal)",
            "Smoothie: spinach, banana, flaxseed, berries (280 cal)",
            "Poached eggs on whole grain with tomato (300 cal)"
        ],
        "lunch": [
            "Mediterranean salad with olive oil, feta, olives (380 cal)",
            "Lentil vegetable soup (no added salt) (280 cal)",
            "Grilled sardines with whole grain bread and salad (420 cal)",
            "Bean and vegetable stew with barley (360 cal)"
        ],
        "dinner": [
            "Grilled salmon with asparagus and wild rice (480 cal)",
            "Chicken breast with steamed broccoli and quinoa (420 cal)",
            "Vegetable and bean chili with whole grain cornbread (440 cal)",
            "Baked trout with roasted vegetables and farro (460 cal)"
        ],
        "snacks": [
            "Walnuts and dried cranberries (200 cal)",
            "Apple slices with almond butter (170 cal)",
            "Hummus with vegetable sticks (140 cal)",
            "Fresh fruit salad (100 cal)"
        ]
    },
    "vegetarian": {
        "breakfast": [
            "Tofu scramble with vegetables and whole grain toast (320 cal)",
            "Smoothie bowl with granola, fruits, nuts, seeds (380 cal)",
            "Overnight oats with chia, almond milk, berries (340 cal)",
            "Avocado toast with sliced tomatoes and hemp seeds (310 cal)"
        ],
        "lunch": [
            "Chickpea and vegetable curry with brown rice (450 cal)",
            "Black bean tacos with avocado and salsa (420 cal)",
            "Lentil and vegetable soup with whole grain roll (340 cal)",
            "Caprese salad with whole grain bread (380 cal)"
        ],
        "dinner": [
            "Vegetable stir-fry with tofu and noodles (420 cal)",
            "Mushroom and lentil shepherd's pie (460 cal)",
            "Eggplant parmesan with whole grain pasta (480 cal)",
            "Spinach and ricotta stuffed portobello mushrooms (380 cal)"
        ],
        "snacks": [
            "Trail mix with nuts, seeds, dried fruit (220 cal)",
            "Hummus with pita chips and vegetables (200 cal)",
            "Fresh fruit and cheese (150 cal)",
            "Roasted chickpeas (170 cal)"
        ]
    }
}

CULTURAL_ADAPTATIONS = {
    "indian": {
        "staples": ["dal", "rice", "roti", "sabzi", "curry"],
        "healthy_swaps": {
            "white rice": "brown rice or millets",
            "refined flour roti": "whole wheat roti",
            "heavy cream curries": "yogurt-based lighter curries",
            "deep fried snacks": "baked or air-fried alternatives"
        },
        "superfoods": ["turmeric", "ginger", "fenugreek", "amla", "moong dal"]
    },
    "mediterranean": {
        "staples": ["olive oil", "fish", "legumes", "whole grains", "vegetables"],
        "principles": ["Eat fish twice weekly", "Use olive oil as primary fat", "Abundant vegetables and fruits"],
        "superfoods": ["olive oil", "sardines", "tomatoes", "garlic", "herbs"]
    },
    "asian": {
        "staples": ["rice", "noodles", "tofu", "fish", "vegetables"],
        "healthy_practices": ["Steaming over frying", "Portion control with small bowls", "Green tea"],
        "superfoods": ["green tea", "seaweed", "miso", "edamame", "shiitake mushrooms"]
    },
    "american": {
        "staples": ["grains", "protein", "dairy", "vegetables"],
        "healthy_swaps": {
            "fast food burgers": "homemade lean meat burgers with vegetables",
            "soda": "water or unsweetened beverages",
            "white bread": "whole grain alternatives"
        },
        "superfoods": ["blueberries", "sweet potatoes", "quinoa", "salmon", "kale"]
    }
}


class DietRecommendationAgent:
    """
    Agent 2: Diet Recommendation Agent
    Creates personalized meal plans based on comprehensive user profiles
    """

    def __init__(self):
        self.ai_client = get_granite_client()
        self.meal_templates = MEAL_TEMPLATES
        self.cultural_adaptations = CULTURAL_ADAPTATIONS
        self.agent_name = "Diet Recommendation Agent"
        logger.info(f"✅ {self.agent_name} initialized")

    def create_meal_plan(self, user_profile: Dict) -> Dict[str, Any]:
        """
        Generate a comprehensive personalized meal plan
        """
        # Determine diet type based on profile
        diet_type = self._determine_diet_type(user_profile)

        # Get base template
        template = self.meal_templates.get(diet_type, self.meal_templates["weight_loss"])

        # Build AI-enhanced personalized plan
        personalized_plan = self._generate_ai_meal_plan(user_profile, diet_type, template)

        # Calculate nutrition targets
        from agents.nutrition_knowledge_agent import NutritionKnowledgeAgent
        nutrition_agent = NutritionKnowledgeAgent()
        daily_requirements = nutrition_agent.calculate_daily_requirements(user_profile)

        return {
            "plan_id": f"plan_{user_profile.get('name', 'user')}_{diet_type}",
            "user_name": user_profile.get("name", "User"),
            "diet_type": diet_type,
            "duration": "7 days",
            "daily_calorie_target": daily_requirements["target_calories"],
            "macros_target": daily_requirements["macros"],
            "bmi": daily_requirements["bmi"],
            "bmi_category": daily_requirements["bmi_category"],
            "weekly_plan": self._build_weekly_plan(template, user_profile),
            "ai_personalization": personalized_plan,
            "shopping_list": self._generate_shopping_list(diet_type),
            "meal_prep_tips": self._get_meal_prep_tips(diet_type),
            "cultural_adaptations": self._get_cultural_tips(user_profile.get("cuisine", "")),
            "generated_by": "IBM Granite AI - Diet Recommendation Agent"
        }

    def _determine_diet_type(self, user_profile: Dict) -> str:
        """Determine the appropriate diet type from user profile"""
        goal = user_profile.get("goal", "maintain").lower()
        conditions = [c.lower() for c in user_profile.get("health_conditions", [])]
        dietary_pref = user_profile.get("dietary_preference", "").lower()

        if "diabetes" in conditions:
            return "diabetes_friendly"
        elif "heart" in conditions or "cardiovascular" in conditions:
            return "heart_healthy"
        elif "vegetarian" in dietary_pref or "vegan" in dietary_pref:
            return "vegetarian"
        elif "lose" in goal or "weight loss" in goal:
            return "weight_loss"
        elif "gain" in goal or "muscle" in goal or "bulk" in goal:
            return "muscle_gain"
        else:
            return "weight_loss"  # Default to balanced

    def _generate_ai_meal_plan(self, user_profile: Dict, diet_type: str, template: Dict) -> str:
        """Use Granite AI to personalize the meal plan"""
        allergies = user_profile.get("allergies", [])
        conditions = user_profile.get("health_conditions", [])
        age = user_profile.get("age", 30)
        gender = user_profile.get("gender", "")
        cuisine = user_profile.get("cuisine", "")
        fitness_goal = user_profile.get("goal", "maintain health")

        system_prompt = """You are an expert registered dietitian and nutritionist powered by IBM Granite AI.
        Create detailed, medically sound, and culturally sensitive meal plans.
        Always consider allergies as absolute restrictions."""

        user_prompt = f"""Create a personalized 7-day meal plan with the following profile:
        
- Age: {age}, Gender: {gender}
- Health Goal: {fitness_goal}
- Health Conditions: {', '.join(conditions) if conditions else 'None'}
- Food Allergies: {', '.join(allergies) if allergies else 'None'}
- Cultural/Cuisine Preference: {cuisine if cuisine else 'No preference'}
- Diet Type: {diet_type}

Please provide:
1. Key dietary principles for this person
2. 3 specific meal ideas for each day of the week
3. Important foods to include and avoid
4. Timing recommendations (when to eat each meal)
5. Hydration and supplement recommendations
6. Weekly nutrition targets summary

Make the plan practical, delicious, and sustainable."""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=2048)

    def _build_weekly_plan(self, template: Dict, user_profile: Dict) -> Dict[str, Any]:
        """Build a structured 7-day meal plan"""
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        weekly = {}
        allergies = [a.lower() for a in user_profile.get("allergies", [])]

        for i, day in enumerate(days):
            idx = i % len(template["breakfast"])

            # Filter meals based on allergies
            breakfast = template["breakfast"][idx]
            lunch = template["lunch"][idx]
            dinner = template["dinner"][idx]
            snacks = template["snacks"][idx]

            # Simple allergy filter
            for allergen in allergies:
                if allergen in breakfast.lower():
                    breakfast = template["breakfast"][(idx + 1) % len(template["breakfast"])]
                if allergen in lunch.lower():
                    lunch = template["lunch"][(idx + 1) % len(template["lunch"])]
                if allergen in dinner.lower():
                    dinner = template["dinner"][(idx + 1) % len(template["dinner"])]

            weekly[day] = {
                "breakfast": breakfast,
                "morning_snack": "1 piece of fruit or small handful of nuts",
                "lunch": lunch,
                "afternoon_snack": snacks,
                "dinner": dinner,
                "water_reminder": "Drink 8-10 glasses of water throughout the day"
            }

        return weekly

    def _generate_shopping_list(self, diet_type: str) -> Dict[str, List[str]]:
        """Generate a weekly shopping list"""
        shopping_lists = {
            "weight_loss": {
                "proteins": ["Chicken breast (1kg)", "Salmon fillets (500g)", "Greek yogurt (2 large tubs)", "Eggs (12)", "Lentils (500g)"],
                "vegetables": ["Spinach (2 bags)", "Broccoli (2 heads)", "Mixed salad greens", "Cherry tomatoes", "Cucumber", "Bell peppers"],
                "fruits": ["Apples (6)", "Berries (2 packs)", "Oranges (4)", "Bananas (6)"],
                "grains": ["Oatmeal (500g)", "Quinoa (500g)", "Whole grain bread (1 loaf)", "Brown rice (500g)"],
                "healthy_fats": ["Avocados (3)", "Almonds (200g)", "Olive oil (1 bottle)", "Chia seeds (200g)"]
            },
            "diabetes_friendly": {
                "proteins": ["Chicken breast (1kg)", "Salmon (500g)", "Eggs (12)", "Tofu (400g)", "Greek yogurt plain (2 tubs)"],
                "vegetables": ["Spinach (2 bags)", "Broccoli (2 heads)", "Asparagus", "Brussels sprouts", "Cauliflower"],
                "fruits": ["Berries (2 packs)", "Apples (4)", "Pears (4)"],
                "grains": ["Steel-cut oats (500g)", "Quinoa (500g)", "Whole grain bread", "Barley (300g)"],
                "healthy_fats": ["Almonds (200g)", "Walnuts (200g)", "Olive oil", "Avocados (3)"]
            },
            "heart_healthy": {
                "proteins": ["Salmon (600g)", "Sardines (3 cans)", "Chicken breast (500g)", "Lentils (500g)", "Walnuts (300g)"],
                "vegetables": ["Spinach (2 bags)", "Kale (1 bag)", "Tomatoes", "Garlic", "Onions", "Mixed vegetables"],
                "fruits": ["Blueberries (2 packs)", "Pomegranate", "Oranges (4)", "Apples (6)"],
                "grains": ["Oatmeal (500g)", "Whole grain bread", "Brown rice (500g)", "Farro (300g)"],
                "healthy_fats": ["Olive oil (1 bottle)", "Avocados (3)", "Flaxseeds (200g)", "Almonds (200g)"]
            }
        }

        return shopping_lists.get(diet_type, shopping_lists["weight_loss"])

    def _get_meal_prep_tips(self, diet_type: str) -> List[str]:
        """Get meal prep tips for efficiency"""
        tips = [
            "Batch cook grains (rice, quinoa) for the week on Sunday",
            "Pre-wash and chop vegetables to save time during the week",
            "Cook proteins in bulk and portion into containers",
            "Prepare healthy snack portions in advance to avoid unhealthy choices",
            "Use a slow cooker for soups and stews",
            "Freeze individual meal portions for quick dinners",
            "Keep healthy emergency snacks (nuts, fruits) accessible",
            "Track your meals daily to stay on target"
        ]

        if diet_type == "diabetes_friendly":
            tips.extend([
                "Measure portions consistently to manage carbohydrate intake",
                "Pair carbohydrates with protein and fiber to stabilize blood sugar"
            ])
        elif diet_type == "heart_healthy":
            tips.extend([
                "Cook with herbs and spices instead of salt for flavoring",
                "Use cooking methods that preserve nutrients: steaming, grilling, baking"
            ])

        return tips

    def _get_cultural_tips(self, cuisine: str) -> Optional[Dict]:
        """Get cultural adaptation tips"""
        if not cuisine:
            return None
        cuisine_lower = cuisine.lower()
        for key in self.cultural_adaptations:
            if key in cuisine_lower or cuisine_lower in key:
                return self.cultural_adaptations[key]
        return None

    def get_quick_meal_suggestions(self, meal_type: str, goal: str, available_ingredients: List[str]) -> str:
        """Get quick meal suggestions based on available ingredients"""
        ingredients_str = ", ".join(available_ingredients[:10])

        system_prompt = "You are a creative nutritionist who creates healthy meals from available ingredients."
        user_prompt = f"""Create 3 healthy {meal_type} ideas using these ingredients: {ingredients_str}
        
Goal: {goal}

For each meal provide:
- Meal name
- Ingredients needed (from the list)
- Simple preparation instructions (3-4 steps)
- Nutritional highlights
- Prep time"""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=1024)

    def adjust_plan_for_preference(self, existing_plan: str, feedback: str) -> str:
        """Adjust meal plan based on user feedback"""
        system_prompt = "You are a helpful dietitian who adapts meal plans based on user preferences and feedback."
        user_prompt = f"""The user has the following feedback about their meal plan:
"{feedback}"

Please suggest specific adjustments to their meal plan that:
1. Address their concerns/preferences
2. Maintain nutritional balance
3. Keep them on track with their health goals
4. Provide 3-5 specific modified meal ideas"""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=1024)
