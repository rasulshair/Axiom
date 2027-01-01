"use strict";
const $ = (id) => document.getElementById(id);
const source = $("source"), mode = $("mode"), passes = $("passes"), route = $("route"), level = $("level"), unroll = $("unroll"), slp = $("slp"), remarks = $("remarks");
const token = document.querySelector('meta[name="axiom-session"]').content;
let examples = {}, functions = [], current = null, revision = 0, ready = false, pending = false;
const encoder = new TextEncoder();

function setStatus(message, error = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", error);
}
function syncSize() {
  const prefix = source.value.slice(0, source.selectionStart);
  const lines = prefix.split("\n");
  const column = encoder.encode(lines.at(-1)).length + 1;
  const selected = source.value.slice(source.selectionStart, source.selectionEnd);
  // A DOM selection cannot isolate one continuation byte of a UTF-8 character.
  // Show the selected byte range rather than implying that every diagnostic
  // within that character points at its first byte.
  const length = selected.includes("\n") ? 0 : encoder.encode(selected).length;
  $("position").textContent = length > 1
    ? `Line ${lines.length}, byte columns ${column}–${column + length - 1}`
    : `Line ${lines.length}, column ${column}`;
  $("size").textContent = `${encoder.encode(source.value).length.toLocaleString()} bytes · 64 KiB limit`;
}
// Textarea selection alone does not scroll its contents into view.
function revealSource(line, text, offset, count) {
  const style = getComputedStyle(source);
  const height = parseFloat(style.lineHeight);
  const top = parseFloat(style.paddingTop) + (line - 1) * height;
  if (top < source.scrollTop || top + height > source.scrollTop + source.clientHeight) {
    source.scrollTop = top - (source.clientHeight - height) / 2;
  }
  if (!text) {
    source.scrollLeft = 0;
    return;
  }
  // Measure the actual single, unwrapped line in the editor font. A DOM
  // range accounts for tabs, Unicode fallback glyphs and UTF-16 selection
  // offsets without assuming that a byte is a fixed number of pixels.
  const ruler = document.createElement("span");
  ruler.style.position = "fixed";
  ruler.style.top = "0";
  ruler.style.left = "0";
  ruler.setAttribute("aria-hidden", "true");
  ruler.style.visibility = "hidden";
  ruler.style.whiteSpace = "pre";
  ruler.style.font = style.font;
  ruler.style.tabSize = style.tabSize;
  ruler.style.letterSpacing = style.letterSpacing;
  ruler.style.direction = style.direction;
  ruler.textContent = text;
  document.body.append(ruler);
  try {
    const range = document.createRange();
    range.setStart(ruler.firstChild, offset);
    range.setEnd(ruler.firstChild, Math.min(text.length, offset + count));
    const bounds = range.getBoundingClientRect();
    const left = parseFloat(style.paddingLeft) + bounds.left - ruler.getBoundingClientRect().left;
    const right = left + Math.max(bounds.width, 1);
    if (left < source.scrollLeft || right > source.scrollLeft + source.clientWidth) {
      source.scrollLeft = left - (source.clientWidth - (right - left)) / 2;
    }
  } finally {
    ruler.remove();
  }
}
function locate(line, col) {
  const lines = source.value.split("\n");
  if (line < 1 || line > lines.length || col < 1) return;
  let start = lines.slice(0, line - 1).reduce((n, s) => n + s.length + 1, 0);
  let offset = 0, bytes = 0;
  for (const character of lines[line - 1]) {
    const length = encoder.encode(character).length;
    if (bytes + length >= col) break;
    bytes += length; offset += character.length;
  }
  start += offset;
  source.focus();
  const count = source.value.codePointAt(start) > 0xffff ? 2 : 1;
  source.setSelectionRange(start, start + count);
  revealSource(line, lines[line - 1], offset, count);
  syncSize();
}
function syncControls() {
  const llvm = mode.value === "llvm" || mode.value === "asm";
  route.disabled = !llvm;
  level.disabled = !llvm;
  unroll.disabled = !llvm || route.value !== "graph" || level.value === "0";
  if (unroll.disabled) unroll.value = "default";
  slp.disabled = !llvm || route.value !== "graph" || Number(level.value) < 2;
  if (slp.disabled) slp.value = "default";
  remarks.disabled = !llvm || level.value === "0";
  if (remarks.disabled) remarks.value = "off";
  passes.disabled = mode.value !== "graph" && mode.value !== "parallel" && (!llvm || route.value !== "graph");
}
function clear(message = "Source or options changed; inspect again.") {
  revision++;
  for (const id of ["graph", "raw", "diagnostics", "opt-remarks"]) $(id).hidden = true;
  $("empty").hidden = false; $("empty").textContent = message;
  current = null; functions = [];
  if (ready) setStatus("Ready");
}
function loadExample() {
  source.value = examples[$("example").value] || "";
  source.setSelectionRange(0, 0);
  syncSize(); clear("Select a view and inspect the source.");
}
function downloadSource() {
  // A user-initiated browser download only: no API request or server write.
  const url = URL.createObjectURL(new Blob([source.value], {type:"text/plain;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url; link.download = "playground.ax";
  document.body.append(link);
  link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
function element(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}
function renderGraph() {
  const fn = functions[Number($("function").value)];
  if (!fn) return;
  current = fn;
  const nodes = $("nodes"), instructions = $("instructions"), list = $("edge-list");
  nodes.replaceChildren(); instructions.replaceChildren(); list.replaceChildren();
  $("diagram-frame").hidden = fn.blocks.length > 64;
  if (fn.blocks.length > 64) list.append(element("span", "helper", "Diagram omitted for over 64 blocks; exact edges and instructions follow."));
  for (const block of fn.blocks) {
    const node = element("button", "node");
    node.type = "button"; node.dataset.block = block.id;
    node.append(element("strong", "", block.id), element("span", "", `${block.instructions.length} instructions`));
    const first = block.instructions[0];
    node.addEventListener("click", () => locate(first.line, first.column));
    nodes.append(node);
    const group = element("div", "instruction-block");
    group.append(element("h4", "", block.id));
    for (const inst of block.instructions) {
      const button = element("button", "instruction");
      button.type = "button";
      button.append(element("span", "", inst.text), element("span", "loc", `${inst.line}:${inst.column}`));
      button.addEventListener("click", () => locate(inst.line, inst.column));
      group.append(button);
    }
    instructions.append(group);
  }
  if (!fn.edges.length) list.append(element("span","helper","Single basic block · no control transfers"));
  for (const edge of fn.edges) list.append(element("span", "edge " + edge.kind, `${edge.from} → ${edge.to} · ${edge.kind}`));
  drawEdges();
}
function drawEdges() {
  if (!current || $("graph").hidden || $("diagram-frame").hidden) return;
  const canvas = $("edges"), diagram = $("diagram"), rect = diagram.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const ratio = window.devicePixelRatio || 1;
  // Canvas CSS size is derived from its attributes; the transform keeps sharp lines.
  canvas.width = Math.round(rect.width); canvas.height = Math.round(rect.height);
  const ctx = canvas.getContext("2d");
  const css = getComputedStyle(document.documentElement);
  ctx.clearRect(0,0,canvas.width,canvas.height);
  ctx.lineWidth = Math.max(1, Math.min(2, ratio));
  const boxes = new Map([...$("nodes").children].map(n => [n.dataset.block, n.getBoundingClientRect()]));
  const lanes = new Map();
  for (const edge of current.edges) {
    const a = boxes.get(edge.from), b = boxes.get(edge.to);
    if (!a || !b) continue;
    const key = edge.from, lane = lanes.get(key) || 0;
    lanes.set(key,lane+1);
    const x1 = a.right - rect.left, x2 = b.right - rect.left;
    const y1 = (a.top+a.bottom)/2 - rect.top + (edge.kind==="true" ? -5 : edge.kind==="false" ? 5 : 0);
    let y2 = (b.top+b.bottom)/2 - rect.top;
    if (edge.from === edge.to) y2 += 12;
    const track = Math.min(rect.width - 10, Math.max(x1,x2)+18+lane*18+(edge.kind==="back"?32:0));
    ctx.strokeStyle = css.getPropertyValue(edge.kind === "back" ? "--accent" : "--muted").trim();
    ctx.fillStyle = ctx.strokeStyle;
    ctx.setLineDash(edge.kind === "false" ? [4,3] : []);
    ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(track,y1); ctx.lineTo(track,y2); ctx.lineTo(x2+4,y2); ctx.stroke();
    ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(x2+1,y2); ctx.lineTo(x2+8,y2-4); ctx.lineTo(x2+8,y2+4); ctx.closePath(); ctx.fill();
  }
}
function showResult(result) {
  $("empty").hidden = true;
  if (!result.ok || result.error) {
    $("diagnostics").hidden = false;
    $("errors").textContent = result.error || "Inspection failed.";
    $("diagnostic-list").replaceChildren();
    for (const diagnostic of result.diagnostics || []) {
      const button = element("button","diagnostic",`${diagnostic.line}:${diagnostic.column} · ${diagnostic.text}`);
      button.type = "button";
      button.addEventListener("click", () => locate(diagnostic.line,diagnostic.column));
      $("diagnostic-list").append(button);
    }
  }
  if (!result.ok) { setStatus("Inspection failed",true); return; }
  if (remarks.value === "on") {
    $("opt-remarks").hidden = false;
    const list = $("remark-list");
    list.replaceChildren();
    const rows = result.remarks || [];
    if (!rows.length) list.append(element("p","helper","No vectorization remarks emitted."));
    for (const row of rows) {
      const located = Number.isInteger(row.line) && Number.isInteger(row.column);
      const entry = element(located ? "button" : "div", "remark", row.text);
      if (located) {
        entry.type = "button";
        entry.addEventListener("click", () => locate(row.line,row.column));
      } else {
        entry.append(element("span","helper"," · No navigable source location"));
      }
      list.append(entry);
    }
  }
  if (mode.value === "graph" && result.functions.length) {
    functions = result.functions;
    $("function").replaceChildren(...functions.map((fn,i) => {
      const option = element("option","",`${fn.name} → ${fn.result}`); option.value = i; return option;
    }));
    $("graph").hidden = false; renderGraph();
  } else {
    $("raw").hidden = false;
    $("raw").textContent = result.output || "Source check passed.";
  }
  setStatus("Verified compiler output");
}
async function inspect() {
  if (!ready || pending) return;
  clear("Inspecting…"); const started = revision;
  pending = true; $("inspect").disabled = true; setStatus("Inspecting…");
  try {
    const response = await fetch("/api/inspect", {
      method:"POST", headers:{"Content-Type":"application/json","X-Axiom-Token":token},
      body:JSON.stringify({source:source.value,mode:mode.value,passes:passes.disabled?"none":passes.value,
                           route:route.value,level:Number(level.value),unroll:unroll.value,slp:slp.value === "on",remarks:remarks.value === "on"})
    });
    const result = await response.json();
    if (started !== revision) return;
    if (!response.ok) {
      showResult({ok:false,error:result.error,diagnostics:[]}); return;
    }
    showResult(result);
  } catch (_) {
    if (started === revision) showResult({ok:false,error:"Local compiler connection failed. Check the terminal and try again.",diagnostics:[]});
  } finally { pending = false; $("inspect").disabled = !ready; }
}
source.addEventListener("input", () => { syncSize(); clear(); });
for (const event of ["click","keyup","select"]) source.addEventListener(event,syncSize);
for (const control of [mode,passes,route,level,unroll,slp,remarks]) control.addEventListener("change",() => {syncControls(); clear();});
$("example").addEventListener("change",loadExample);
$("reset").addEventListener("click",loadExample);
$("download-source").addEventListener("click",downloadSource);
$("inspect").addEventListener("click",inspect);
$("function").addEventListener("change",renderGraph);
window.addEventListener("resize",drawEdges);
syncControls();
fetch("/api/examples").then(response => {if(!response.ok) throw Error("examples");return response.json();})
  .then(data => {examples=data;ready=true;loadExample();$("inspect").disabled=false;$("download-source").disabled=false;})
  .catch(() => setStatus("Unable to load local examples",true));
