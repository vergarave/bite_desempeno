from django.contrib import admin
from .models import Agent, MetricBatch, MetricRecord, IngestionAudit

admin.site.register(Agent)
admin.site.register(MetricBatch)
admin.site.register(MetricRecord)
admin.site.register(IngestionAudit)
