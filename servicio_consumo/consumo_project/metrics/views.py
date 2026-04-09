import json
import uuid

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .logic.metrics_logic import validate_metrics_batch, build_routing_key, build_analysis_summary
from .logic.publisher_logic import publish_metrics_message
from .models import AnalysisJob

SYNC_THRESHOLD_METRICS = 3


@csrf_exempt
def ingest_metrics_batch(request):
    if request.method != 'POST':
        return JsonResponse({
            "error": "Método no permitido"
        }, status=405)

    try:
        body = json.loads(request.body)
        validated = validate_metrics_batch(body)
        job_id = str(uuid.uuid4())

        first_metric_type = validated["metrics"][0]["type"]
        routing_key = build_routing_key(
            validated["tenant"],
            validated["agent_id"],
            first_metric_type
        )

        if validated["metrics_count"] <= SYNC_THRESHOLD_METRICS:
            summary = build_analysis_summary(validated["metrics"])
            job = AnalysisJob.objects.create(
                job_id=job_id,
                tenant=validated["tenant"],
                agent_id=validated["agent_id"],
                mode='sync',
                status='completed',
                metrics_count=validated["metrics_count"],
                started_at=timezone.now(),
                completed_at=timezone.now(),
                result_summary=json.dumps(summary),
            )
            return JsonResponse({
                "message": "Análisis completado inmediatamente",
                "job_id": job.job_id,
                "status": job.status,
                "mode": job.mode,
                "result": summary,
            }, status=200)

        AnalysisJob.objects.create(
            job_id=job_id,
            tenant=validated["tenant"],
            agent_id=validated["agent_id"],
            mode='async',
            status='queued',
            metrics_count=validated["metrics_count"],
        )

        message = {**validated, "job_id": job_id}
        publish_metrics_message(message, routing_key)

        return JsonResponse({
            "message": "Lote recibido. El análisis pasó a segundo plano",
            "job_id": job_id,
            "status": "queued",
            "mode": "async",
            "tenant": validated["tenant"],
            "agent_id": validated["agent_id"],
            "metrics_count": validated["metrics_count"],
            "routing_key": routing_key
        }, status=202)

    except ValueError as e:
        return JsonResponse({
            "error": str(e)
        }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({
            "error": "JSON inválido"
        }, status=400)

    except Exception as e:
        return JsonResponse({
            "error": f"Error interno: {str(e)}"
        }, status=500)


def analysis_job_status(request, job_id):
    try:
        job = AnalysisJob.objects.get(job_id=job_id)
        result = None
        if job.result_summary:
            try:
                result = json.loads(job.result_summary)
            except json.JSONDecodeError:
                result = job.result_summary

        return JsonResponse({
            "job_id": job.job_id,
            "tenant": job.tenant,
            "agent_id": job.agent_id,
            "mode": job.mode,
            "status": job.status,
            "metrics_count": job.metrics_count,
            "requested_at": job.requested_at.isoformat() if job.requested_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "result": result,
            "error_message": job.error_message,
        })
    except AnalysisJob.DoesNotExist:
        return JsonResponse({"error": "Job no encontrado"}, status=404)
