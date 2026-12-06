"""
NutriAgent AI - Setup Script
Validates installation and runs initial configuration
"""

import subprocess
import sys
import os


def check_python_version():
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required")
        sys.exit(1)
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor}")


def install_requirements():
    print("\n📦 Installing dependencies...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt",
            "--quiet", "--no-warn-script-location"
        ])
        print("✅ Dependencies installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Some packages may have failed: {e}")
        print("   The app will still work with available packages.")


def test_watsonx_connection():
    print("\n🔗 Testing IBM WatsonX connection...")
    try:
        from watsonx_client import get_granite_client
        client = get_granite_client()
        if client._model:
            response = client.generate("Hello, respond with just 'OK'", max_tokens=10)
            if response:
                print("✅ IBM Granite AI connected successfully!")
                return True
        print("⚠️  IBM WatsonX not connected (using fallback mode)")
        print("   App will work with built-in knowledge base")
        return False
    except Exception as e:
        print(f"⚠️  WatsonX connection test: {e}")
        print("   App will work with built-in knowledge base")
        return False


def test_agents():
    print("\n🤖 Initializing agents...")
    try:
        from agents.nutrition_knowledge_agent import NutritionKnowledgeAgent
        agent = NutritionKnowledgeAgent()
        result = agent.get_food_nutrition("apple")
        assert result["calories"] == 95
        print("✅ Nutrition Knowledge Agent: OK")

        from agents.diet_recommendation_agent import DietRecommendationAgent
        agent2 = DietRecommendationAgent()
        print("✅ Diet Recommendation Agent: OK")

        from agents.health_advisory_agent import HealthAdvisoryAgent
        agent3 = HealthAdvisoryAgent()
        print("✅ Health Advisory Agent: OK")

        from agents.food_log_feedback_agent import FoodLogFeedbackAgent
        agent4 = FoodLogFeedbackAgent()
        log = agent4.log_meal_text("test_user", "apple and banana", "snack")
        assert "nutritional_analysis" in log
        print("✅ Food Log & Feedback Agent: OK")

        from agents.orchestrator import NutritionAgentOrchestrator
        orch = NutritionAgentOrchestrator()
        print("✅ Multi-Agent Orchestrator: OK")

        return True
    except Exception as e:
        print(f"❌ Agent test failed: {e}")
        return False


def test_flask():
    print("\n🌐 Testing Flask setup...")
    try:
        from app import app
        client = app.test_client()
        resp = client.get('/api/health')
        assert resp.status_code == 200
        print("✅ Flask API server: OK")
        return True
    except Exception as e:
        print(f"❌ Flask test failed: {e}")
        return False


def main():
    print("=" * 60)
    print("  NutriAgent AI - Setup & Validation")
    print("  IBM Granite 4 H Small Nutrition Platform")
    print("=" * 60)

    check_python_version()
    install_requirements()

    print("\n🔍 Running system tests...")
    agents_ok = test_agents()
    flask_ok = test_flask()
    watsonx_ok = test_watsonx_connection()

    print("\n" + "=" * 60)
    print("  Setup Summary")
    print("=" * 60)
    print(f"  Agents:    {'✅ All 4 agents ready' if agents_ok else '❌ Agent error'}")
    print(f"  Flask API: {'✅ Ready' if flask_ok else '❌ Error'}")
    print(f"  IBM AI:    {'✅ Connected' if watsonx_ok else '⚠️  Fallback mode'}")
    print("=" * 60)

    if agents_ok and flask_ok:
        print("\n🚀 NutriAgent AI is ready!")
        print("   Run: python main.py")
        print("   Dashboard: http://localhost:5000")
    else:
        print("\n⚠️  Setup incomplete. Check errors above.")


if __name__ == '__main__':
    main()
