import { NextRequest } from "next/server";
import { proxyToBackend } from "@/app/api/_lib/backend-proxy";

export async function POST(req: NextRequest) {
	let parentFilter: string | null = null;
	try {
		const body = await req.clone().json();
		parentFilter = body.parent_value_id ?? body.current_region ?? body.filter ?? null;
	} catch {
		parentFilter = null;
	}

	return proxyToBackend({
		req,
		backend: "masterdata",
		targetEndpoint: "/attributes/get_attribute_values",
		buildPayload: (body) => ({
			pagination_request: {
				current_page: body.current_page ?? 1,
				page_size: body.page_size ?? 1000,
				sort_by: body.sort_by ?? "",
				filter_by: body.filter_by ?? "",
				search_text: body.search_text ?? "",
			},
			request_payload: {
				attribute_id: body.attribute_id,
				version: body.version ?? null,
				as_of: body.as_of ?? null,
				release: body.release ?? null,
				parent_value_id: body.parent_value_id,
				q: body.q,
			},
		}),
		transformResponse: (responseBody) => {
			const values = responseBody?.response_payload?.attribute_values ?? [];
			if (!parentFilter) return values;
			const target = String(parentFilter).trim().toUpperCase();
			return values.filter(
				(item: { parent_value_id?: string | null }) =>
					String(item?.parent_value_id ?? "").trim().toUpperCase() === target,
			);
		},
	});
}
