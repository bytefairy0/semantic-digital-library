// Capture GraphDB Workbench screenshots for Phase 5 with headless Google Chrome (Node 22+, no npm packages).
// Run from the repo root, GraphDB running:  node scripts/screenshots/capture_graphdb.mjs [filter...]
// The cookie notice is hidden in the headless page, not accepted.
import { readFileSync } from 'node:fs';
import { open } from './cdp.mjs';

const REPO = process.cwd();  // run from the repo root
const OUT = `${REPO}/report/figures/graphdb`;
const rq = (n) => readFileSync(`${REPO}/queries/cq${n}.rq`, 'utf8');
const PFX = 'PREFIX lib: <http://example.org/library#>\nPREFIX schema: <https://schema.org/>\n';

const SHOTS = [
  { file: 'phase5_cq01_rowling.png', query: rq('01'), infer: true },
  { file: 'phase5_cq05_top_rated.png', query: rq('05'), infer: true },
  { file: 'phase5_cq08_recommended.png', query: rq('08'), infer: true },
  { file: 'phase5_cq08_asserted_only_0.png', infer: true,
    query: PFX + '# CQ8 check: how many editions are ASSERTED as RecommendedEdition in the converted data (books graph)?\n' +
      'SELECT (COUNT(*) AS ?asserted) WHERE {\n  GRAPH <http://example.org/library/graph/books> { ?x a lib:RecommendedEdition }\n}' },
  { file: 'phase5_infer_on_schema_book.png', infer: true,
    query: PFX + '# GraphDB OWL2-RL inference: BookEdition ⊑ schema:Book  (Include inferred = ON)\n' +
      'SELECT (COUNT(*) AS ?books) WHERE { ?x a schema:Book }' },
  { file: 'phase5_infer_off_schema_book.png', infer: false,
    query: PFX + '# GraphDB OWL2-RL inference: BookEdition ⊑ schema:Book  (Include inferred = OFF)\n' +
      'SELECT (COUNT(*) AS ?books) WHERE { ?x a schema:Book }' },
  { file: 'phase5_cq10_uk_authors_federated.png', query: rq('10'), infer: true, federated: true },
  { file: 'phase5_cq11_awards_federated.png', query: rq('11'), infer: true, federated: true },
  { file: 'phase5_cq12_born_1900_1950_federated.png', query: rq('12'), infer: true, federated: true },
];

const only = process.argv.slice(2);
const b = await open({ width: 1600, height: 1250 });
try {
  for (const s of SHOTS) {
    if (only.length && !only.some((o) => s.file.includes(o))) continue;
    if (s.federated) await b.sleep(12000); // Wikidata rate limit
    await b.goto('http://localhost:7200/sparql', 5000);
    // fresh headless profile: pick the repository if not selected yet
    if (!(await b.eval(`!!document.querySelector('.CodeMirror')`))) {
      await b.eval(`[...document.querySelectorAll('*')].filter(e=>e.children.length<6 && /semantic-library/.test(e.innerText||'') && /Running/.test(e.innerText||'')).pop()?.click(); true`);
      await b.waitFor(`!!document.querySelector('.CodeMirror')`, 20000);
      await b.sleep(2000);
    }
    // hide (not accept) the cookie notice so it does not cover the results
    await b.eval(`document.querySelectorAll('onto-cookie-consent').forEach(e=>e.style.display='none'); true`);
    await b.eval(`document.querySelector('.CodeMirror').CodeMirror.setValue(${JSON.stringify(s.query)}); true`);
    // Include-inferred toggle (the ">>" button): state is in aria-pressed
    const BTN = `document.querySelector('.yasqe_inferStatementsButton')`;
    const isOn = await b.eval(`${BTN}.getAttribute('aria-pressed') === 'true'`);
    if (isOn !== s.infer) { await b.eval(`${BTN}.click(); true`); await b.sleep(800); }
    const after = (await b.eval(`${BTN}.getAttribute('aria-pressed')`)) === 'true' ? 'ON' : 'OFF';
    if ((after === 'ON') !== s.infer) throw new Error(`could not set inference for ${s.file}`);
    // Run
    await b.eval(`[...document.querySelectorAll('button')].find(x=>x.innerText.trim()==='Run').click(); true`);
    await b.sleep(1500);
    const ok = await b.waitFor(`/Showing results from|No data available/i.test(document.body.innerText)`, s.federated ? 180000 : 30000);
    await b.sleep(1500);
    await b.shot(`${OUT}/${s.file}`);
    const summary = await b.eval(`(document.body.innerText.match(/Showing results[^\\n]*|[0-9,]+ results?[^\\n]*|Query took[^\\n]*/gi)||[]).slice(0,3).join(' | ')`);
    console.log(`${ok ? 'OK  ' : 'WAIT'} ${s.file}  infer: ${after}  ${summary}`);
  }
} finally { b.close(); }
