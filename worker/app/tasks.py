import json, os, shutil, sqlite3, subprocess
from pathlib import Path
from .config import DATA_DIR, JOB_TIMEOUT_SECONDS, MAX_VIDEO_SECONDS
from .db import get_job, update_job
from .storage import publish_file

def _find_exports(autoclip_home: Path):
    exports=autoclip_home/'exports'
    results=[]
    db_path=autoclip_home/'autoclip.db'
    if db_path.exists():
        try:
            with sqlite3.connect(db_path) as conn:
                rows=conn.execute('''SELECT c.rank,c.title,c.hook,c.score,c.reason,c.start_s,c.end_s,e.path
                    FROM exports e JOIN clips c ON c.id=e.clip_id ORDER BY c.rank ASC''').fetchall()
            for row in rows:
                p=Path(row[7])
                if not p.is_absolute(): p=autoclip_home/p
                if p.exists() and p.suffix.lower()=='.mp4':
                    results.append((p,{'rank':row[0],'title':row[1],'hook':row[2],'score':row[3],'reason':row[4],'start_s':row[5],'end_s':row[6]}))
        except Exception: pass
    if results: return results
    if exports.exists():
        for p in exports.rglob('*.mp4'):
            try:
                if p.stat().st_size > 100_000: results.append((p,{}))
            except OSError: pass
    results.sort(key=lambda item:item[0].stat().st_mtime, reverse=True)
    return results

def _process_autoclip(job_id: str):
    job=get_job(job_id)
    if not job: return
    update_job(job_id,status='processing',progress=3,stage='Preparing video workspace',error=None)
    job_home=DATA_DIR/'runs'/job_id
    job_home.mkdir(parents=True,exist_ok=True)
    # AutoClip stores artifacts under ~/.autoclip. Use a per-job HOME so jobs cannot see each other's files.
    isolated_home=job_home/'home'
    isolated_home.mkdir(exist_ok=True)
    autoclip_home=isolated_home/'.autoclip'
    autoclip_home.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy(); env['HOME']=str(isolated_home); env['AUTOCLIP_HOME']=str(autoclip_home)
    # Share downloaded ML weights across isolated jobs to avoid re-downloading Whisper models.
    cache_dir=DATA_DIR/'model-cache'; cache_dir.mkdir(parents=True,exist_ok=True)
    env['HF_HOME']=str(cache_dir/'huggingface'); env['HUGGINGFACE_HUB_CACHE']=str(cache_dir/'huggingface'/'hub')
    env['XDG_CACHE_HOME']=str(cache_dir/'xdg')
    env.setdefault('PYTHONUNBUFFERED','1')
    shared_models=DATA_DIR/'autoclip-models'; shared_models.mkdir(parents=True,exist_ok=True)
    try: (autoclip_home/'models').symlink_to(shared_models,target_is_directory=True)
    except FileExistsError: pass
    provider=env.get('AUTOCLIP_PROVIDER','openai').lower()
    if provider not in {'openai','anthropic','gemini','ollama'}: provider='openai'
    settings={
      'active_provider':provider,
      'providers':{
        'openai':{'model':env.get('AUTOCLIP_OPENAI_MODEL','gpt-4o-mini')},
        'anthropic':{'model':env.get('AUTOCLIP_ANTHROPIC_MODEL','claude-sonnet-4-5')},
        'gemini':{'model':env.get('AUTOCLIP_GEMINI_MODEL','gemini-2.5-flash')},
        'ollama':{'model':env.get('AUTOCLIP_OLLAMA_MODEL','llama3.1:8b'),'base_url':env.get('AUTOCLIP_OLLAMA_BASE_URL','http://ollama:11434')}
      },
      'whisper':{'model':env.get('AUTOCLIP_WHISPER_MODEL','small'),'compute_type':'','language':'','diarization':False},
      'clips':{'min_duration_s':20.0,'max_duration_s':90.0,'max_clips':job['clip_count']},
      'ingest':{'ytdlp_format':'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]','cookies_from_browser':'','prefer_youtube_captions':False},
      'export':{'ratio':'9:16','caption_style':job['caption_style'],'loudness_lufs':-14.0,'prefer_hardware_encoder':True,'crf':18,'write_srt':True}
    }
    (autoclip_home/'config.json').write_text(json.dumps(settings),encoding='utf-8')
    # Best-effort metadata preflight to enforce the configured duration ceiling.
    try:
        probe=subprocess.run(['yt-dlp','--dump-single-json','--skip-download','--no-playlist',job['url']],capture_output=True,text=True,timeout=45,check=False)
        if probe.returncode == 0:
            metadata=json.loads(probe.stdout or '{}')
            duration=float(metadata.get('duration') or 0)
            if duration and duration > MAX_VIDEO_SECONDS:
                update_job(job_id,status='failed',progress=0,stage='Video too long',error=f'Maximum supported video duration is {MAX_VIDEO_SECONDS // 60} minutes.')
                return
    except Exception:
        # Let AutoClip perform the authoritative ingest; metadata probes can fail on YouTube bot checks.
        pass
    update_job(job_id,progress=8,stage=f'Running AutoClip with {provider} AI: transcription → highlights → reframing → captions → export')
    command=['autoclip','clip',job['url'],'--provider',provider,'--max-clips',str(job['clip_count']),'--style',job['caption_style'],'--ratio','9:16']
    try:
        result=subprocess.run(command,cwd=str(job_home),env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
          timeout=JOB_TIMEOUT_SECONDS,check=False)
    except subprocess.TimeoutExpired:
        update_job(job_id,status='failed',progress=0,stage='Timed out',error='Video processing exceeded the configured job timeout.')
        return
    log=(result.stdout or '')[-12000:]
    (job_home/'autoclip.log').write_text(log,encoding='utf-8',errors='replace')
    exports=_find_exports(autoclip_home)
    if result.returncode != 0 or not exports:
        detail=log[-1800:] if log else 'AutoClip did not produce an MP4 export.'
        update_job(job_id,status='failed',progress=0,stage='Processing failed',error=detail)
        return
    update_job(job_id,progress=88,stage='Uploading finished clips')
    clips=[]
    # Keep only the newest clip_count exports. AutoClip determines exact output count from its own config/CLI.
    for index,(src,details) in enumerate(exports[:job['clip_count']],start=1):
        safe_name=f'clip-{index:02d}.mp4'
        dest=job_home/safe_name
        if src.resolve()!=dest.resolve(): shutil.copy2(src,dest)
        meta=publish_file(job_id,dest)
        clips.append({'id':f'{job_id}-{index}','title':details.get('title') or f'Clip {index:02d}','filename':safe_name,'status':'ready','score':details.get('score'),'hook':details.get('hook'),'reason':details.get('reason'),'start_s':details.get('start_s'),'end_s':details.get('end_s'),**meta})
    if not clips:
        update_job(job_id,status='failed',progress=0,stage='No clips exported',error='AutoClip completed but no MP4 exports were found in its job workspace.')
        return
    update_job(job_id,status='completed',progress=100,stage='Completed',result_json=json.dumps(clips))


def process_autoclip(job_id: str):
    try:
        _process_autoclip(job_id)
    except Exception as exc:
        update_job(job_id,status='failed',progress=0,stage='Unexpected processing error',error=f'{type(exc).__name__}: {str(exc)[:1200]}')
