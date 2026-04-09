from django.db import models


class Agent(models.Model):
    agent_id = models.CharField(max_length=100, unique=True)
    hostname = models.CharField(max_length=150, blank=True, null=True)
    region = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.agent_id


class MetricBatch(models.Model):
    batch_id = models.CharField(max_length=100, unique=True)
    tenant = models.CharField(max_length=100)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='batches')
    sent_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    records_count = models.IntegerField(default=0)
    status = models.CharField(max_length=50, default='received')

    def __str__(self):
        return self.batch_id


class MetricRecord(models.Model):
    METRIC_TYPES = [
        ('cpu', 'CPU'),
        ('memory', 'Memory'),
        ('disk', 'Disk'),
        ('network', 'Network'),
    ]

    batch = models.ForeignKey(MetricBatch, on_delete=models.CASCADE, related_name='metrics')
    metric_type = models.CharField(max_length=20, choices=METRIC_TYPES)
    metric_value = models.FloatField()
    unit = models.CharField(max_length=20)
    metric_timestamp = models.DateTimeField()

    def __str__(self):
        return f"{self.metric_type} - {self.metric_value}"


class IngestionAudit(models.Model):
    window_start = models.DateTimeField()
    window_end = models.DateTimeField()
    total_received = models.IntegerField(default=0)
    total_persisted = models.IntegerField(default=0)
    total_failed = models.IntegerField(default=0)

    def __str__(self):
        return f"Audit {self.window_start} - {self.window_end}"


class AnalysisJob(models.Model):
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    job_id = models.CharField(max_length=100, unique=True)
    tenant = models.CharField(max_length=100)
    agent_id = models.CharField(max_length=100)
    mode = models.CharField(max_length=20, default='async')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    requested_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    metrics_count = models.IntegerField(default=0)
    result_summary = models.TextField(blank=True, default='')
    error_message = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.job_id} - {self.status}"
