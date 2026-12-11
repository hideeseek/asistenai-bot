import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN                 = os.getenv("BOT_TOKEN")
GROQ_API_KEY              = os.getenv("GROQ_API_KEY")           # free — groq.com
DATABASE_URL              = os.getenv("DATABASE_URL")            # supabase free
TOYYIBPAY_USER_SECRET_KEY = os.getenv("TOYYIBPAY_USER_SECRET_KEY")
TOYYIBPAY_CATEGORY_CODE   = os.getenv("TOYYIBPAY_CATEGORY_CODE")
WEBHOOK_URL               = os.getenv("WEBHOOK_URL")            # render.com URL

PLANS = {
    "free":  {"name": "Free",  "price": 0,  "quota": 10},
    "basic": {"name": "Basic", "price": 19, "quota": 100},
    "pro":   {"name": "Pro",   "price": 39, "quota": 999999},
}
