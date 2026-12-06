"""
Health Advisory Agent
Provides preventive health suggestions and chronic disease management guidance
"""

import logging
from typing import Dict, List, Any, Optional
from watsonx_client import get_granite_client

logger = logging.getLogger(__name__)


HEALTH_CONDITIONS_GUIDE = {
    "type2_diabetes": {
        "overview": "Type 2 Diabetes requires careful blood sugar management through diet",
        "dietary_principles": [
            "Limit refined carbohydrates and sugars",
            "Choose low glycemic index foods (GI < 55)",
            "Eat consistent meal sizes and timing",
            "Include fiber-rich foods to slow glucose absorption",
            "Monitor total carbohydrate intake per meal (45-60g)"
        ],
        "target_nutrients": {
            "carbs_per_meal_g": "45-60",
            "fiber_daily_g": "25-35",
            "sodium_mg": "< 2300",
            "saturated_fat_percent": "< 10%"
        },
        "foods_to_emphasize": [
            "Non-starchy vegetables (spinach, broccoli, peppers)",
            "Whole grains (oats, quinoa, barley)",
            "Lean proteins (chicken, fish, legumes)",
            "Healthy fats (avocado, nuts, olive oil)",
            "Berries and low-sugar fruits"
        ],
        "foods_to_limit": [
            "White bread, white rice, pasta",
            "Sugary beverages and juices",
            "Processed snacks and desserts",
            "High-fat dairy products",
            "Tropical fruits in large quantities"
        ],
        "lifestyle_tips": [
            "Exercise 150+ minutes per week (improves insulin sensitivity)",
            "Monitor blood glucose before and after meals",
            "Eat at regular intervals (every 3-4 hours)",
            "Stay well-hydrated (water, herbal teas)",
            "Work with a diabetes educator and dietitian"
        ],
        "risk_reduction": "Following this dietary plan can reduce HbA1c by 1-2%"
    },
    "cardiovascular_disease": {
        "overview": "Heart disease management focuses on reducing arterial plaque and blood pressure",
        "dietary_principles": [
            "Follow the DASH or Mediterranean diet patterns",
            "Reduce sodium to < 1500-2300mg per day",
            "Choose heart-healthy fats (omega-3, monounsaturated)",
            "Increase potassium-rich foods to lower blood pressure",
            "Avoid trans fats completely"
        ],
        "target_nutrients": {
            "sodium_mg": "< 1500",
            "saturated_fat_percent": "< 7%",
            "fiber_daily_g": "25-30",
            "omega3_mg": "> 1000"
        },
        "foods_to_emphasize": [
            "Fatty fish (salmon, sardines, mackerel) - 2x/week",
            "Berries and colorful fruits",
            "Leafy greens and vegetables",
            "Whole grains and oats",
            "Nuts (walnuts, almonds) and seeds",
            "Olive oil as primary cooking fat"
        ],
        "foods_to_limit": [
            "Red meat and processed meats",
            "Full-fat dairy products",
            "Fried and fast foods",
            "High-sodium packaged foods",
            "Baked goods with saturated/trans fats"
        ],
        "lifestyle_tips": [
            "Maintain healthy weight (BMI 18.5-24.9)",
            "Exercise moderately 30 minutes most days",
            "Quit smoking and limit alcohol",
            "Manage stress through meditation or yoga",
            "Monitor blood pressure regularly"
        ],
        "risk_reduction": "Mediterranean diet reduces cardiovascular risk by 30%"
    },
    "hypertension": {
        "overview": "High blood pressure (>130/80 mmHg) requires dietary and lifestyle intervention",
        "dietary_principles": [
            "Follow DASH Diet (Dietary Approaches to Stop Hypertension)",
            "Reduce sodium dramatically (< 2300mg, ideally < 1500mg)",
            "Increase potassium, magnesium, and calcium intake",
            "Limit alcohol consumption",
            "Eat plenty of fruits, vegetables, and whole grains"
        ],
        "target_nutrients": {
            "sodium_mg": "< 2300 (ideal: < 1500)",
            "potassium_mg": "3500-4700",
            "magnesium_mg": "400-420 (men), 310-320 (women)",
            "calcium_mg": "1000-1200"
        },
        "foods_to_emphasize": [
            "Bananas, oranges, avocados (potassium-rich)",
            "Low-fat dairy (calcium source)",
            "Leafy greens (magnesium and potassium)",
            "Oats and whole grains",
            "Beets (natural nitrates lower BP)",
            "Garlic and herbs for flavoring"
        ],
        "foods_to_limit": [
            "Canned soups and processed foods",
            "Deli meats and cured meats",
            "Salt and soy sauce",
            "Full-fat cheese",
            "Alcohol and caffeine"
        ],
        "lifestyle_tips": [
            "DASH diet can lower systolic BP by 8-14 mmHg",
            "Lose weight if overweight (each kg lost = ~1 mmHg reduction)",
            "Exercise 30-40 minutes daily",
            "Stress management techniques",
            "Monitor blood pressure daily"
        ],
        "risk_reduction": "DASH diet lowers systolic blood pressure by up to 11 mmHg"
    },
    "obesity": {
        "overview": "Obesity management requires sustainable caloric deficit and behavioral changes",
        "dietary_principles": [
            "Create a moderate caloric deficit (500-750 kcal/day)",
            "Increase protein intake to preserve muscle mass",
            "High fiber diet for satiety",
            "Mindful eating practices",
            "Avoid liquid calories"
        ],
        "target_nutrients": {
            "calorie_deficit": "500-750 kcal/day",
            "protein_g_per_kg": "1.2-1.6",
            "fiber_daily_g": "25-35",
            "water_ml": "> 2500"
        },
        "foods_to_emphasize": [
            "High-volume, low-calorie vegetables",
            "Lean proteins (fish, chicken, legumes)",
            "Whole grains with high fiber",
            "Water-rich fruits (berries, citrus)",
            "Nuts and seeds in controlled portions"
        ],
        "foods_to_limit": [
            "Ultra-processed foods",
            "Sugar-sweetened beverages",
            "High-calorie dense snacks",
            "Fast food and restaurant meals",
            "Refined carbohydrates and sweets"
        ],
        "lifestyle_tips": [
            "Track calories using a food diary app",
            "Eat slowly and mindfully",
            "Plan meals in advance",
            "Exercise 150-300 minutes per week",
            "Get adequate sleep (7-9 hours)"
        ],
        "risk_reduction": "5-10% weight loss improves metabolic markers significantly"
    },
    "anemia": {
        "overview": "Iron deficiency anemia requires increased iron intake and absorption optimization",
        "dietary_principles": [
            "Increase heme iron (animal sources) or non-heme iron (plant sources)",
            "Pair iron-rich foods with vitamin C to enhance absorption",
            "Avoid iron absorption inhibitors (tea, coffee) with iron-rich meals",
            "Ensure adequate B12 and folate intake",
            "Consider iron-fortified foods"
        ],
        "target_nutrients": {
            "iron_mg_men": "8",
            "iron_mg_women": "18 (27 during pregnancy)",
            "vitamin_c_mg": "75-90",
            "folate_mcg": "400",
            "b12_mcg": "2.4"
        },
        "foods_to_emphasize": [
            "Red meat and organ meats (heme iron)",
            "Shellfish (oysters, clams)",
            "Spinach, kale, and dark leafy greens",
            "Lentils, beans, and fortified cereals",
            "Pumpkin seeds and quinoa",
            "Citrus fruits and bell peppers (vitamin C)"
        ],
        "foods_to_limit": [
            "Tea and coffee (especially with meals)",
            "Excess calcium with iron-rich meals",
            "Phytic acid-rich foods without preparation"
        ],
        "lifestyle_tips": [
            "Cook in cast-iron cookware to increase iron content",
            "Soak and sprout legumes to reduce phytic acid",
            "Get regular blood tests to monitor iron levels",
            "Consider supplementation if dietary intake is insufficient"
        ],
        "risk_reduction": "Dietary intervention can resolve mild anemia in 3-6 months"
    },
    "osteoporosis": {
        "overview": "Bone density preservation requires adequate calcium, vitamin D, and protein",
        "dietary_principles": [
            "Ensure adequate calcium intake (1000-1200mg/day)",
            "Optimize vitamin D for calcium absorption",
            "Include protein for bone matrix formation",
            "Limit bone-depleting factors (alcohol, excess caffeine)",
            "Include vitamin K2 for bone metabolism"
        ],
        "target_nutrients": {
            "calcium_mg": "1000-1200",
            "vitamin_d_iu": "600-800 (up to 2000 IU)",
            "protein_g_per_kg": "1.0-1.2",
            "vitamin_k2_mcg": "90-120"
        },
        "foods_to_emphasize": [
            "Dairy products (milk, yogurt, cheese)",
            "Fortified plant milks",
            "Canned fish with bones (sardines, salmon)",
            "Leafy greens (kale, bok choy, broccoli)",
            "Tofu made with calcium sulfate",
            "Almonds and sesame seeds"
        ],
        "foods_to_limit": [
            "Excessive caffeine (> 4 cups coffee/day)",
            "High-sodium foods (increases calcium loss)",
            "Alcohol (> 2 drinks/day)",
            "Cola drinks (phosphoric acid)"
        ],
        "lifestyle_tips": [
            "Weight-bearing exercise strengthens bones",
            "Get sun exposure for vitamin D synthesis",
            "Avoid smoking",
            "Consider calcium and vitamin D supplements",
            "Regular bone density screening after 50"
        ],
        "risk_reduction": "Adequate calcium and vitamin D reduce fracture risk by 30-40%"
    }
}

PREVENTIVE_HEALTH_STRATEGIES = {
    "general_wellness": [
        "Eat a variety of colorful fruits and vegetables (5+ servings/day)",
        "Choose whole grains over refined carbohydrates",
        "Include lean protein with every meal",
        "Stay hydrated with 8-10 glasses of water daily",
        "Limit processed foods, added sugars, and unhealthy fats",
        "Practice portion control and mindful eating",
        "Exercise regularly (150+ minutes moderate activity/week)",
        "Get 7-9 hours of quality sleep nightly",
        "Manage stress through healthy coping strategies",
        "Have regular health check-ups and screenings"
    ],
    "cancer_prevention": [
        "Eat 7-10 servings of fruits and vegetables daily",
        "Choose cruciferous vegetables (broccoli, cauliflower, Brussels sprouts)",
        "Include antioxidant-rich berries and colorful produce",
        "Limit red and processed meat consumption",
        "Maintain healthy weight",
        "Limit alcohol consumption",
        "Include fiber-rich foods to protect against colorectal cancer"
    ],
    "cognitive_health": [
        "Follow Mediterranean-MIND diet pattern",
        "Include omega-3 fatty acids (fatty fish, walnuts, flaxseeds)",
        "Eat berries and leafy greens for brain-protective antioxidants",
        "Limit saturated fat and refined sugars",
        "Stay physically and mentally active",
        "Maintain healthy blood pressure and blood sugar",
        "Get adequate sleep for brain waste clearance"
    ],
    "gut_health": [
        "Consume 25-35g fiber daily from diverse sources",
        "Include probiotic foods (yogurt, kefir, kimchi, sauerkraut)",
        "Eat prebiotic foods (garlic, onions, asparagus, oats)",
        "Limit antibiotics and NSAIDs when possible",
        "Stay hydrated for healthy digestion",
        "Manage stress (gut-brain connection)",
        "Avoid artificial sweeteners in excess"
    ]
}


class HealthAdvisoryAgent:
    """
    Agent 3: Health Advisory Agent
    Provides preventive health suggestions and chronic disease management guidance
    """

    def __init__(self):
        self.ai_client = get_granite_client()
        self.conditions_guide = HEALTH_CONDITIONS_GUIDE
        self.preventive_strategies = PREVENTIVE_HEALTH_STRATEGIES
        self.agent_name = "Health Advisory Agent"
        logger.info(f"✅ {self.agent_name} initialized")

    def get_health_advisory(self, user_profile: Dict) -> Dict[str, Any]:
        """
        Generate comprehensive health advisory for user profile
        """
        conditions = user_profile.get("health_conditions", [])
        age = user_profile.get("age", 30)
        gender = user_profile.get("gender", "")
        bmi = user_profile.get("bmi", None)

        advisory = {
            "user_name": user_profile.get("name", "User"),
            "age": age,
            "risk_assessment": self._assess_health_risks(user_profile),
            "condition_specific_advice": {},
            "preventive_strategies": [],
            "ai_advisory": "",
            "lifestyle_recommendations": [],
            "follow_up_schedule": self._get_followup_schedule(age, conditions),
            "generated_by": "IBM Granite AI - Health Advisory Agent"
        }

        # Condition-specific advice
        for condition in conditions:
            cond_lower = condition.lower().replace(" ", "_")
            guide = self._get_condition_guide(cond_lower)
            if guide:
                advisory["condition_specific_advice"][condition] = guide

        # Preventive strategies
        advisory["preventive_strategies"] = self._get_preventive_strategies(user_profile)

        # AI-generated personalized advisory
        advisory["ai_advisory"] = self._generate_ai_advisory(user_profile)

        # Lifestyle recommendations
        advisory["lifestyle_recommendations"] = self._get_lifestyle_recommendations(user_profile)

        return advisory

    def _assess_health_risks(self, user_profile: Dict) -> Dict[str, Any]:
        """Assess health risks based on user profile"""
        risks = {}
        conditions = [c.lower() for c in user_profile.get("health_conditions", [])]
        age = user_profile.get("age", 30)
        bmi = user_profile.get("bmi", 22)

        # BMI-based risk
        if bmi and bmi >= 30:
            risks["obesity"] = {
                "level": "High",
                "note": "BMI indicates obesity - increased risk for diabetes, heart disease, joint problems"
            }
        elif bmi and bmi >= 25:
            risks["overweight"] = {
                "level": "Moderate",
                "note": "Overweight status increases risk for metabolic conditions"
            }

        # Age-based risk
        if age >= 60:
            risks["age_related"] = {
                "level": "Moderate",
                "note": "Age-related risks: osteoporosis, cardiovascular disease, cognitive decline"
            }

        # Condition-based risks
        if "diabetes" in " ".join(conditions):
            risks["diabetes_complications"] = {
                "level": "High",
                "note": "Requires strict dietary management and regular monitoring"
            }

        if not risks:
            risks["general"] = {
                "level": "Low",
                "note": "Current profile shows low health risk. Maintain preventive habits."
            }

        return risks

    def _get_condition_guide(self, condition: str) -> Optional[Dict]:
        """Get condition-specific dietary guide"""
        for key in self.conditions_guide:
            if key in condition or condition in key:
                return self.conditions_guide[key]

        # Partial match
        condition_map = {
            "diabetes": "type2_diabetes",
            "type 2": "type2_diabetes",
            "heart": "cardiovascular_disease",
            "cardiac": "cardiovascular_disease",
            "blood pressure": "hypertension",
            "hypertension": "hypertension",
            "obese": "obesity",
            "overweight": "obesity",
            "iron": "anemia",
            "bone": "osteoporosis"
        }

        for key, guide_key in condition_map.items():
            if key in condition:
                return self.conditions_guide.get(guide_key)

        return None

    def _get_preventive_strategies(self, user_profile: Dict) -> List[str]:
        """Get relevant preventive health strategies"""
        strategies = list(self.preventive_strategies["general_wellness"])

        conditions = [c.lower() for c in user_profile.get("health_conditions", [])]
        age = user_profile.get("age", 30)

        if age >= 50:
            strategies.extend(self.preventive_strategies["cancer_prevention"][:3])

        if "brain" in " ".join(conditions) or age >= 60:
            strategies.extend(self.preventive_strategies["cognitive_health"][:3])

        return strategies[:12]  # Return top 12 strategies

    def _generate_ai_advisory(self, user_profile: Dict) -> str:
        """Generate AI-powered personalized health advisory"""
        conditions = user_profile.get("health_conditions", [])
        age = user_profile.get("age", 30)
        gender = user_profile.get("gender", "")
        bmi = user_profile.get("bmi", None)
        fitness_goal = user_profile.get("goal", "")
        medications = user_profile.get("medications", [])

        system_prompt = """You are a preventive health specialist and registered dietitian powered by IBM Granite AI.
        Provide evidence-based, personalized health advisory. Always emphasize that your advice complements 
        but does not replace professional medical care."""

        user_prompt = f"""Provide a comprehensive health advisory for:

Patient Profile:
- Age: {age}, Gender: {gender}
- BMI: {bmi if bmi else 'Not provided'}
- Health Conditions: {', '.join(conditions) if conditions else 'None reported'}
- Current Medications: {', '.join(medications) if medications else 'None reported'}
- Health Goal: {fitness_goal if fitness_goal else 'General wellness'}

Please provide:
1. Overall health assessment and priority areas
2. Top 5 dietary interventions for their specific conditions
3. Foods with therapeutic properties for their conditions
4. Specific nutrient targets and monitoring recommendations
5. Lifestyle modifications for disease prevention/management
6. When to seek immediate medical attention
7. 30-day action plan with achievable milestones

Important: Always recommend consulting healthcare providers for medical decisions."""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=2048)

    def _get_lifestyle_recommendations(self, user_profile: Dict) -> List[Dict[str, str]]:
        """Get specific lifestyle recommendations"""
        recommendations = [
            {
                "category": "Physical Activity",
                "recommendation": "150-300 minutes of moderate aerobic exercise per week",
                "examples": "Walking, swimming, cycling, dancing",
                "benefit": "Improves cardiovascular health, blood sugar, weight management"
            },
            {
                "category": "Sleep Hygiene",
                "recommendation": "7-9 hours of quality sleep nightly",
                "examples": "Consistent sleep schedule, dark cool room, limit screens",
                "benefit": "Regulates hormones, reduces inflammation, improves cognition"
            },
            {
                "category": "Stress Management",
                "recommendation": "Daily stress reduction practices",
                "examples": "Meditation, yoga, deep breathing, nature walks",
                "benefit": "Lowers cortisol, improves gut health, reduces blood pressure"
            },
            {
                "category": "Hydration",
                "recommendation": "8-10 glasses (2-2.5L) of water daily",
                "examples": "Water, herbal teas, water-rich foods",
                "benefit": "Supports metabolism, kidney function, energy levels"
            },
            {
                "category": "Social Health",
                "recommendation": "Maintain strong social connections",
                "examples": "Family meals, group exercise, community groups",
                "benefit": "Reduces risk of depression, improves adherence to healthy habits"
            }
        ]

        conditions = [c.lower() for c in user_profile.get("health_conditions", [])]

        if "diabetes" in " ".join(conditions):
            recommendations.append({
                "category": "Blood Sugar Monitoring",
                "recommendation": "Monitor blood glucose as directed by your doctor",
                "examples": "Before meals, 2 hours after meals, before exercise",
                "benefit": "Essential for optimal diabetes management"
            })

        if "heart" in " ".join(conditions) or "cardiovascular" in " ".join(conditions):
            recommendations.append({
                "category": "Cardiac Monitoring",
                "recommendation": "Regular blood pressure and cholesterol checks",
                "examples": "Home BP monitor, regular lab work",
                "benefit": "Early detection of cardiovascular changes"
            })

        return recommendations

    def _get_followup_schedule(self, age: int, conditions: List[str]) -> Dict[str, str]:
        """Get recommended follow-up and screening schedule"""
        schedule = {
            "Annual physical exam": "Yearly",
            "Blood pressure check": "Every 6 months (or monthly if hypertensive)",
            "Dental checkup": "Every 6 months",
            "Eye exam": "Every 1-2 years"
        }

        conditions_lower = [c.lower() for c in conditions]

        if "diabetes" in " ".join(conditions_lower):
            schedule.update({
                "HbA1c test": "Every 3 months",
                "Kidney function test": "Annually",
                "Eye exam (diabetic)": "Annually",
                "Foot examination": "Annually"
            })

        if "heart" in " ".join(conditions_lower):
            schedule.update({
                "Lipid panel": "Every 3-6 months",
                "EKG": "As directed by cardiologist",
                "Cardiology follow-up": "Every 3-6 months"
            })

        if age >= 50:
            schedule["Colorectal cancer screening"] = "Every 1-10 years depending on test type"
            schedule["Bone density scan"] = "Every 2 years (women 65+)"

        if age >= 40:
            schedule["Blood glucose screening"] = "Every 3 years",
            schedule["Cholesterol check"] = "Every 5 years"

        return schedule

    def assess_nutrient_deficiencies(self, food_log: List[Dict]) -> Dict[str, Any]:
        """Analyze food log for potential nutrient deficiencies"""
        # Calculate totals from food log
        totals = {
            "calories": 0, "protein": 0, "carbs": 0, "fat": 0,
            "fiber": 0, "iron": 0, "calcium": 0, "vitamin_c": 0, "vitamin_d": 0
        }

        for entry in food_log:
            for nutrient in totals:
                totals[nutrient] = totals[nutrient] + entry.get(nutrient, 0)

        # Daily recommendations (RDA)
        rda = {
            "calories": 2000, "protein": 50, "carbs": 275, "fat": 78,
            "fiber": 28, "iron": 18, "calcium": 1000, "vitamin_c": 90, "vitamin_d": 600
        }

        deficiencies = {}
        for nutrient, rda_value in rda.items():
            actual = totals.get(nutrient, 0)
            percentage = (actual / rda_value * 100) if rda_value > 0 else 0
            if percentage < 70:
                deficiencies[nutrient] = {
                    "actual": round(actual, 1),
                    "recommended": rda_value,
                    "percentage": round(percentage, 1),
                    "status": "Deficient" if percentage < 50 else "Low"
                }

        # Generate AI recommendations for deficiencies
        if deficiencies:
            deficiency_names = ", ".join(deficiencies.keys())
            system_prompt = "You are a clinical nutritionist analyzing nutrient deficiencies."
            user_prompt = f"""The patient has low levels of: {deficiency_names}
            
Provide:
1. Food sources to address each deficiency
2. Priority order for addressing deficiencies
3. When supplementation might be needed
4. Meal ideas that address multiple deficiencies"""

            ai_recommendations = self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=1024)
        else:
            ai_recommendations = "Excellent! Your nutrient intake appears well-balanced. Keep up the great dietary habits!"

        return {
            "nutrient_totals": totals,
            "deficiencies": deficiencies,
            "ai_recommendations": ai_recommendations,
            "overall_status": "Needs attention" if deficiencies else "Well-balanced"
        }

    def get_supplement_recommendations(self, user_profile: Dict, deficiencies: List[str]) -> str:
        """Get supplement recommendations based on deficiencies"""
        conditions = user_profile.get("health_conditions", [])
        medications = user_profile.get("medications", [])

        system_prompt = """You are a clinical pharmacist and nutritionist. Provide evidence-based supplement 
        recommendations with important safety notes and drug-nutrient interactions."""

        user_prompt = f"""Recommend supplements for:
- Identified deficiencies: {', '.join(deficiencies) if deficiencies else 'General wellness'}
- Health conditions: {', '.join(conditions) if conditions else 'None'}
- Current medications: {', '.join(medications) if medications else 'None reported'}

For each supplement provide:
1. Name and recommended dosage
2. Best time to take it
3. Important interactions or contraindications
4. Expected benefits and timeframe
5. Food alternatives if preferred

Always emphasize consulting a healthcare provider before starting supplements."""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=1024)
