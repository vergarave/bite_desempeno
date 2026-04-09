from django.urls import path
from .views import ingest_metrics_batch, analysis_job_status

urlpatterns = [
    path('api/metrics/ingest/batch', ingest_metrics_batch, name='ingest_metrics_batch'),
    path('api/analysis-jobs/<str:job_id>', analysis_job_status, name='analysis_job_status'),
]
