import { NextRequest, NextResponse } from 'next/server';
export const runtime = 'nodejs';
export const maxDuration = 30;
export async function GET(_request: NextRequest, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) return NextResponse.json({ error: 'Invalid job ID.' }, { status: 400 });
  const worker = process.env.CLIP_WORKER_URL;
  const secret = process.env.CLIP_WORKER_SECRET;
  if (!worker || !secret) return NextResponse.json({ error: 'Worker is not configured.' }, { status: 503 });
  try {
    const response = await fetch(`${worker.replace(/\/$/, '')}/jobs/${id}`, {
      headers: { Authorization: `Bearer ${secret}` }, cache: 'no-store', signal: AbortSignal.timeout(25000),
    });
    const data = await response.json().catch(() => ({}));
    if (Array.isArray(data.clips)) data.clips = data.clips.map((clip: { url?: string; filename?: string }) => ({ ...clip, url: clip.url?.startsWith('/media/') ? `/api/jobs/${id}/download/${encodeURIComponent(clip.filename || '')}` : clip.url }));
    return NextResponse.json(data, { status: response.status, headers: { 'Cache-Control': 'no-store' } });
  } catch { return NextResponse.json({ error: 'Could not reach the processing worker.' }, { status: 502 }); }
}
