HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Healthcare Evidence Agent</title>
  <style>
    :root { color-scheme: dark; --bg:#07111f; --card:#0d1b2d; --ink:#e8f0f8; --muted:#91a4ba; --accent:#3dd6b2; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:Inter,Segoe UI,sans-serif; background:radial-gradient(circle at top,#17324f 0,#07111f 45%); color:var(--ink); }
    main { max-width:920px; margin:auto; padding:64px 24px; }
    .eyebrow { color:var(--accent); font-weight:700; letter-spacing:.12em; text-transform:uppercase; }
    h1 { font-size:clamp(2.4rem,6vw,4.8rem); line-height:.98; margin:14px 0; max-width:780px; }
    .lead { color:var(--muted); font-size:1.15rem; max-width:720px; line-height:1.6; }
    .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:16px; margin:36px 0; }
    .card { background:rgba(13,27,45,.88); border:1px solid #27415e; border-radius:18px; padding:20px; }
    .card strong { color:var(--accent); display:block; margin-bottom:8px; }
    form { background:rgba(13,27,45,.95); border:1px solid #345373; border-radius:20px; padding:22px; }
    textarea { width:100%; min-height:112px; resize:vertical; border:1px solid #3a5877; border-radius:12px; padding:14px; background:#07111f; color:var(--ink); font:inherit; }
    button { margin-top:12px; border:0; border-radius:999px; padding:12px 20px; background:var(--accent); color:#04131b; font-weight:800; cursor:pointer; }
    pre { white-space:pre-wrap; background:#07111f; border-radius:12px; padding:16px; color:#cfe0ef; min-height:76px; }
    footer { color:var(--muted); margin-top:22px; font-size:.9rem; }
  </style>
</head>
<body><main>
  <div class="eyebrow">FHIR · RAG · Guardrails</div>
  <h1>Healthcare Evidence Agent</h1>
  <p class="lead">A portfolio-grade demonstration of governed AI: paginated FHIR ingestion, freshness-aware deduplication, vector retrieval, source citations, and medical-safety controls.</p>
  <section class="grid">
    <div class="card"><strong>Grounded</strong>Every response carries auditable evidence citations.</div>
    <div class="card"><strong>Defensive</strong>Prompt injection and personal medical advice are blocked.</div>
    <div class="card"><strong>Deployable</strong>FastAPI, Docker, PostgreSQL, pgvector, and optional LangChain.</div>
  </section>
  <form id="query-form">
    <label for="question"><strong>Ask the synthetic evidence set</strong></label>
    <textarea id="question" maxlength="2000">What evidence discusses A1C screening?</textarea>
    <button type="submit">Run grounded query</button>
    <pre id="result">Loading synthetic demo data…</pre>
  </form>
  <footer>Educational demo only. No PHI. No medical advice.</footer>
</main>
<script>
const result = document.getElementById('result');
fetch('/v1/demo/load', {method:'POST'}).then(() => result.textContent='Demo ready. Ask a question.');
document.getElementById('query-form').addEventListener('submit', async (event) => {
  event.preventDefault(); result.textContent='Retrieving grounded evidence…';
  const response = await fetch('/v1/query', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question:document.getElementById('question').value, top_k:3})});
  const data = await response.json();
  result.textContent = data.answer + '\n\nSources:\n' + (data.citations || []).map((c,i)=>`[${i+1}] ${c.title} — ${c.source_url}`).join('\n') + '\n\n' + data.disclaimer;
});
</script></body></html>"""
