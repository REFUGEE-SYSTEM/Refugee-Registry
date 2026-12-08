import { NextResponse } from 'next/server';
import { getBackendConfig } from '@/app/api/_lib/backend-config';

export async function GET() {
    const backendConfig = getBackendConfig();
    const publicIamUrl = process.env.PUBLIC_IAM_URL || backendConfig.iamUrl;

    return NextResponse.redirect(`${publicIamUrl}/auth/logout`);
}
