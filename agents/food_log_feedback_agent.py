"""
Food Log & Feedback Agent
Handles meal tracking via text, voice, and image analysis
Provides instant nutritional analysis and feedback
"""

import json
import logging
import re
from datetime import datetime, date
from typing import Dict, List, Optional, Any
from watsonx_client import get_granite_client

logger = logging.getLogger(__name__)


class FoodLogFeedbackAgent:
    """
    Agent 4: Food Log & Feedback Agent
    Processes meal logs (text/image/voice) and provides nutritional analysis
    """

    def __init__(self):
        self.ai_client = get_granite_client()
        self.agent_name = "Food Log & Feedback Agent"
        # In-memory storage (in production, use a database)
        self._food_logs: Dict[str, List[Dict]] = {}
        logger.info(f"✅ {self.agent_name} initialized")

    def log_meal_text(self, user_id: str, meal_description: str,
                      meal_type: str = "unknown", timestamp: Optional[str] = None) -> Dict[str, Any]:
        """
        Log a meal from text description and analyze nutritional content
        """
        if not timestamp:
            timestamp = datetime.now().isoformat()

        # Parse meal using AI
        nutritional_analysis = self._analyze_meal_text(meal_description)

        # Create log entry
        log_entry = {
            "id": f"log_{user_id}_{len(self._get_user_logs(user_id)) + 1}",
            "user_id": user_id,
            "timestamp": timestamp,
            "date": timestamp[:10],
            "meal_type": meal_type,
            "description": meal_description,
            "nutritional_analysis": nutritional_analysis,
            "log_method": "text"
        }

        # Store log
        self._add_log_entry(user_id, log_entry)

        # Generate feedback
        feedback = self._generate_meal_feedback(nutritional_analysis, meal_type)
        log_entry["feedback"] = feedback

        return log_entry

    def log_meal_image(self, user_id: str, image_data: Any,
                       meal_type: str = "unknown") -> Dict[str, Any]:
        """
        Analyze meal from image description (simulated image recognition)
        In production, would use IBM Visual Recognition or similar
        """
        timestamp = datetime.now().isoformat()

        # Simulate image analysis (in production: use vision AI)
        image_analysis = self._analyze_meal_image(image_data)

        log_entry = {
            "id": f"log_{user_id}_{len(self._get_user_logs(user_id)) + 1}",
            "user_id": user_id,
            "timestamp": timestamp,
            "date": timestamp[:10],
            "meal_type": meal_type,
            "description": image_analysis.get("detected_foods", ""),
            "nutritional_analysis": image_analysis.get("nutrition", {}),
            "image_analysis": image_analysis,
            "log_method": "image"
        }

        self._add_log_entry(user_id, log_entry)
        log_entry["feedback"] = self._generate_meal_feedback(image_analysis.get("nutrition", {}), meal_type)

        return log_entry

    def log_meal_voice(self, user_id: str, voice_transcript: str,
                       meal_type: str = "unknown") -> Dict[str, Any]:
        """
        Process voice transcript of meal description
        """
        # Treat voice transcript like text after processing
        processed_text = self._process_voice_transcript(voice_transcript)
        result = self.log_meal_text(user_id, processed_text, meal_type)
        result["log_method"] = "voice"
        result["voice_transcript"] = voice_transcript
        return result

    def _analyze_meal_text(self, meal_description: str) -> Dict[str, Any]:
        """Analyze nutritional content from text description using Granite AI"""
        system_prompt = """You are a nutritional analyst with expertise in food composition.
        Analyze meal descriptions and provide accurate nutritional estimates.
        Always return a JSON response with the specified structure."""

        user_prompt = f"""Analyze the nutritional content of this meal: "{meal_description}"

Return ONLY valid JSON with this structure:
{{
    "identified_foods": ["food1", "food2"],
    "total_calories": <number>,
    "macros": {{
        "protein_g": <number>,
        "carbs_g": <number>,
        "fat_g": <number>,
        "fiber_g": <number>,
        "sugar_g": <number>
    }},
    "micros": {{
        "sodium_mg": <number>,
        "calcium_mg": <number>,
        "iron_mg": <number>,
        "vitamin_c_mg": <number>
    }},
    "health_score": <1-10>,
    "portion_assessment": "appropriate/large/small",
    "processing_level": "whole/minimally processed/processed/ultra-processed"
}}"""

        response = self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=512)

        # Try to extract JSON
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except (json.JSONDecodeError, AttributeError):
            pass

        # Fallback: estimate based on common patterns
        return self._estimate_nutrition_fallback(meal_description)

    def _estimate_nutrition_fallback(self, meal_description: str) -> Dict[str, Any]:
        """Estimate nutrition from meal description using keyword matching"""
        from agents.nutrition_knowledge_agent import FOOD_NUTRITION_DB

        total_nutrition = {
            "calories": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0, "sugar": 0
        }
        identified_foods = []

        meal_lower = meal_description.lower()
        for food, data in FOOD_NUTRITION_DB.items():
            if food in meal_lower:
                identified_foods.append(food)
                total_nutrition["calories"] += data.get("calories", 0)
                total_nutrition["protein"] += data.get("protein", 0)
                total_nutrition["carbs"] += data.get("carbs", 0)
                total_nutrition["fat"] += data.get("fat", 0)
                total_nutrition["fiber"] += data.get("fiber", 0)
                total_nutrition["sugar"] += data.get("sugar", 0)

        if not identified_foods:
            # Default estimate
            total_nutrition = {
                "calories": 400, "protein": 20, "carbs": 45, "fat": 15, "fiber": 5, "sugar": 8
            }

        health_score = self._calculate_health_score(total_nutrition, meal_lower)

        return {
            "identified_foods": identified_foods,
            "total_calories": round(total_nutrition["calories"]),
            "macros": {
                "protein_g": round(total_nutrition["protein"], 1),
                "carbs_g": round(total_nutrition["carbs"], 1),
                "fat_g": round(total_nutrition["fat"], 1),
                "fiber_g": round(total_nutrition["fiber"], 1),
                "sugar_g": round(total_nutrition["sugar"], 1)
            },
            "micros": {
                "sodium_mg": 400,
                "calcium_mg": 150,
                "iron_mg": 2,
                "vitamin_c_mg": 15
            },
            "health_score": health_score,
            "portion_assessment": "appropriate",
            "processing_level": "minimally processed"
        }

    def _calculate_health_score(self, nutrition: Dict, meal_text: str) -> float:
        """Calculate a health score from 1-10 for the meal"""
        score = 5.0

        # Protein bonus
        if nutrition.get("protein", 0) >= 15:
            score += 1.0

        # Fiber bonus
        if nutrition.get("fiber", 0) >= 5:
            score += 1.5

        # Calorie assessment
        calories = nutrition.get("calories", 400)
        if 300 <= calories <= 600:
            score += 1.0
        elif calories > 800:
            score -= 1.5

        # Healthy food keyword detection
        healthy_keywords = ["salad", "vegetables", "fruit", "grilled", "steamed", "baked", "fish", "salmon"]
        unhealthy_keywords = ["fried", "burger", "pizza", "chips", "soda", "candy", "cake", "fast food"]

        for keyword in healthy_keywords:
            if keyword in meal_text:
                score += 0.3

        for keyword in unhealthy_keywords:
            if keyword in meal_text:
                score -= 0.4

        return max(1.0, min(10.0, round(score, 1)))

    def _analyze_meal_image(self, image_data: Any) -> Dict[str, Any]:
        """
        Analyze meal from image - uses AI description if image is base64/text
        In production, integrate with IBM Watson Visual Recognition
        """
        # If image_data is a string description, treat as text
        if isinstance(image_data, str):
            detected_foods = image_data
        else:
            detected_foods = "Mixed meal with vegetables and protein"

        system_prompt = """You are an AI food recognition expert. Analyze the described meal image."""
        user_prompt = f"""Based on the image showing: {detected_foods}
        
Provide nutritional estimates in JSON:
{{
    "detected_foods": "<comma-separated list>",
    "confidence": <0-100>,
    "nutrition": {{
        "total_calories": <number>,
        "protein_g": <number>,
        "carbs_g": <number>,
        "fat_g": <number>,
        "fiber_g": <number>
    }},
    "health_score": <1-10>,
    "portion_size": "small/medium/large"
}}"""

        response = self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=512)

        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except (json.JSONDecodeError, AttributeError):
            pass

        return {
            "detected_foods": str(image_data),
            "confidence": 75,
            "nutrition": {
                "total_calories": 450,
                "protein_g": 22,
                "carbs_g": 48,
                "fat_g": 16,
                "fiber_g": 6
            },
            "health_score": 7.0,
            "portion_size": "medium"
        }

    def _process_voice_transcript(self, transcript: str) -> str:
        """Process voice transcript to clean meal description"""
        # Remove filler words and clean up speech-to-text artifacts
        fillers = ["um", "uh", "like", "you know", "i had", "i ate", "i just", "so"]
        processed = transcript.lower()
        for filler in fillers:
            processed = processed.replace(filler + " ", "")

        # Capitalize properly
        return processed.strip().capitalize()

    def _generate_meal_feedback(self, nutritional_analysis: Dict, meal_type: str) -> str:
        """Generate AI feedback for the logged meal"""
        calories = nutritional_analysis.get("total_calories", 0)
        macros = nutritional_analysis.get("macros", {})
        health_score = nutritional_analysis.get("health_score", 5)
        identified_foods = nutritional_analysis.get("identified_foods", [])

        foods_str = ", ".join(identified_foods) if identified_foods else "your meal"

        system_prompt = "You are a supportive nutrition coach providing positive, actionable feedback."
        user_prompt = f"""Provide brief feedback for this {meal_type} meal:
- Foods: {foods_str}
- Calories: {calories} kcal
- Protein: {macros.get('protein_g', 0)}g
- Carbs: {macros.get('carbs_g', 0)}g
- Fat: {macros.get('fat_g', 0)}g
- Fiber: {macros.get('fiber_g', 0)}g
- Health Score: {health_score}/10

Provide:
1. Brief positive acknowledgment (1 sentence)
2. What was done well nutritionally (2-3 points)
3. One simple improvement suggestion
4. How this fits into daily nutrition goals
Keep it encouraging and under 150 words."""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=512)

    def get_daily_summary(self, user_id: str, target_date: Optional[str] = None) -> Dict[str, Any]:
        """Get nutritional summary for a specific day"""
        if not target_date:
            target_date = date.today().isoformat()

        user_logs = self._get_user_logs(user_id)
        day_logs = [log for log in user_logs if log.get("date") == target_date]

        if not day_logs:
            return {
                "date": target_date,
                "message": "No meals logged for this date",
                "total_calories": 0,
                "meals_logged": 0
            }

        # Aggregate nutrition
        totals = {
            "calories": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0, "sugar": 0
        }

        meals_summary = []
        for log in day_logs:
            analysis = log.get("nutritional_analysis", {})
            totals["calories"] += analysis.get("total_calories", 0)
            macros = analysis.get("macros", {})
            totals["protein"] += macros.get("protein_g", 0)
            totals["carbs"] += macros.get("carbs_g", 0)
            totals["fat"] += macros.get("fat_g", 0)
            totals["fiber"] += macros.get("fiber_g", 0)
            totals["sugar"] += macros.get("sugar_g", 0)

            meals_summary.append({
                "meal_type": log.get("meal_type", "unknown"),
                "time": log.get("timestamp", "")[:16],
                "description": log.get("description", ""),
                "calories": analysis.get("total_calories", 0),
                "health_score": analysis.get("health_score", 0)
            })

        # Daily assessment
        avg_health_score = sum(m["health_score"] for m in meals_summary) / len(meals_summary) if meals_summary else 0

        ai_feedback = self._generate_daily_feedback(totals, meals_summary)

        return {
            "date": target_date,
            "meals_logged": len(day_logs),
            "meals_summary": meals_summary,
            "daily_totals": {k: round(v, 1) for k, v in totals.items()},
            "average_health_score": round(avg_health_score, 1),
            "daily_ai_feedback": ai_feedback,
            "goal_comparison": self._compare_to_goals(totals),
            "generated_by": "IBM Granite AI - Food Log Agent"
        }

    def _generate_daily_feedback(self, totals: Dict, meals: List[Dict]) -> str:
        """Generate AI feedback for the entire day"""
        system_prompt = "You are a motivating nutrition coach reviewing a full day of eating."
        user_prompt = f"""Review this day's nutrition:
Total calories: {totals['calories']} kcal
Protein: {totals['protein']}g | Carbs: {totals['carbs']}g | Fat: {totals['fat']}g
Fiber: {totals['fiber']}g | Sugar: {totals['sugar']}g
Meals logged: {len(meals)}

Provide:
1. Overall day rating (Excellent/Good/Fair/Needs Improvement)
2. Top 2 nutritional wins today
3. 2 specific improvements for tomorrow
4. Motivational closing message"""

        return self.ai_client.generate_structured(system_prompt, user_prompt, max_tokens=512)

    def _compare_to_goals(self, totals: Dict) -> Dict[str, Any]:
        """Compare daily totals to standard goals"""
        goals = {
            "calories": 2000,
            "protein": 50,
            "carbs": 275,
            "fat": 78,
            "fiber": 28
        }

        comparison = {}
        for nutrient, goal in goals.items():
            actual = totals.get(nutrient, 0)
            percentage = (actual / goal * 100) if goal > 0 else 0
            status = "On target" if 85 <= percentage <= 115 else ("Under" if percentage < 85 else "Over")
            comparison[nutrient] = {
                "actual": round(actual, 1),
                "goal": goal,
                "percentage": round(percentage, 1),
                "status": status
            }

        return comparison

    def get_weekly_analysis(self, user_id: str) -> Dict[str, Any]:
        """Get comprehensive weekly nutritional analysis"""
        user_logs = self._get_user_logs(user_id)

        if not user_logs:
            return {"message": "No logs found. Start logging your meals!", "data": []}

        # Group by date
        from collections import defaultdict
        daily_data = defaultdict(lambda: {"calories": 0, "protein": 0, "carbs": 0,
                                           "fat": 0, "fiber": 0, "meals": 0, "health_scores": []})

        for log in user_logs[-21:]:  # Last 3 weeks
            log_date = log.get("date", "")
            analysis = log.get("nutritional_analysis", {})
            macros = analysis.get("macros", {})

            daily_data[log_date]["calories"] += analysis.get("total_calories", 0)
            daily_data[log_date]["protein"] += macros.get("protein_g", 0)
            daily_data[log_date]["carbs"] += macros.get("carbs_g", 0)
            daily_data[log_date]["fat"] += macros.get("fat_g", 0)
            daily_data[log_date]["fiber"] += macros.get("fiber_g", 0)
            daily_data[log_date]["meals"] += 1
            if analysis.get("health_score"):
                daily_data[log_date]["health_scores"].append(analysis["health_score"])

        # Prepare chart data
        chart_data = []
        for date_str in sorted(daily_data.keys()):
            day = daily_data[date_str]
            avg_health = sum(day["health_scores"]) / len(day["health_scores"]) if day["health_scores"] else 0
            chart_data.append({
                "date": date_str,
                "calories": round(day["calories"]),
                "protein": round(day["protein"], 1),
                "carbs": round(day["carbs"], 1),
                "fat": round(day["fat"], 1),
                "fiber": round(day["fiber"], 1),
                "meals_logged": day["meals"],
                "avg_health_score": round(avg_health, 1)
            })

        # Calculate averages
        if chart_data:
            avg_calories = sum(d["calories"] for d in chart_data) / len(chart_data)
            avg_protein = sum(d["protein"] for d in chart_data) / len(chart_data)
            avg_health = sum(d["avg_health_score"] for d in chart_data) / len(chart_data)
        else:
            avg_calories = avg_protein = avg_health = 0

        return {
            "total_logs": len(user_logs),
            "days_tracked": len(chart_data),
            "weekly_averages": {
                "calories": round(avg_calories),
                "protein": round(avg_protein, 1),
                "health_score": round(avg_health, 1)
            },
            "daily_data": chart_data,
            "consistency_score": min(100, len(chart_data) * 14),  # 100% = 7 days/week
            "streak": self._calculate_streak(user_logs)
        }

    def _calculate_streak(self, logs: List[Dict]) -> int:
        """Calculate current logging streak in days"""
        if not logs:
            return 0

        dates = sorted(set(log.get("date", "") for log in logs), reverse=True)
        if not dates:
            return 0

        streak = 0
        today = date.today()

        for i, log_date in enumerate(dates):
            try:
                log_dt = date.fromisoformat(log_date)
                expected_date = today - __import__('datetime').timedelta(days=i)
                if log_dt == expected_date:
                    streak += 1
                else:
                    break
            except ValueError:
                break

        return streak

    def _get_user_logs(self, user_id: str) -> List[Dict]:
        """Get all logs for a user"""
        return self._food_logs.get(user_id, [])

    def _add_log_entry(self, user_id: str, entry: Dict):
        """Add a log entry for a user"""
        if user_id not in self._food_logs:
            self._food_logs[user_id] = []
        self._food_logs[user_id].append(entry)

    def get_all_logs(self, user_id: str) -> List[Dict]:
        """Get all meal logs for a user"""
        return self._get_user_logs(user_id)
