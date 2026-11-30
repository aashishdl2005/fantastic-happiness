import { NextRequest, NextResponse } from 'next/server';

export const runtime = 'nodejs';
export const maxDuration = 60;
const styles: Record<string, string> = {
  karaoke: 'karaoke_fill', karaoke_fill: 'karaoke_fill',
  bold: 'bold_pop', bold_pop: 'bold_pop',
  clean: 'clean_lower', clean_lower: 'clean_lower',
  boxed: 'boxed',
};

function workerHeaders() {
  const secret = process.env.CLIP_WORKER_SECRET;
  return { 'Content-Type': 'application/json', ...(secret ? { Authorization: `Bearer ${secret}` } : {}) };
}

export async function POST(request: NextRequest) {
  let body: { url?: string; captionStyle?: string; clipCount?: number };
  try { body = await request.json(); } catch { return NextResponse.json({ error: 'Please send valid JSON.' }, { status: 400 }); }
  const url = body.url?.trim();
  if (!url) return NextResponse.json({ error: 'Enter a YouTube URL.' }, { status: 400 });
  let parsed: URL;
  try { parsed = new URL(url); } catch { return NextResponse.json({ error: 'That URL is not valid.' }, { status: 400 }); }
  const allowed = ['youtube.com', 'www.youtube.com', 'youtu.be', 'm.youtube.com'];
  if (parsed.protocol !== 'https:' || !allowed.includes(parsed.hostname.toLowerCase())) return NextResponse.json({ error: 'For now, enter a secure YouTube video URL.' }, { status: 400 });
  const worker = process.env.CLIP_WORKER_URL;
  if (!worker) return NextResponse.json({ error: 'Video processing is not configured. Add CLIP_WORKER_URL in Vercel environment variables.' }, { status: 503 });
  if (!process.env.CLIP_WORKER_SECRET) return NextResponse.json({ error: 'CLIP_WORKER_SECRET is missing from Vercel environment variables.' }, { status: 503 });
  try {
    const response = await fetch(`${worker.replace(/\/$/, '')}/jobs`, {
      method: 'POST', headers: { ...workerHeaders(), 'X-Client-IP': (request.headers.get('x-forwarded-for') || 'unknown').split(',')[0].trim() },
      body: JSON.stringify({ url, caption_style: styles[body.captionStyle || 'karaoke'] || 'karaoke_fill', clip_count: Math.min(15, Math.max(1, Number(body.clipCount) || 8)) }),
      signal: AbortSignal.timeout(55000),
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch { return NextResponse.json({ error: 'Could not reach the clipping worker. Check that it is online and reachable.' }, { status: 502 }); }
}
