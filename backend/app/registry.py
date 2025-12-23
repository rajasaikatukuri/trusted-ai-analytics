from dataclasses import dataclass


@dataclass(frozen=True)
class MetricSpec:
    key: str
    title: str
    description: str
    sql_template: str  # must include {limit}


REGISTRY: dict[str, MetricSpec] = {
    "daily_revenue": MetricSpec(
        key="daily_revenue",
        title="Daily Revenue",
        description="Delivered-order revenue per day.",
        sql_template="""
            SELECT order_date, revenue
            FROM olist_metrics.kpi_daily_revenue
            ORDER BY order_date DESC
            LIMIT {limit}
        """,
    ),
    "monthly_summary": MetricSpec(
        key="monthly_summary",
        title="Monthly Summary",
        description="Delivered orders + revenue + AOV per month.",
        sql_template="""
            SELECT month, orders, revenue, aov
            FROM olist_metrics.kpi_monthly_summary
            ORDER BY month DESC
            LIMIT {limit}
        """,
    ),
    "delivery_performance": MetricSpec(
        key="delivery_performance",
        title="Delivery Performance",
        description="Average delivery days per day (delivered orders).",
        sql_template="""
            SELECT order_date, avg_delivery_days
            FROM olist_metrics.kpi_delivery_performance
            ORDER BY order_date DESC
            LIMIT {limit}
        """,
    ),
}