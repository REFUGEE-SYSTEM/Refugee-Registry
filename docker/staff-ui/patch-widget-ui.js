"use strict";

// Small UI patches to the form widgets in the prebuilt staff-ui bundle:
//  1. multi-select: use the same 180px width as the single-select dropdowns
//     (it is hard-coded to 280px, which makes Preferred Language(s) wider).
//  2. select: when the dropdown has no options yet and the widget config has
//     "widget-placeholder" (e.g. Current Settlement: "Select Current Region
//     first"), show that text instead of the generic "Select".
// Each patch must match exactly once in the browser bundle, or the build fails.

const fs = require("fs");
const path = require("path");

const ROOT = "/app/.next";

const PATCHES = [
  {
    name: "multi-select width 280px -> 180px",
    dirs: ["static/chunks", "server/chunks"],
    from: 'className:"w-full sm:w-[280px] max-w-full h-[30px] px-3 owt-shadow-sm text-left flex items-center justify-between gap-2 cursor-pointer"',
    to: 'className:"w-full sm:w-[180px] max-w-full h-[30px] px-3 owt-shadow-sm text-left flex items-center justify-between gap-2 cursor-pointer"',
  },
  {
    name: "select placeholder when no options and exclude existing in dialog-table",
    dirs: ["static/chunks"],
    from: 'children:[eF.jsx("option",{value:"",children:A?.("common.select")}),s.map(',
    to: 'children:[eF.jsx("option",{value:"",children:0===s.length&&c["widget-placeholder"]?tS(A,c["widget-placeholder"]):A?.("common.select")}),(Array.isArray(c._excludeValues)&&c._excludeValues.length>0?s.filter(o=>!c._excludeValues.includes(o.value)||String(o.value)===String(t)):s).map(',
  },
  {
    // New read-only "age" widget. It computes age in full years from the date
    // set in "widget-age-source" ({id, path}) and is never stored or submitted.
    name: "age widget",
    dirs: ["static/chunks"],
    from: 'e8.register({widget:"textarea"',
    to:
      'e8.register({widget:"age",component:({config:e})=>{' +
      'let{t:c}=eH(),v=(0,T.d4)(e=>e.widget.values),s=e["widget-age-source"]||{},' +
      'b=(()=>{let r=s.id?v[s.id]:void 0;if((null==r||""===r)&&s.path)r=K(v,s.path);if(!r)return"";' +
      'let m=String(r).match(/^(\\d{4})-(\\d{2})-(\\d{2})/);if(!m)return"";' +
      'let y=+m[1],o=+m[2],d=+m[3],n=new Date,a=n.getFullYear()-y;' +
      '(n.getMonth()+1<o||n.getMonth()+1===o&&n.getDate()<d)&&a--;return a<0?"":String(a)})(),' +
      'l=tS(c,e["widget-label"]);' +
      'if(e["widget-readonly"])return eF.jsxs("div",{className:"mb-[10px] TextDisplayWidget flex flex-col sm:flex-row sm:items-start",children:[' +
      'l&&eF.jsxs("div",{className:"text-base owt-field-label font-medium md:min-w-[120px] sm:pr-4 mb-1 sm:mb-0",style:{fontFamily:"Roboto, sans-serif"},title:l,children:[l,":"]}),' +
      'eF.jsx("div",{className:"flex-1",children:eF.jsx("div",{className:"text-base owt-text font-medium",children:b||"-"})})]});' +
      'return eF.jsx("div",{className:"mb-[10px]",children:eF.jsxs("div",{className:"flex flex-col sm:flex-row sm:items-start",children:[' +
      'eF.jsx(tM,{className:"text-base font-medium owt-field-label md:min-w-[120px] sm:pr-4 sm:pt-1 mb-1 sm:mb-0",label:e["widget-label"],required:!1}),' +
      'eF.jsx("div",{className:"flex-1 min-w-0",children:eF.jsx("input",{type:"text",value:b,readOnly:!0,tabIndex:-1,"aria-readonly":!0,' +
      'className:eW({error:!1,disabled:!0,className:"w-full sm:w-[180px] max-w-full h-[30px] px-3 owt-shadow-sm"}),style:{borderRadius:"10px"}})})]})})}}),' +
      'e8.register({widget:"textarea"',
  },
  {
    name: "allow age widget in section JSON validator",
    dirs: ["static/chunks"],
    from: '["text","textarea","number","boolean","date","datetime","select","radio","checkbox","file","table","dialog-table","phone","display","profile","header-section","scores-display","id-authentication","register-lookup","parent-lookup","multi-select","geo-hierarchy"]',
    to: '["text","textarea","number","boolean","date","datetime","select","radio","checkbox","file","table","dialog-table","phone","display","profile","header-section","scores-display","id-authentication","register-lookup","parent-lookup","multi-select","geo-hierarchy","age"]',
  },
  {
    // Fix BooleanWidget radio "No" option: upstream sets local UI state and
    // calls onChange(null) instead of onChange(false), so "No" is saved as NULL.
    name: "boolean radio No sends false instead of null",
    dirs: ["static/chunks"],
    from: 'checked:!1===x||b,onChange:()=>{v(!0),E(null)}',
    to: 'checked:!1===x,onChange:()=>{v(!1),E(!1)}',
  },
  {
    // Exclude already-enrolled programmes from the Programme Enrolled dropdown
    // when adding (or editing another row) in dialog-table.
    name: "dialog-table exclude already-selected programme options",
    dirs: ["static/chunks"],
    from: '$=e=>{let t=e["column-key"],r=S(B,t),l=ed(e["widget-data-options"],W,!!(e["widget-required"]||e["widget-data-validation"]?.required));return eF.jsx(ix,{col:e,cellWidgetId:r,isRequired:l,isReadonly:g},`${B}-${t}`)}',
    to: '$=e=>{let t=e["column-key"],r=S(B,t),l=ed(e["widget-data-options"],W,!!(e["widget-required"]||e["widget-data-validation"]?.required)),_col="programme"===t?{...e,_excludeValues:c.filter((_r,_i)=>("edit"!==b||_i!==y)&&_r?.edit_action!=="DELETE").map(_r=>_r[t]).filter(Boolean)}:e;return eF.jsx(ix,{col:_col,cellWidgetId:r,isRequired:l,isReadonly:g},`${B}-${t}`)}',
  },
];

function listJs(dir) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) out.push(...listJs(p));
    else if (ent.name.endsWith(".js")) out.push(p);
  }
  return out;
}

for (const patch of PATCHES) {
  let staticHits = 0;
  for (const d of patch.dirs) {
    for (const file of listJs(path.join(ROOT, d))) {
      const content = fs.readFileSync(file, "utf8");
      const n = content.split(patch.from).length - 1;
      if (n === 0) continue;
      if (n !== 1) {
        console.error(`[patch-widget-ui] FATAL: "${patch.name}" found ${n} times in ${file}`);
        process.exit(1);
      }
      fs.writeFileSync(file, content.replace(patch.from, patch.to), "utf8");
      if (d.startsWith("static")) staticHits++;
      console.log(`[patch-widget-ui] ${patch.name}: patched ${file}`);
    }
  }
  if (staticHits !== 1) {
    console.error(`[patch-widget-ui] FATAL: "${patch.name}" expected in exactly 1 browser chunk, found ${staticHits}`);
    process.exit(1);
  }
}

// Browser chunks are served with "Cache-Control: immutable", so a browser that
// already has the old file never asks for it again. Give each patched browser
// chunk a new content-based name and point every reference at the new name.
const crypto = require("crypto");
const patchedStatic = new Set();
for (const patch of PATCHES) {
  for (const file of listJs(path.join(ROOT, "static/chunks"))) {
    if (fs.readFileSync(file, "utf8").includes(patch.to)) patchedStatic.add(file);
  }
}
function listFiles(dir) {
  const out = [];
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) out.push(...listFiles(p));
    else if (/\.(js|json|html|rsc|txt)$/.test(ent.name)) out.push(p);
  }
  return out;
}
for (const file of patchedStatic) {
  const base = path.basename(file, ".js");
  const m = base.match(/^(.*)-([0-9a-f]{16})$/);
  if (!m) {
    console.error(`[patch-widget-ui] FATAL: unexpected chunk name ${base}`);
    process.exit(1);
  }
  const hash = crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex").slice(0, 16);
  const newBase = `${m[1]}-${hash}`;
  const newFile = path.join(path.dirname(file), `${newBase}.js`);
  fs.renameSync(file, newFile);
  let refs = 0;
  for (const f of listFiles(ROOT)) {
    const c = fs.readFileSync(f, "utf8");
    if (!c.includes(base)) continue;
    fs.writeFileSync(f, c.split(base).join(newBase), "utf8");
    refs++;
  }
  if (refs === 0) {
    console.error(`[patch-widget-ui] FATAL: no references to ${base} found`);
    process.exit(1);
  }
  console.log(`[patch-widget-ui] renamed ${base}.js -> ${newBase}.js (${refs} files updated)`);
}
console.log("[patch-widget-ui] All patches applied");
