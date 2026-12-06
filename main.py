"""
NutriAgent AI - Application Entry Point
IBM Granite 4 H Small powered Multi-Agent Nutrition Platform
"""

import sys
import os
import logging

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def print_banner():
    banner = """
+--------------------------------------------------------------+
|       NutriAgent AI - IBM Granite Nutrition Platform         |
|                                                              |
|  [AI] Powered by IBM Granite 4 H Small                      |
|  [WX] IBM WatsonX AI - Project: 45fdc415-4189-4b88-823c...  |
|                                                              |
|  Multi-Agent System:                                         |
|    [1] Nutrition Knowledge Agent  (RAG + Food Data)         |
|    [2] Diet Recommendation Agent  (Personalized Plans)      |
|    [3] Health Advisory Agent      (Disease Management)      |
|    [4] Food Log & Feedback Agent  (Meal Tracking)           |
|                                                              |
|  Dashboard: http://localhost:5000                           |
+--------------------------------------------------------------+
"""
    print(banner)


def main():
    print_banner()

    try:
        from app import app

        port = int(os.getenv("FLASK_PORT", 5000))
        debug = os.getenv("FLASK_DEBUG", "False").lower() == "true"

        logger.info(f"Starting NutriAgent AI on http://localhost:{port}")
        logger.info("Press Ctrl+C to stop the server")

        app.run(
            host='0.0.0.0',
            port=port,
            debug=debug,
            use_reloader=False
        )

    except KeyboardInterrupt:
        logger.info("NutriAgent AI stopped.")
    except Exception as e:
        logger.error(f"Failed to start: {e}")
        raise


if __name__ == '__main__':
    main()
