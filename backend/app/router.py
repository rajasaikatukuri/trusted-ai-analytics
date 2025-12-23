def route_to_metric_key(user_query: str) -> str:
    q = (user_query or "").strip().lower()

    keywords = {
        "daily_revenue": ["daily revenue", "revenue by day", "sales by day", "per day revenue", "trend daily"],
        "monthly_summary": ["monthly", "aov", "average order value", "month revenue", "orders per month", "monthly revenue"],
        "delivery_performance": ["delivery", "shipping", "delivered in", "delivery days", "late", "delay"],
    }

    for metric_key, phrases in keywords.items():
        for p in phrases:
            if p in q:
                return metric_key

    # fallback defaults
    if "revenue" in q or "sales" in q:
        return "monthly_summary"

    return "monthly_summary"