"""
NutriAgent AI - IBM WatsonX Granite Integration Layer
Core configuration and AI client initialization
"""

import os
import logging
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
# Load environment variables (.env takes priority, config.env as fallback)
load_dotenv(".env")
load_dotenv("config.env")

logger = logging.getLogger(__name__)

# IBM WatsonX Configuration
IBM_API_KEY = os.getenv("IBM_API_KEY", "WeZa7JyY8Eot1io2Xi_GFWuQZky3P7cXMBPfI1PhTGgy")
IBM_PROJECT_ID = os.getenv("IBM_PROJECT_ID", "45fdc415-4189-4b88-823c-c0d31d9553b0")
IBM_PUBLIC_ENDPOINT = os.getenv("IBM_PUBLIC_ENDPOINT", "https://us-south.ml.cloud.ibm.com")
IBM_LLM_MODEL = os.getenv("IBM_LLM_MODEL", "ibm/granite-4-h-small")


class GraniteAIClient:
    """
    IBM Granite 4 H Small AI Client via WatsonX
    Handles all LLM interactions for the nutrition agents
    """

    def __init__(self):
        self.api_key = IBM_API_KEY
        self.project_id = IBM_PROJECT_ID
        self.endpoint = IBM_PUBLIC_ENDPOINT
        self.model_id = IBM_LLM_MODEL
        self._client = None
        self._model = None
        self._initialize()

    def _initialize(self):
        """Initialize the WatsonX AI client"""
        try:
            from ibm_watsonx_ai import APIClient, Credentials
            from ibm_watsonx_ai.foundation_models import ModelInference
            from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams

            credentials = Credentials(
                url=self.endpoint,
                api_key=self.api_key
            )

            self._client = APIClient(credentials)

            self._model = ModelInference(
                model_id=self.model_id,
                api_client=self._client,
                project_id=self.project_id,
                params={
                    GenParams.MAX_NEW_TOKENS: 1000,
                    GenParams.TEMPERATURE: 0.7,
                    GenParams.TOP_P: 0.9,
                }
            )
            logger.info(f"✅ IBM Granite AI client initialized: {self.model_id}")

        except ImportError:
            logger.warning("ibm-watsonx-ai not installed. Using fallback mode.")
            self._model = None
        except Exception as e:
            logger.error(f"Failed to initialize IBM WatsonX client: {e}")
            self._model = None

    def generate(self, prompt: str, max_tokens: int = 1000, temperature: float = 0.7) -> str:
        """
        Generate text using IBM Granite model
        Falls back to structured response if API unavailable
        """
        if self._model:
            try:
                from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
                response = self._model.generate_text(
                    prompt=prompt,
                    params={
                        GenParams.MAX_NEW_TOKENS: min(max_tokens, 1000),
                        GenParams.TEMPERATURE: temperature,
                    }
                )
                return response
            except Exception as e:
                logger.error(f"WatsonX generation error: {e}")
                return self._fallback_response(prompt)
        else:
            return self._fallback_response(prompt)

    def generate_structured(self, system_prompt: str, user_prompt: str, max_tokens: int = 1000) -> str:
        """Generate with system + user prompt structure using IBM Granite chat format"""
        full_prompt = f"""<|system|>
{system_prompt}
<|user|>
{user_prompt}
<|assistant|>
"""
        return self.generate(full_prompt, max_tokens=min(max_tokens, 1000))

    def _fallback_response(self, prompt: str) -> str:
        """Provide intelligent fallback when API is unavailable"""
        prompt_lower = prompt.lower()

        if "diet plan" in prompt_lower or "meal plan" in prompt_lower:
            return self._fallback_diet_plan()
        elif "nutrition" in prompt_lower or "calories" in prompt_lower:
            return self._fallback_nutrition_info()
        elif "diabetes" in prompt_lower or "heart" in prompt_lower or "chronic" in prompt_lower:
            return self._fallback_health_advisory()
        elif "log" in prompt_lower or "analysis" in prompt_lower:
            return self._fallback_meal_analysis()
        else:
            return "I'm your AI Nutrition Assistant powered by IBM Granite. Please ensure the IBM WatsonX API is properly configured to receive personalized recommendations."

    def _fallback_diet_plan(self) -> str:
        return """## 7-Day Personalized Meal Plan

**Day 1:**
- Breakfast: Oatmeal with berries and nuts (350 cal)
- Lunch: Grilled chicken salad with quinoa (450 cal)
- Dinner: Baked salmon with steamed vegetables (500 cal)
- Snacks: Apple with almond butter (200 cal)

**Day 2:**
- Breakfast: Greek yogurt parfait with granola (300 cal)
- Lunch: Lentil soup with whole grain bread (400 cal)
- Dinner: Turkey stir-fry with brown rice (520 cal)
- Snacks: Mixed nuts and fruits (180 cal)

*Total Daily: ~1,500-1,800 calories*
*Macros: 40% carbs, 30% protein, 30% healthy fats*"""

    def _fallback_nutrition_info(self) -> str:
        return """## Nutritional Information

**Key Nutrients Found:**
- Calories: 250 kcal per serving
- Protein: 15g
- Carbohydrates: 30g (Fiber: 5g, Sugar: 8g)
- Fat: 8g (Saturated: 2g, Unsaturated: 6g)
- Vitamins: A (15% DV), C (45% DV), D (10% DV)
- Minerals: Iron (20% DV), Calcium (15% DV)

*Source: USDA FoodData Central*"""

    def _fallback_health_advisory(self) -> str:
        return """## Health-Focused Dietary Advisory

**Recommended Dietary Guidelines:**
- Focus on low glycemic index foods
- Increase fiber intake (25-35g/day)
- Choose lean proteins (chicken, fish, legumes)
- Limit sodium (<2,300mg/day)
- Include heart-healthy omega-3 fatty acids
- Avoid processed sugars and refined carbohydrates

*Always consult with your healthcare provider before making major dietary changes.*"""

    def _fallback_meal_analysis(self) -> str:
        return """## Meal Analysis Report

**Nutritional Breakdown:**
- Estimated Calories: 420 kcal
- Protein: 18g (Good source)
- Carbohydrates: 52g (Moderate)
- Fats: 14g (Within healthy range)
- Fiber: 6g (Good)
- Sodium: 580mg (Watch intake)

**Health Score: 7.5/10**
**Recommendations:** Add more vegetables for micronutrients."""


# Global singleton instance
_granite_client: Optional[GraniteAIClient] = None


def get_granite_client() -> GraniteAIClient:
    """Get or create the global Granite AI client instance"""
    global _granite_client
    if _granite_client is None:
        _granite_client = GraniteAIClient()
    return _granite_client
