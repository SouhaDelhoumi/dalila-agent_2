{{-- Back-office « Agent Dalila » : sans framework, appels vers AgentAdminController::proxy --}}
@extends('layouts.app')   {{-- adaptez au layout de votre back-office --}}
@section('content')
<div class="container" id="agent-admin">
  <h2>Agent Dalila — administration</h2>
  <section><h3>Réglages</h3>
    <label>Moteur d'IA <select id="s-llm"><option>gemini</option><option>ollama</option><option>none</option></select></label>
    <label>Reconnaissance vocale <select id="s-stt"><option>browser</option><option>azure</option><option>whisper_local</option></select></label>
    <label>Synthèse vocale <select id="s-tts"><option>browser</option><option>azure</option></select></label>
    <div id="s-langs"></div><button id="s-save">Enregistrer</button>
  </section>
  <section><h3>Questions non comprises / mal notées</h3><table id="t-un" class="table"></table></section>
  <section><h3>Apprentissage <button id="b-learn">Lancer maintenant</button></h3><table id="t-jr" class="table"></table></section>
  <section><h3>Sources web <button id="b-refresh">Relire toutes</button></h3>
    <input id="n-src" placeholder="source (ex. apii)"><input id="n-url" placeholder="https://…"><button id="b-add">Ajouter</button>
    <table id="t-src" class="table"></table></section>
</div>
<script>
const B = @json(url('/parametres-carte/agent/proxy/')), H = {'X-CSRF-TOKEN': @json(csrf_token()), 'Content-Type': 'application/json', 'Accept': 'application/json'};
const api = (m, p, d) => fetch(B + p + (m === 'GET' && d ? '?' + new URLSearchParams(d) : ''), {method: m, headers: H, body: m === 'GET' ? undefined : JSON.stringify(d || {})}).then(r => r.json());
const cell = (t) => { const td = document.createElement('td'); td.textContent = t == null ? '' : t; return td; };
function fill(tbl, rows, cols, extra) { tbl.innerHTML = ''; rows.forEach(r => { const tr = document.createElement('tr'); cols.forEach(c => tr.appendChild(cell(r[c]))); if (extra) tr.appendChild(extra(r)); tbl.appendChild(tr); }); }
async function load() {
  const st = await api('GET', 'settings'); document.getElementById('s-llm').value = st.llm_provider; document.getElementById('s-stt').value = st.stt_provider; document.getElementById('s-tts').value = st.tts_provider;
  const box = document.getElementById('s-langs'); box.innerHTML = ''; st.langues_disponibles.forEach(l => { const c = document.createElement('input'); c.type = 'checkbox'; c.value = l; c.checked = st.active_langs.includes(l); c.disabled = l === 'fr'; const lb = document.createElement('label'); lb.append(c, ' ' + l + ' '); box.appendChild(lb); });
  fill(document.getElementById('t-un'), await api('GET', 'unanswered'), ['id', 'lang', 'question', 'avis']);
  fill(document.getElementById('t-jr'), await api('GET', 'learning/journal'), ['id', 'label', 'concept_id', 'nb_sessions', 'status', 'version_publiee'], r => { const td = document.createElement('td'); if (r.status === 'publie') { const b = document.createElement('button'); b.textContent = 'Annuler'; b.onclick = async () => { await api('POST', 'learning/' + r.id + '/rollback'); load(); }; td.appendChild(b); } return td; });
  fill(document.getElementById('t-src'), await api('GET', 'sources'), ['source', 'url', 'nb', 'statut', 'dernier_succes', 'erreur'], r => { const td = document.createElement('td'); const b = document.createElement('button'); b.textContent = 'Supprimer'; b.onclick = async () => { await api('DELETE', 'sources/' + r.id); load(); }; td.appendChild(b); return td; });
}
document.getElementById('s-save').onclick = async () => { await api('PUT', 'settings', {llm_provider: s_llm.value, stt_provider: s_stt.value, tts_provider: s_tts.value, active_langs: [...document.querySelectorAll('#s-langs input:checked')].map(i => i.value).concat(['fr']).filter((v, i, a) => a.indexOf(v) === i)}); load(); };
document.getElementById('b-learn').onclick = async () => { await api('POST', 'learning/run'); load(); };
document.getElementById('b-refresh').onclick = async () => { await api('POST', 'sources/refresh'); load(); };
document.getElementById('b-add').onclick = async () => { await api('POST', 'sources', {source: document.getElementById('n-src').value, url: document.getElementById('n-url').value}); load(); };
load();
</script>
@endsection
