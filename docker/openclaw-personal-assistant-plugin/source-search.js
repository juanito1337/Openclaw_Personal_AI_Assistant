// Source selection uses only the current user request and release-owned patterns.
export function sourceSearchPlan(contract, prompt, writeIntent = false) {
  const rules = contract.source_search;
  if (!rules || writeIntent) return null;
  const text = String(prompt ?? '').normalize('NFKC').toLocaleLowerCase('de-DE');
  const positive = new Set(), excluded = new Set(), exclusive = new Set();
  const test = (pattern, value) => new RegExp(pattern,'iu').test(value);
  const mentions = Object.entries(rules.sources).flatMap(([source,pattern]) =>
    [...text.matchAll(new RegExp(pattern,'giu'))].map(m=>({start:m.index,end:m.index+m[0].length,source}))
  ).sort((a,b)=>a.start-b.start);
  let previousEnd=0, polarity='positive';
  if (test(rules.explanation,text)) return null;
  for (const {start,end,source} of mentions) {
    const prefix=text.slice(Math.max(0,start-80),start), suffix=text.slice(end);
    if (test(rules.negative_prefix,prefix)) polarity='negative';
    else if (test(rules.only_prefix,prefix) || test(rules.only_suffix,suffix)) polarity='exclusive';
    else if (!previousEnd || !test(rules.source_join,text.slice(previousEnd,start))) polarity='positive';
    if (polarity==='negative') excluded.add(source);
    else {
      positive.add(source);
      if (polarity==='exclusive') exclusive.add(source);
    }
    previousEnd=end;
  }
  if (!test(rules.topic,text) && !(test(rules.request,text) && new Set([...positive,...excluded]).size >= 2)) return null;
  const selected = exclusive.size ? exclusive : positive.size ? positive : new Set(Object.keys(rules.sources));
  return {sources:Object.keys(rules.sources).filter(s=>selected.has(s)&&!excluded.has(s)),
    excluded_sources:Object.keys(rules.sources).filter(s=>excluded.has(s)),operation:'assistant.search.sources',read_only:true};
}

export function sourceSearchBlock(route, operation, args) {
  if (!route?.search_plan) return '';
  if (operation.mode !== 'read') return 'source-search-read-only';
  if (operation.tool_id === 'assistant.search.sources') {
    const sources = typeof args?.sources === 'string' ? args.sources.split(',').map(s=>s.trim()) : [];
    if (new Set(sources).size !== sources.length || sources.length !== route.search_plan.sources.length ||
        sources.some(s=>!route.search_plan.sources.includes(s))) return 'source-search-selection-mismatch';
  }
  // Discovery diagnostics remain possible, but no domain read may override an exclusion.
  const source = {mail:'mail',calendar:'calendar',nextcloud:'nextcloud'}[operation.domain];
  if (source && !route.search_plan.sources.includes(source)) return 'source-search-source-excluded';
  if (operation.tool_id === 'assistant.search') return 'use-source-bound-search';
  return '';
}

export function sourceSearchProof(operation, result, payload) {
  if (operation.tool_id !== 'assistant.search.sources' || result.returncode !== 0 || result.stdout_truncated ||
      payload?.ok !== true || payload.read_only !== true || payload.schema_version !== 1 ||
      payload.projection || typeof payload.answer !== 'string' || Buffer.byteLength(payload.answer)>65536 ||
      !payload.answer || !Array.isArray(payload.requested_sources) || !payload.requested_sources.length ||
      payload.requested_sources.length>3 || new Set(payload.requested_sources).size!==payload.requested_sources.length ||
      payload.requested_sources.some(s=>!['mail','calendar','nextcloud'].includes(s)) ||
      !payload.sources || Object.keys(payload.sources).sort().join(',')!==[...payload.requested_sources].sort().join(',')) return null;
  for (const source of payload.requested_sources) {
    const row=payload.sources[source];
    if (!row || !['complete','partial','unavailable'].includes(row.state) || !Array.isArray(row.results) || row.results.length>5 ||
        row.results.some(hit=>hit.source!==source)) return null;
  }
  return {sources:payload.requested_sources,answer:payload.answer};
}

export function sourceSearchAnswer(route, evidence) {
  const plan=route?.search_plan;
  if (!plan) return null;
  if (!plan.sources.length) return 'Keine Suchquelle ausgewählt. Bitte nenne Mail, Kalender oder Nextcloud-Dateien.';
  const row=evidence.findLast(item=>item.tool_id==='assistant.search.sources');
  const proof=row?.source_search;
  if (!proof || row.ok!==true || proof.sources.length!==plan.sources.length ||
      proof.sources.some(s=>!plan.sources.includes(s))) return null;
  return proof.answer;
}
