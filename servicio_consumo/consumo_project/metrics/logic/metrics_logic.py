from django.utils.dateparse import parse_datetime


def validate_metrics_batch(data):
    tenant = data.get("tenant")
    agent_id = data.get("agent_id")
    sent_at = data.get("sent_at")
    metrics = data.get("metrics", [])

    if not tenant or not agent_id or not sent_at:
        raise ValueError("Faltan campos obligatorios")

    sent_at_dt = parse_datetime(sent_at)
    if sent_at_dt is None:
        raise ValueError("sent_at no tiene formato válido")

    if not isinstance(metrics, list) or len(metrics) == 0:
        raise ValueError("metrics debe ser una lista no vacía")

    for metric in metrics:
        if not metric.get("type") or metric.get("value") is None or not metric.get("unit") or not metric.get("ts"):
            raise ValueError("Cada métrica debe tener type, value, unit y ts")

        ts_dt = parse_datetime(metric.get("ts"))
        if ts_dt is None:
            raise ValueError("Una métrica tiene ts inválido")

    return {
        "tenant": tenant,
        "agent_id": agent_id,
        "sent_at": sent_at,
        "metrics": metrics,
        "metrics_count": len(metrics)
    }


def build_routing_key(tenant, agent_id, first_metric_type):
    return f"metrics.{tenant}.{agent_id}.{first_metric_type}"


def build_analysis_summary(metrics):
    by_type = {}
    for metric in metrics:
        metric_type = metric["type"]
        value = float(metric["value"])
        by_type.setdefault(metric_type, []).append(value)

    summary = {
        "total_metrics": len(metrics),
        "metric_types": {},
        "waste_flags": [],
    }

    for metric_type, values in by_type.items():
        avg_value = sum(values) / len(values)
        summary["metric_types"][metric_type] = {
            "count": len(values),
            "average": round(avg_value, 2),
            "max": round(max(values), 2),
            "min": round(min(values), 2),
        }

        if metric_type == 'cpu' and avg_value < 20:
            summary["waste_flags"].append(f"Posible subutilización de CPU en {metric_type}")
        if metric_type == 'memory' and avg_value < 30:
            summary["waste_flags"].append(f"Posible subutilización de memoria en {metric_type}")

    return summary
