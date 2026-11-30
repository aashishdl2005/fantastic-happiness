import os
from pathlib import Path
from urllib.parse import quote
import boto3
from botocore.config import Config
from .config import R2_ENDPOINT_URL,R2_ACCESS_KEY_ID,R2_SECRET_ACCESS_KEY,R2_BUCKET,R2_PUBLIC_BASE_URL,R2_PRESIGN_SECONDS,DATA_DIR

def configured(): return bool(R2_ENDPOINT_URL and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET)

def client():
    return boto3.client('s3', endpoint_url=R2_ENDPOINT_URL, aws_access_key_id=R2_ACCESS_KEY_ID,
      aws_secret_access_key=R2_SECRET_ACCESS_KEY, region_name='auto', config=Config(signature_version='s3v4'))

def publish_file(job_id: str, path: Path):
    if configured():
        key=f'jobs/{job_id}/{path.name}'
        s3=client(); s3.upload_file(str(path),R2_BUCKET,key,ExtraArgs={'ContentType':'video/mp4'})
        if R2_PUBLIC_BASE_URL:
            return {'name':path.name,'key':key,'url':f'{R2_PUBLIC_BASE_URL}/{quote(key)}'}
        url=s3.generate_presigned_url('get_object',Params={'Bucket':R2_BUCKET,'Key':key},ExpiresIn=R2_PRESIGN_SECONDS)
        return {'name':path.name,'key':key,'url':url}
    # Persistent local volume fallback; useful for testing, not a multi-instance production deployment.
    rel=path.relative_to(DATA_DIR)
    return {'name':path.name,'key':str(rel),'url':f"/media/{quote(str(rel))}"}
