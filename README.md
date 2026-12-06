# NutriAgent AI 🥦
## IBM Granite-Powered Personalized Nutrition Intelligence Platform

> **Built with IBM Bob + IBM Cloud + IBM Granite 4 H Small**  
> Project ID: `45fdc415-4189-4b88-823c-c0d31d9553b0`  
> Endpoint: `https://us-south.ml.cloud.ibm.com`

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run setup & validation
python setup.py

# 3. Start the application
python main.py

# 4. Open dashboard
# Navigate to: http://localhost:5000
```

---

## 🏗️ Architecture

### Multi-Agent System (4 Specialized AI Agents)

```
NutriAgent AI
├── 🔬 Nutrition Knowledge Agent    — RAG food data retrieval + USDA database
├── 🍽️  Diet Recommendation Agent   — Personalized 7-day meal plans
├── ❤️  Health Advisory Agent       — Chronic disease management guidance
└── 📝 Food Log & Feedback Agent   — Meal tracking (text/image/voice)
         ↕
   IBM Granite 4 H Small (WatsonX AI)
         ↕
   Flask REST API + Interactive Dashboard
```

### Tech Stack
| Component | Technology |
|-----------|-----------|
| AI Model | IBM Granite 4 H Small (ibm/granite-4-0-tiny-preview) |
| AI Platform | IBM WatsonX (us-south.ml.cloud.ibm.com) |
| Backend | Python + Flask |
| RAG | Built-in USDA food database + Granite AI retrieval |
| Frontend | HTML5 + Chart.js + IBM Carbon Design System |
| Knowledge Base | 20+ foods, 6 health conditions, cultural adaptations |

---

## 🔥 Features

### 1. Personalized Diet Plans
- Age, gender, weight, height, activity level
- Health conditions (diabetes, heart disease, hypertension...)
- Food allergies and dietary preferences (vegetarian, keto, etc.)
- Cultural adaptations (Indian, Mediterranean, Asian, American)
- 7-day meal plans with shopping lists and meal prep tips

### 2. Food Data RAG Retrieval
- 20+ foods in USDA-based database
- Calories, macros (protein/carbs/fat), fiber, sugar
- Vitamins and minerals
- Glycemic index values
- Multi-food comparison

### 3. Diet Tracking & Feedback
- **Text logging**: Describe your meal in natural language
- **Image analysis**: Describe your meal photo
- **Voice logging**: Paste voice transcript
- Instant nutritional analysis with health score (1-10)
- Daily and weekly summaries

### 4. Preventive Health Focus
- **Type 2 Diabetes**: Low GI foods, carb counting
- **Cardiovascular Disease**: Heart-healthy Mediterranean approach
- **Hypertension**: DASH diet guidance
- **Obesity**: Caloric deficit planning
- **Anemia**: Iron absorption optimization
- **Osteoporosis**: Calcium and vitamin D guidance

### 5. Visualization Dashboard
- Daily calorie and macro tracking
- Weekly nutrition trend charts
- Progress toward health goals
- Meal log history table
- Real-time health scoring

---

## 📡 API Endpoints

### Nutrition
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/nutrition/food?food=salmon` | Get food nutrition data |
| POST | `/api/nutrition/search` | RAG nutrition search |
| POST | `/api/nutrition/compare` | Compare multiple foods |
| POST | `/api/nutrition/requirements` | Calculate daily requirements |

### Diet Planning
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/diet/plan` | Generate personalized meal plan |
| POST | `/api/diet/suggestions` | Get meal ideas from ingredients |

### Health Advisory
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/health/advisory` | Get health advisory |
| GET | `/api/health/conditions?condition=diabetes` | Condition food guide |
| POST | `/api/health/deficiencies` | Analyze nutrient deficiencies |

### Meal Logging
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/log/meal` | Log meal via text |
| POST | `/api/log/image` | Log meal via image |
| POST | `/api/log/voice` | Log meal via voice |
| GET | `/api/log/daily?user_id=x` | Daily summary |
| GET | `/api/log/weekly?user_id=x` | Weekly analysis |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Natural language nutrition chat |

---

## 📊 Sample API Usage

```python
import requests

# Get nutrition data for salmon
resp = requests.get('http://localhost:5000/api/nutrition/food?food=salmon')
print(resp.json())
# → {"calories": 208, "protein": 20, "fat": 13, ...}

# Create personalized meal plan
profile = {
    "name": "Jane", "age": 35, "gender": "female",
    "weight": 65, "height": 165, "activity_level": "moderate",
    "goal": "lose", "health_conditions": ["Type 2 Diabetes"],
    "allergies": ["peanuts"], "cuisine": "mediterranean"
}
resp = requests.post('http://localhost:5000/api/diet/plan', json=profile)
plan = resp.json()
print(plan['data']['weekly_plan']['Monday'])

# Log a meal
resp = requests.post('http://localhost:5000/api/log/meal', json={
    "user_id": "user123",
    "meal": "Grilled salmon with broccoli and brown rice",
    "meal_type": "lunch"
})
print(resp.json()['data']['nutritional_analysis'])
```

---

## 🗂️ Project Structure

```
NutriAgent AI/
├── main.py                          # Entry point
├── app.py                           # Flask API server
├── watsonx_client.py                # IBM Granite AI client
├── setup.py                         # Setup & validation
├── requirements.txt                 # Dependencies
├── config.env                       # IBM credentials
├── agents/
│   ├── __init__.py
│   ├── nutrition_knowledge_agent.py # Agent 1: Food data + RAG
│   ├── diet_recommendation_agent.py # Agent 2: Meal planning
│   ├── health_advisory_agent.py     # Agent 3: Health guidance
│   ├── food_log_feedback_agent.py   # Agent 4: Meal tracking
│   └── orchestrator.py              # Multi-agent coordinator
└── templates/
    └── index.html                   # Interactive dashboard
```

---

## 🔐 IBM WatsonX Configuration

The IBM credentials are pre-configured:
- **API Key**: `WeZa7JyY8Eot1io2Xi_GFWuQZky3P7cXMBPfI1PhTGgy`
- **Project ID**: `45fdc415-4189-4b88-823c-c0d31d9553b0`
- **Endpoint**: `https://us-south.ml.cloud.ibm.com`
- **Model**: `ibm/granite-4-0-tiny-preview` (Granite 4 H Small)

---

## ⚙️ System Requirements
- Python 3.8+
- 2GB RAM minimum
- Internet connection (for IBM WatsonX API)

---

*Built for the IBM Hackathon Challenge — AI-Powered Nutrition Agent*  
*Powered by IBM Bob + IBM Cloud + IBM Granite 4 H Small*
