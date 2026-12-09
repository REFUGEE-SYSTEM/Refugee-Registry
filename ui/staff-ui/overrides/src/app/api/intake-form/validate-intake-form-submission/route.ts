import { NextRequest, NextResponse } from "next/server";
import { proxyToBackend } from "@/app/api/_lib/backend-proxy";

export async function POST(req: NextRequest) {
	const response = await proxyToBackend({
		req,
		targetEndpoint: "/intake-form-data/validate_intake_form_submission",
		buildPayload: (body) => ({
			pagination_request: undefined,
			request_payload: {
				submission_id: body.submission_id,
			},
		}),
	});

	if (response.status === 404) {
		return NextResponse.json({ is_valid: true, issues: [] }, { status: 200 });
	}

	return response;
}
