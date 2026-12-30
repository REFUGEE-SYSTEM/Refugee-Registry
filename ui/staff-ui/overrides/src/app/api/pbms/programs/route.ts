import { NextResponse } from 'next/server';

export async function GET() {
  const url = process.env.PBMS_PROGRAMS_URL || 'http://host.docker.internal:8350/programs';
  try {
    const res = await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(3000) });
    if (!res.ok) {
      return NextResponse.json({ programs: [] }, { status: 200 });
    }
    const data = await res.json();
    return NextResponse.json({ programs: Array.isArray(data?.programs) ? data.programs : [] });
  } catch {
    return NextResponse.json({ programs: [] }, { status: 200 });
  }
}
