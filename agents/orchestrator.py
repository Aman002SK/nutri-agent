"""
Multi-Agent Orchestrator
Coordinates all 4 nutrition agents for unified responses
"""

import logging
from typing import Dict, Any, Optional
from agents.nutrition_knowledge_agent import NutritionKnowledgeAgent
from agents.diet_recommendation_agent import DietRecommendationAgent
from agents.health_advisory_agent import HealthAdvisoryAgent
from agents.food_log_feedback_agent import FoodLogFeedbackAgent

logger = logging.getLogger(__name__)


class NutritionAgentOrchestrator:
    """
    Orchestrates all 4 nutrition agents for comprehensive responses
    Routes queries to appropriate agents and combines results
    """

    def __init__(self):
        self.nutrition_agent = NutritionKnowledgeAgent()
        self.diet_agent = DietRecommendationAgent()
        self.health_agent = HealthAdvisoryAgent()
        self.food_log_agent = FoodLogFeedbackAgent()
        logger.info("✅ NutriAgent Multi-Agent Orchestrator initialized")

    def process_query(self, query: str, user_profile: Dict, user_id: str = "default") -> Dict[str, Any]:
        """
        Route user query to appropriate agent(s)
        """
        query_lower = query.lower()

        # Determine which agents to invoke
        if any(word in query_lower for word in ["log", "i ate", "i had", "i just had", "meal log"]):
            return self._handle_meal_logging(query, user_id)

        elif any(word in query_lower for word in ["diet plan", "meal plan", "what should i eat", "weekly plan"]):
            return self._handle_diet_planning(user_profile)

        elif any(word in query_lower for word in ["calories", "nutrition", "nutrients", "how healthy", "what is in"]):
            return self._handle_nutrition_query(query)

        elif any(word in query_lower for word in ["diabetes", "heart", "blood pressure", "health", "disease", "condition"]):
            return self._handle_health_advisory(query, user_profile)

        elif any(word in query_lower for word in ["summary", "analysis", "how am i doing", "weekly", "progress"]):
            return self._handle_progress_summary(user_id)

        else:
            # General query - use nutrition knowledge agent
            return self._handle_general_query(query, user_profile)

    def _handle_meal_logging(self, query: str, user_id: str) -> Dict[str, Any]:
        """Handle meal logging queries"""
        result = self.food_log_agent.log_meal_text(user_id, query, meal_type="auto-detected")
        return {
            "agent": "Food Log & Feedback Agent",
            "action": "meal_logged",
            "result": result
        }

    def _handle_diet_planning(self, user_profile: Dict) -> Dict[str, Any]:
        """Handle diet plan creation"""
        plan = self.diet_agent.create_meal_plan(user_profile)
        return {
            "agent": "Diet Recommendation Agent",
            "action": "meal_plan_created",
            "result": plan
        }

    def _handle_nutrition_query(self, query: str) -> Dict[str, Any]:
        """Handle nutrition information queries"""
        result = self.nutrition_agent.search_nutrition_rag(query)
        return {
            "agent": "Nutrition Knowledge Agent",
            "action": "nutrition_info",
            "result": result
        }

    def _handle_health_advisory(self, query: str, user_profile: Dict) -> Dict[str, Any]:
        """Handle health advisory queries"""
        advisory = self.health_agent.get_health_advisory(user_profile)
        return {
            "agent": "Health Advisory Agent",
            "action": "health_advisory",
            "result": advisory
        }

    def _handle_progress_summary(self, user_id: str) -> Dict[str, Any]:
        """Handle progress and summary requests"""
        weekly = self.food_log_agent.get_weekly_analysis(user_id)
        return {
            "agent": "Food Log & Feedback Agent",
            "action": "progress_summary",
            "result": weekly
        }

    def _handle_general_query(self, query: str, user_profile: Dict) -> Dict[str, Any]:
        """Handle general nutrition queries"""
        result = self.nutrition_agent.search_nutrition_rag(query)
        return {
            "agent": "Nutrition Knowledge Agent",
            "action": "general_query",
            "result": result
        }

    def get_comprehensive_profile(self, user_profile: Dict, user_id: str) -> Dict[str, Any]:
        """Get a comprehensive nutrition profile combining all agents"""
        # Calculate daily requirements
        requirements = self.nutrition_agent.calculate_daily_requirements(user_profile)

        # Get health advisory
        health_advisory = self.health_agent.get_health_advisory(user_profile)

        # Get diet plan
        diet_plan = self.diet_agent.create_meal_plan(user_profile)

        # Get weekly logs if available
        weekly_logs = self.food_log_agent.get_weekly_analysis(user_id)

        return {
            "user_id": user_id,
            "user_profile": user_profile,
            "daily_requirements": requirements,
            "health_advisory": health_advisory,
            "meal_plan": diet_plan,
            "log_summary": weekly_logs,
            "agents_used": [
                "Nutrition Knowledge Agent",
                "Health Advisory Agent",
                "Diet Recommendation Agent",
                "Food Log & Feedback Agent"
            ]
        }
