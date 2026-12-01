"use strict";

const fs = require("fs");

const TARGET_FILE = "/app/.next/server/app/api/attributes/values/route.js";
const EXPECTED =
  'async function x(a){return(0,w.a)({req:a,backend:"masterdata",targetEndpoint:"/attributes/get_attribute_values",buildPayload:a=>({pagination_request:{current_page:a.current_page??1,page_size:a.page_size??1e3,sort_by:a.sort_by??"",filter_by:a.filter_by??"",search_text:a.search_text??""},request_payload:{attribute_id:a.attribute_id}}),transformResponse:a=>a?.response_payload?.attribute_values??[]})}';

const REPLACEMENT =
  'async function x(a){let p=null;try{const b=await a.clone().json();p=b.parent_value_id??b.current_region??b.filter??null;}catch{}return(0,w.a)({req:a,backend:"masterdata",targetEndpoint:"/attributes/get_attribute_values",buildPayload:a=>({pagination_request:{current_page:a.current_page??1,page_size:a.page_size??1e3,sort_by:a.sort_by??"",filter_by:a.filter_by??"",search_text:a.search_text??""},request_payload:{attribute_id:a.attribute_id}}),transformResponse:r=>{const v=r?.response_payload?.attribute_values??[];if(!p)return v;const f=String(p).trim().toUpperCase();return v.filter(i=>String(i?.parent_value_id??"").trim().toUpperCase()===f);}})}';

const content = fs.readFileSync(TARGET_FILE, "utf8");
if (!content.includes(EXPECTED)) {
  console.error(
    `[patch-cascade-route] FATAL: Expected handler signature not found in ${TARGET_FILE}`
  );
  process.exit(1);
}

const occurrences = content.split(EXPECTED).length - 1;
if (occurrences !== 1) {
  console.error(
    `[patch-cascade-route] FATAL: Expected exactly 1 occurrence, found ${occurrences}`
  );
  process.exit(1);
}

const patched = content.replace(EXPECTED, REPLACEMENT);
fs.writeFileSync(TARGET_FILE, patched, "utf8");
console.log(`[patch-cascade-route] Successfully patched ${TARGET_FILE}`);
