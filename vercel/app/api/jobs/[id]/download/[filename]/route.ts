import { NextRequest, NextResponse } from 'next/server';
export const runtime = 'nodejs';
export const maxDuration = 60;
export async function GET(_request: NextRequest, context: { params: Promise<{ id: string; filename: string }> }) {
  const { id, filename } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(id) || !/^clip-\d{2}\.mp4$/i.test(filename)) return NextResponse.json({ error: 'Invalid download path.' }, { status: 400 });
  const worker = process.env.CLIP_WORKER_URL;
  const secret = process.env.CLIP_WORKER_SECRET;
  if (!worker || !secret) return NextResponse.json({ error: 'Worker is not configured.' }, { status: 503 });
  try {
    const upstream = await fetch(`${worker.replace(/\/$/, '')}/media/runs/${id}/${filename}`, {
      headers: { Authorization: `Bearer ${secret}` }, cache: 'no-store', signal: AbortSignal.timeout(55000),
    });
    if (!upstream.ok || !upstream.body) return NextResponse.json({ error: 'Clip file is not available.' }, { status: upstream.status || 404 });
    return new Response(upstream.body, { status: 200, headers: {
      'Content-Type': 'video/mp4', 'Content-Disposition': `attachment; filename="${filename}"`, 'Cache-Control': 'private, no-store',
    }});
  } catch { return NextResponse.json({ error: 'Could not download the clip.' }, { status: 502 }); }
}
