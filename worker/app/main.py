import secrets
from uuid import uuid4
from fastapi import FastAPI, Header, HTTPException, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, HttpUrl
from redis import Redis
from rq import Queue
from .config import REDIS_URL, API_SECRET, DATA_DIR
from .db import init_db, create_job, get_job, recent_job_count
from .tasks import process_autoclip

app=FastAPI(title='ClipForge Processing API',version='1.0.0')
redis=Redis.from_url(REDIS_URL)
queue=Queue('clipforge',connection=redis,default_timeout=21600)
YOUTUBE_HOSTS={'youtube.com','www.youtube.com','m.youtube.com','youtu.be'}

@app.on_event('startup')
def startup(): init_db()

async def auth(authorization: str|None=Header(default=None)):
    if not API_SECRET: raise HTTPException(503,'Worker API secret is not configured.')
    token=authorization.removeprefix('Bearer ').strip() if authorization else ''
    if not secrets.compare_digest(token,API_SECRET): raise HTTPException(401,'Unauthorized')

class JobIn(BaseModel):
    url: HttpUrl
    caption_style: str='karaoke_fill'
    clip_count: int=Field(default=8,ge=1,le=15)

@app.get('/health')
def health():
    try: redis.ping(); q=True
    except Exception: q=False
    return {'status':'ok' if q else 'degraded','queue_connected':q,'engine':'AutoClip CLI'}

@app.post('/jobs',dependencies=[Depends(auth)])
def submit(body:JobIn, request:Request):
    url=str(body.url); from urllib.parse import urlparse
    host=(urlparse(url).hostname or '').lower()
    if host not in YOUTUBE_HOSTS: raise HTTPException(400,'Only YouTube URLs are supported by this endpoint.')
    if body.caption_style not in {'bold_pop','karaoke_fill','clean_lower','boxed'}:
        raise HTTPException(400,'Unsupported caption style.')
    forwarded=request.headers.get('x-client-ip') or (request.client.host if request.client else 'unknown')
    client_key=(forwarded.split(',')[0].strip() or 'unknown')[:80]
    if recent_job_count(client_key) >= 10: raise HTTPException(429,'Free usage limit reached: maximum 10 jobs per IP every 24 hours.')
    job_id=str(uuid4()); create_job(job_id,url,body.caption_style,body.clip_count,client_key)
    try: queue.enqueue(process_autoclip,job_id,job_id=f'clipforge-{job_id}',job_timeout=21600,result_ttl=3600,failure_ttl=86400)
    except Exception as e: raise HTTPException(503,f'Could not enqueue job: {e}')
    return {'job_id':job_id,'status':'queued','progress':0,'stage':'Waiting in queue'}

@app.get('/jobs/{job_id}',dependencies=[Depends(auth)])
def status(job_id:str):
    item=get_job(job_id)
    if not item: raise HTTPException(404,'Job not found')
    item.pop('url',None); item.pop('caption_style',None); item.pop('clip_count',None); item.pop('client_key',None)
    return item

@app.get('/media/{path:path}',dependencies=[Depends(auth)])
def media(path:str):
    # Local-volume mode is for a single worker instance. Production should use private R2 URLs.
    target=(DATA_DIR/path).resolve()
    try: target.relative_to(DATA_DIR.resolve())
    except ValueError: raise HTTPException(404,'File not found')
    if not target.is_file(): raise HTTPException(404,'File not found')
    return FileResponse(target,media_type='video/mp4',filename=target.name)
