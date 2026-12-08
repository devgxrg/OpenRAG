from app.modules.askai.models.document import UploadJob

# todo: in memory, jobs are lost on restart (the frontend tells the user). Move to the DB for more than one worker.
upload_jobs: dict[str, UploadJob] = {}
