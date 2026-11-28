/*
 * Widget Dalila : texte + voix, 8 langues, RTL automatique.
 * Aucune dépendance. Le navigateur ne parle qu'à Laravel (/carte/chatbot/*), jamais au service Python.
 *
 * Intégration : voir resources/views/carte/partials/dalila_widget.blade.php
 * Événements émis pour votre carte existante (à écouter avec window.addEventListener) :
 *    'dalila:open-zone' {detail:{id}}   'dalila:open-lot' {detail:{id}}   'dalila:action' {detail:{...}}
 */
(function () {
  'use strict';
  const CFG = window.DALILA_CFG;
  const LANGS = {
    tn: {name: 'تونسي',   speech: 'ar-TN', rtl: true},  fr: {name: 'Français', speech: 'fr-FR', rtl: false},
    en: {name: 'English', speech: 'en-US', rtl: false}, ar: {name: 'العربية', speech: 'ar-SA', rtl: true},
    dz: {name: 'جزائري',  speech: 'ar-DZ', rtl: true},  ly: {name: 'ليبي',    speech: 'ar-LY', rtl: true},
    de: {name: 'Deutsch', speech: 'de-DE', rtl: false}, tr: {name: 'Türkçe',  speech: 'tr-TR', rtl: false},
  };
  const UI = {  // textes de l'interface (le contenu des réponses vient du service)
    fr: {ph: 'Écrivez votre question…', send: 'Envoyer', mic: 'Parler', speak: 'Lecture à voix haute', conv: 'Conversation vocale', stop: 'Arrêter',
         consent: "Le micro sert uniquement à transcrire votre voix. L'audio n'est pas conservé. Continuer ?", useful: 'Utile', notuseful: 'Pas utile', hello: "Bonjour, je suis Dalila, l'assistante de l'AFI. Comment puis-je vous aider ?", nomic: 'Micro indisponible : écrivez votre question.'},
    en: {ph: 'Type your question…', send: 'Send', mic: 'Speak', speak: 'Read aloud', conv: 'Voice conversation', stop: 'Stop',
         consent: 'The microphone is only used to transcribe your voice. Audio is not stored. Continue?', useful: 'Helpful', notuseful: 'Not helpful', hello: "Hello, I'm Dalila, AFI's assistant. How can I help?", nomic: 'Microphone unavailable: please type.'},
    ar: {ph: 'اكتب سؤالك…', send: 'إرسال', mic: 'تحدث', speak: 'قراءة بصوت عال', conv: 'محادثة صوتية', stop: 'إيقاف',
         consent: 'يُستعمل الميكروفون لتحويل صوتك إلى نص فقط ولا يتم حفظ التسجيل. المتابعة؟', useful: 'مفيد', notuseful: 'غير مفيد', hello: 'مرحبا، أنا دليلة، مساعدة الوكالة العقارية الصناعية. كيف أساعدك؟', nomic: 'الميكروفون غير متاح: اكتب سؤالك.'},
    de: {ph: 'Ihre Frage…', send: 'Senden', mic: 'Sprechen', speak: 'Vorlesen', conv: 'Sprachdialog', stop: 'Stopp',
         consent: 'Das Mikrofon dient nur der Transkription. Audio wird nicht gespeichert. Fortfahren?', useful: 'Hilfreich', notuseful: 'Nicht hilfreich', hello: 'Hallo, ich bin Dalila, die Assistentin der AFI. Wie kann ich helfen?', nomic: 'Mikrofon nicht verfügbar.'},
    tr: {ph: 'Sorunuzu yazın…', send: 'Gönder', mic: 'Konuş', speak: 'Sesli oku', conv: 'Sesli sohbet', stop: 'Durdur',
         consent: 'Mikrofon yalnızca sesinizi yazıya çevirmek için kullanılır. Ses kaydedilmez. Devam?', useful: 'Faydalı', notuseful: 'Faydasız', hello: "Merhaba, ben Dalila, AFI asistanı. Nasıl yardımcı olabilirim?", nomic: 'Mikrofon kullanılamıyor.'},
  };
  UI.tn = Object.assign({}, UI.ar, {hello: 'مرحبا، أنا دليلة، مساعدة الوكالة العقارية الصناعية. كيفاش نجم نعاونك؟', ph: 'اكتب سؤالك…'});
  UI.dz = UI.ly = UI.tn;
  const ui = () => UI[state.lang] || UI.fr;

  const state = {lang: CFG.lang || 'fr', history: [], speaking: false, continuous: false, audio: null,
                 listening: false, silent: 0, lastScript: 'latn', micConsent: false, sttBrowserOnly: false};
  const $ = (s, r) => (r || document).querySelector(s);
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };

  // ------------------------------------------------------------------ interface
  const root = $('#dalila-root');
  root.innerHTML = '';
  const head = el('div', 'dl-head');
  const avatar = el('img', 'dl-avatar'); avatar.src = CFG.avatar; avatar.alt = 'Dalila';
  const sel = el('select', 'dl-lang'); sel.setAttribute('aria-label', 'Language');
  (CFG.langs || Object.keys(LANGS)).forEach(k => { const o = el('option', null, LANGS[k].name); o.value = k; sel.appendChild(o); });
  sel.value = state.lang;
  head.append(avatar, el('strong', null, 'Dalila'), sel);
  const log = el('div', 'dl-log'); log.setAttribute('aria-live', 'polite');
  const bar = el('div', 'dl-bar');
  const input = el('input', 'dl-input'); input.maxLength = 500;
  const btnSend = el('button', 'dl-btn'); btnSend.type = 'button';
  const btnMic = el('button', 'dl-btn dl-mic'); btnMic.type = 'button'; btnMic.textContent = '🎤';
  const btnSpeak = el('button', 'dl-btn'); btnSpeak.type = 'button'; btnSpeak.textContent = '🔊'; btnSpeak.setAttribute('aria-pressed', 'false');
  const btnConv = el('button', 'dl-btn'); btnConv.type = 'button'; btnConv.textContent = '🗣️'; btnConv.setAttribute('aria-pressed', 'false');
  bar.append(input, btnMic, btnSpeak, btnConv, btnSend);
  root.append(head, log, bar);

  function applyLang(lang) {
    state.lang = lang; const L = LANGS[lang];
    root.dir = L.rtl ? 'rtl' : 'ltr'; root.lang = lang;
    input.placeholder = ui().ph; btnSend.textContent = ui().send;
    btnMic.title = ui().mic; btnSpeak.title = ui().speak; btnConv.title = ui().conv;
  }
  sel.addEventListener('change', () => applyLang(sel.value));
  applyLang(state.lang);
  bubble('bot', ui().hello, {lang: state.lang});

  // ------------------------------------------------------------------ rendu d'une réponse (XSS-safe : textContent partout)
  const TAG = /\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]/g;
  function bubble(who, text, meta) {
    const b = el('div', 'dl-msg dl-' + who);
    if (meta && meta.lang && LANGS[meta.lang]) b.dir = LANGS[meta.lang].rtl ? 'rtl' : 'ltr';
    let last = 0, m; const choices = [];
    TAG.lastIndex = 0;
    while ((m = TAG.exec(text)) !== null) {
      b.appendChild(document.createTextNode(text.slice(last, m.index))); last = TAG.lastIndex;
      const [kind, body] = [m[1], m[2]]; const i = body.indexOf(':');
      if (kind === 'CHOIX') { choices.push(body); continue; }
      const id = i < 0 ? body : body.slice(0, i), label = i < 0 ? body : body.slice(i + 1);
      if (kind === 'PDF') { const a = el('a', 'dl-pdf', label); a.href = id; a.target = '_blank'; a.rel = 'noopener'; b.appendChild(a); continue; }
      const chip = el('button', 'dl-chip', label); chip.type = 'button';
      chip.addEventListener('click', () => window.dispatchEvent(new CustomEvent(kind === 'ZONE' ? 'dalila:open-zone' : 'dalila:open-lot', {detail: {id: id}})));
      b.appendChild(chip);
    }
    b.appendChild(document.createTextNode(text.slice(last)));
    if (choices.length) { const row = el('div', 'dl-choices'); choices.forEach(c => { const x = el('button', 'dl-choice', c); x.type = 'button'; x.addEventListener('click', () => { row.remove(); send(c); }); row.appendChild(x); }); b.appendChild(row); }
    if (who === 'bot' && meta && meta.log_id) {
      const fb = el('div', 'dl-fb');
      [[true, ui().useful, '👍'], [false, ui().notuseful, '👎']].forEach(([v, t, i]) => { const x = el('button', 'dl-fbb', i); x.title = t; x.type = 'button';
        x.addEventListener('click', () => { post(CFG.feedbackUrl, {log_id: meta.log_id, utile: v}); fb.remove(); }); fb.appendChild(x); });
      b.appendChild(fb);
    }
    log.appendChild(b); log.scrollTop = log.scrollHeight; return b;
  }

  // ------------------------------------------------------------------ réseau
  function post(url, data, isForm) {
    return fetch(url, {method: 'POST', credentials: 'same-origin',
      headers: Object.assign({'X-CSRF-TOKEN': CFG.csrf, 'Accept': 'application/json'}, isForm ? {} : {'Content-Type': 'application/json'}),
      body: isForm ? data : JSON.stringify(data)});
  }

  async function send(text) {
    text = (text || '').trim().slice(0, 500); if (!text) return;
    input.value = ''; bubble('user', text);
    const wait = bubble('bot', '…');
    state.history.push({role: 'user', content: text});
    try {
      const r = await post(CFG.chatUrl, {message: text, lang: state.lang, history: state.history.slice(-20), contexte: (window.DALILA_CONTEXT ? window.DALILA_CONTEXT() : {})});
      const d = await r.json(); wait.remove();
      const msg = d.message || d.reply || '';
      bubble('bot', msg, d);
      state.history.push({role: 'assistant', content: msg});
      state.lastScript = d.script || 'latn';
      if (d.lang && LANGS[d.lang] && d.lang !== state.lang) { sel.value = d.lang; applyLang(d.lang); }   // la langue détectée suit le visiteur
      if (d.action) window.dispatchEvent(new CustomEvent('dalila:action', {detail: d.action}));
      if (state.speaking || state.continuous) await speak(msg, d.lang || state.lang, d.script || 'latn');
      if (state.continuous) listen();
    } catch (e) { wait.remove(); bubble('bot', '⚠️ ' + (CFG.offline || 'Service momentanément indisponible, réessayez.')); }
  }

  // ------------------------------------------------------------------ voix : synthèse
  function stopAudio() { if (state.audio) { state.audio.pause(); state.audio = null; } if (window.speechSynthesis) speechSynthesis.cancel(); }
  async function speak(text, lang, script) {
    stopAudio();
    try {
      const r = await post(CFG.ttsUrl, {text: text, lang: lang, script: script});
      if (r.ok) {                                                   // voix du serveur (mp3)
        const url = URL.createObjectURL(await r.blob()); state.audio = new Audio(url);
        await new Promise(res => { state.audio.onended = res; state.audio.onerror = res; state.audio.play().catch(res); });
        URL.revokeObjectURL(url); return;
      }
      const j = await r.json().catch(() => ({}));                  // repli : voix du navigateur (BNF4)
      return browserSpeak(j.text || text.replace(TAG, ''), j.voice || LANGS[lang].speech);
    } catch (e) { return browserSpeak(text.replace(TAG, ''), LANGS[lang].speech); }
  }
  function browserSpeak(text, voiceLang) {
    return new Promise(res => {
      if (!window.speechSynthesis) return res();
      const u = new SpeechSynthesisUtterance(text); u.lang = voiceLang; u.onend = u.onerror = res; speechSynthesis.speak(u);
    });
  }

  // ------------------------------------------------------------------ voix : reconnaissance
  function consent() {
    if (state.micConsent || sessionStorage.getItem('dalila_mic') === '1') { state.micConsent = true; return true; }
    state.micConsent = window.confirm(ui().consent);
    if (state.micConsent) sessionStorage.setItem('dalila_mic', '1');
    return state.micConsent;
  }
  function setListening(v) { state.listening = v; btnMic.classList.toggle('dl-on', v); btnMic.textContent = v ? '⏹' : '🎤'; }

  function listen() {
    if (state.listening) { stopListening(); return; }
    if (!consent()) { state.continuous = false; return; }
    stopAudio();
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if ((CFG.sttMode === 'browser' || state.sttBrowserOnly) && SR) return browserListen(SR);
    return serverListen(SR);
  }
  let rec = null, mediaRec = null;
  function stopListening() { try { rec && rec.stop(); } catch (e) {} try { mediaRec && mediaRec.state !== 'inactive' && mediaRec.stop(); } catch (e) {} setListening(false); }

  function browserListen(SR) {
    rec = new SR(); rec.lang = LANGS[state.lang].speech; rec.interimResults = false; rec.maxAlternatives = 1;
    let got = false; setListening(true);
    rec.onresult = e => { got = true; state.silent = 0; send(e.results[0][0].transcript); };
    rec.onerror = () => { setListening(false); if (state.continuous) endContinuous(); };
    rec.onend = () => { setListening(false); if (!got && state.continuous && ++state.silent < 3) listen(); else if (!got) endContinuous(); };
    rec.start();
  }
  async function serverListen(SR) {
    if (!navigator.mediaDevices || !window.MediaRecorder) { if (SR) { state.sttBrowserOnly = true; return browserListen(SR); } bubble('bot', ui().nomic); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({audio: true});
      const chunks = []; mediaRec = new MediaRecorder(stream); setListening(true);
      mediaRec.ondataavailable = e => chunks.push(e.data);
      mediaRec.onstop = async () => {
        stream.getTracks().forEach(t => t.stop()); setListening(false);
        const fd = new FormData(); fd.append('audio', new Blob(chunks, {type: mediaRec.mimeType}), 'voice'); fd.append('lang', state.lang);
        const r = await post(CFG.sttUrl, fd, true); const j = await r.json().catch(() => ({}));
        if (r.ok && j.text) { state.silent = 0; send(j.text); }
        else if (j.fallback === 'browser' && SR) { state.sttBrowserOnly = true; browserListen(SR); }   // BNF4 : le navigateur prend le relais
        else if (state.continuous && ++state.silent < 3) listen(); else endContinuous();
      };
      mediaRec.start(); setTimeout(() => { if (mediaRec && mediaRec.state === 'recording') mediaRec.stop(); }, 12000);   // 12 s max
    } catch (e) { setListening(false); bubble('bot', ui().nomic); }
  }
  function endContinuous() { state.continuous = false; btnConv.classList.remove('dl-on'); btnConv.setAttribute('aria-pressed', 'false'); }

  // ------------------------------------------------------------------ événements
  btnSend.addEventListener('click', () => send(input.value));
  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(input.value); });
  btnMic.addEventListener('click', listen);
  btnSpeak.addEventListener('click', () => { state.speaking = !state.speaking; btnSpeak.classList.toggle('dl-on', state.speaking); btnSpeak.setAttribute('aria-pressed', String(state.speaking)); if (!state.speaking) stopAudio(); });
  btnConv.addEventListener('click', () => {                          // BF13 : conversation vocale continue
    if (state.continuous) { endContinuous(); stopListening(); stopAudio(); return; }
    state.continuous = true; state.silent = 0; btnConv.classList.add('dl-on'); btnConv.setAttribute('aria-pressed', 'true'); listen();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { endContinuous(); stopListening(); stopAudio(); } });
})();
