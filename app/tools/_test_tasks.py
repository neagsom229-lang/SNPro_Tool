import os
import time
from celery import shared_task
from extensions import db
from models import Job

if os.environ.get("SNPRO_TEST_TASKS") == "1":
    @shared_task(name="app.tools.tasks.task_test_prefork_timeout", soft_time_limit=3, time_limit=6)
    def task_test_prefork_timeout(job_id):
        job = db.session.get(Job, job_id)
        if job:
            job.status = "running"
            db.session.commit()
        try:
            time.sleep(30)
        except Exception:
            pass
        finally:
            if job:
                job.status = "failure"
                job.message = "Job timed out or worker crashed"
                job.error_message = "SoftTimeLimitExceeded"
                db.session.commit()
        return "done"
