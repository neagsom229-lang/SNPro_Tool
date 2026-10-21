import os
import time
import shutil
from flask import current_app
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from extensions import db
from models import Job
from app.tools.tasks import handle_task_failure

if os.environ.get("SNPRO_TEST_TASKS") == "1":
    @shared_task(name="app.tools.tasks.task_test_prefork_timeout", soft_time_limit=3, time_limit=6, bind=True)
    def task_test_prefork_timeout(self, job_id):
        job = db.session.get(Job, job_id)
        if job:
            job.status = "running"
            db.session.commit()
        out_dir = os.path.join(current_app.config.get("STORAGE_ROOT", "storage"), "temp_test", str(job_id))
        os.makedirs(out_dir, exist_ok=True)
        try:
            time.sleep(30)
        except SoftTimeLimitExceeded as e:
            handle_task_failure(job_id, "Task timed out", e, out_dir=out_dir)
            raise
