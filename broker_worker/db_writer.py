import json
import os
import smtplib
import uuid
from email.message import EmailMessage

import psycopg2
from dateutil.parser import isoparse


DB_NAME = os.getenv("DB_NAME", "bite_scalability")
DB_USER = os.getenv("DB_USER", "biteuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "123456")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")


def get_connection():
    return psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT
    )


def get_or_create_agent(cursor, agent_id):
    cursor.execute(
        "SELECT id FROM metrics_agent WHERE agent_id = %s",
        (agent_id,)
    )
    row = cursor.fetchone()

    if row:
        return row[0]

    cursor.execute(
        """
        INSERT INTO metrics_agent (agent_id, hostname, region, created_at)
        VALUES (%s, %s, %s, NOW())
        RETURNING id
        """,
        (agent_id, agent_id, 'local')
    )
    return cursor.fetchone()[0]


def update_job_status(cursor, job_id, status, result_summary='', error_message=''):
    if status == 'processing':
        cursor.execute(
            """
            UPDATE metrics_analysisjob
            SET status = %s, started_at = NOW()
            WHERE job_id = %s
            """,
            (status, job_id)
        )
    elif status in ('completed', 'failed'):
        cursor.execute(
            """
            UPDATE metrics_analysisjob
            SET status = %s, completed_at = NOW(), result_summary = %s, error_message = %s
            WHERE job_id = %s
            """,
            (status, result_summary, error_message, job_id)
        )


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


def notify_if_configured(job_id, tenant, result_summary):
    notify_to = os.getenv('ANALYSIS_NOTIFY_EMAIL', '').strip()
    smtp_host = os.getenv('SMTP_HOST', '').strip()
    smtp_port = int(os.getenv('SMTP_PORT', '587'))
    smtp_user = os.getenv('SMTP_USER', '').strip()
    smtp_password = os.getenv('SMTP_PASSWORD', '').strip()
    smtp_use_tls = os.getenv('SMTP_USE_TLS', 'True').lower() == 'true'

    if not (notify_to and smtp_host and smtp_user and smtp_password):
        print(f"Análisis {job_id} completado para tenant {tenant}. Notificación por correo omitida.")
        return

    msg = EmailMessage()
    msg['Subject'] = f'BITE - análisis completado {job_id}'
    msg['From'] = smtp_user
    msg['To'] = notify_to
    msg.set_content(
        f'Se completó el análisis del tenant {tenant}.\n\nResultado:\n{result_summary}'
    )

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        if smtp_use_tls:
            server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(msg)


def save_batch(data):
    conn = get_connection()
    cursor = conn.cursor()
    job_id = data.get('job_id', str(uuid.uuid4()))

    try:
        tenant = data["tenant"]
        agent_id = data["agent_id"]
        sent_at = isoparse(data["sent_at"])
        metrics = data["metrics"]

        update_job_status(cursor, job_id, 'processing')

        agent_pk = get_or_create_agent(cursor, agent_id)

        batch_id = str(uuid.uuid4())

        cursor.execute(
            """
            INSERT INTO metrics_metricbatch
            (batch_id, tenant, agent_id, sent_at, received_at, records_count, status)
            VALUES (%s, %s, %s, %s, NOW(), %s, %s)
            RETURNING id
            """,
            (batch_id, tenant, agent_pk, sent_at, len(metrics), 'persisted')
        )

        batch_pk = cursor.fetchone()[0]

        for metric in metrics:
            cursor.execute(
                """
                INSERT INTO metrics_metricrecord
                (batch_id, metric_type, metric_value, unit, metric_timestamp)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    batch_pk,
                    metric["type"],
                    metric["value"],
                    metric["unit"],
                    isoparse(metric["ts"])
                )
            )

        summary = build_analysis_summary(metrics)
        summary_text = json.dumps(summary)
        update_job_status(cursor, job_id, 'completed', result_summary=summary_text)
        conn.commit()
        notify_if_configured(job_id, tenant, summary_text)

    except Exception as exc:
        conn.rollback()
        try:
            cursor = conn.cursor()
            update_job_status(cursor, job_id, 'failed', error_message=str(exc))
            conn.commit()
        except Exception:
            conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()
