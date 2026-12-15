(() => {
  const $ = id => document.getElementById(id);
  const { t, getLang, setLang, applyStaticTranslations } = window.I18N;

  let selectedReference = '';
  let analyzedReference = '';
  let pendingSuggestedPlan = null;
  let assistantTasks = {};
  let assistantBusy = false;
  let active = localStorage.getItem('studio.active');
  let shown = null;
  let rendered = null;
  let plan = null;
  let series = [];
  let editing = null;
  let health = null;
  let busy = false;
  let suggestionStarted = Number(localStorage.getItem('studio.suggestionStarted')) || 0;

  function statusLabel(code) {
    const map = {
      queued: 'statusQueued',
      drafting: 'statusDrafting',
      review: 'statusReview',
      rendering: 'statusRendering',
      done: 'statusDone',
      error: 'statusError',
    };
    return map[code] ? t(map[code]) : code;
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('studio.theme', theme);
    $('themeToggle').textContent = theme === 'dark' ? t('themeLight') : t('themeDark');
  }

  $('themeToggle').onclick = () => {
    applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  };

  document.querySelectorAll('[data-lang-btn]').forEach(btn => {
    btn.onclick = () => setLang(btn.dataset.langBtn);
  });

  $('previewText').addEventListener('input', () => {
    $('previewText').dataset.dirty = '1';
  });

  async function api(url, body, method = 'POST') {
    const opts = body !== undefined
      ? { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : { method: method === 'POST' ? 'GET' : method };
    const r = await fetch(url, opts);
    let d;
    try {
      d = await r.json();
    } catch {
      throw Error(t('errNoServer'));
    }
    if (!r.ok) {
      throw Error(typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail));
    }
    return d;
  }

  function fail(e) {
    $('error').textContent = e.message || String(e);
  }

  function selectJob(id) {
    active = id;
    localStorage.setItem('studio.active', id);
    shown = null;
    rendered = null;
    $('result').replaceChildren();
    $('previews').replaceChildren();
    $('error').textContent = '';
    poll();
    $('status').scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  function mode() {
    const val = $('engine').value;
    const cloud = val === 'huggingface';
    $('cloud').hidden = !cloud;
    $('voicePanel').hidden = cloud;
    $('localFields').hidden = cloud;
    $('start').textContent = cloud ? t('startCloudBtn') : t('startLocalBtn');
    if (val === 'local_video') {
      $('engineNote').textContent = t('engineNoteLocalVideo');
    } else if (cloud) {
      $('engineNote').textContent = t('engineNoteCloud');
    } else {
      $('engineNote').textContent = t('engineNoteLocal');
    }
  }
  $('engine').onchange = mode;

  async function loadVoices() {
    try {
      const data = await api('/api/voices');
      const current = $('voiceId').value || 'piper';
      $('voiceId').replaceChildren();
      const locals = data.local || [];
      if (locals.length) {
        for (const v of locals) {
          const base = v.default ? t('voiceLocalDefault') : v.file.replace(/\.onnx$/, '');
          const label = base + (v.ready ? t('voiceLocalReady') : t('voiceLocalMissing'));
          $('voiceId').add(new Option(label, v.id));
        }
      } else {
        $('voiceId').add(new Option(t('voiceLocalNotInstalled'), 'piper'));
      }
      const onlineLabels = {
        'tr-TR-EmelNeural': t('voiceOnlineEmel'),
        'tr-TR-AhmetNeural': t('voiceOnlineAhmet'),
        'en-US-AndrewMultilingualNeural': t('voiceOnlineAndrew'),
        'en-US-BrianMultilingualNeural': t('voiceOnlineBrian'),
        'en-US-AvaMultilingualNeural': t('voiceOnlineAva'),
        'en-US-EmmaMultilingualNeural': t('voiceOnlineEmma'),
      };
      for (const id of data.online || []) {
        $('voiceId').add(new Option(onlineLabels[id] || id, id));
      }
      if ([...$('voiceId').options].some(o => o.value === current)) {
        $('voiceId').value = current;
      }
      voiceOptions();
    } catch {}
  }

  async function loadSeries(id) {
    series = await api('/api/series');
    const prev = id || $('series').value || 'custom';
    $('series').replaceChildren(new Option(t('seriesCustom'), 'custom'));
    for (const s of series) {
      $('series').add(new Option(s.name, s.id));
    }
    if ([...$('series').options].some(o => o.value === prev)) {
      $('series').value = prev;
    }
    $('series').onchange();
  }

  $('series').onchange = () => {
    const s = series.find(item => item.id === $('series').value);
    $('editSeries').hidden = !s;
    $('deleteSeries').hidden = !s;
    if (s) $('style').value = s.style;
  };

  function openSeriesEditor(s) {
    editing = s?.id || null;
    $('seriesEditor').hidden = false;
    $('seriesName').value = s?.name || '';
    $('seriesDescription').value = s?.description || '';
    $('seriesStyle').value = s?.style || $('style').value;
    $('seriesHeading').textContent = s ? t('seriesHeadingEdit') : t('seriesHeadingNew');
    $('seriesName').focus();
  }

  $('newSeries').onclick = () => openSeriesEditor(null);
  $('editSeries').onclick = () => openSeriesEditor(series.find(s => s.id === $('series').value));

  $('deleteSeries').onclick = async () => {
    const s = series.find(item => item.id === $('series').value);
    if (!s || !confirm(t('confirmDeleteSeries', { name: s.name }))) return;
    try {
      await api('/api/series/' + s.id, undefined, 'DELETE');
      await loadSeries('custom');
    } catch (e) {
      fail(e);
    }
  };

  $('closeSeries').onclick = () => { $('seriesEditor').hidden = true; };

  $('seriesForm').onsubmit = async e => {
    e.preventDefault();
    try {
      const s = await api('/api/series' + (editing ? '/' + editing : ''), {
        name: $('seriesName').value.trim(),
        description: $('seriesDescription').value,
        style: $('seriesStyle').value.trim(),
      }, editing ? 'PUT' : 'POST');
      await loadSeries(s.id);
      $('seriesEditor').hidden = true;
    } catch (e) {
      fail(e);
    }
  };

  $('form').onsubmit = async e => {
    e.preventDefault();
    $('error').textContent = '';
    $('start').disabled = true;
    try {
      const engine = $('engine').value;
      const cloud = engine === 'huggingface';
      if (cloud && !$('consent').checked) throw Error(t('errCloudConsent'));
      if (cloud && !health?.cloud_ready) throw Error(t('errCloudToken'));
      if (!cloud && health?.ollama?.error) throw Error(t('errOllamaDown'));
      if (engine === 'local_video' && health && !health.ltx_ready) {
        throw Error(t('errLtxMissing'));
      }
      const j = await api('/api/jobs', {
        series: $('series').value,
        topic: $('topic').value,
        age: $('age').value,
        seconds: Number($('seconds').value),
        title: $('title').value,
        style: $('style').value,
        engine,
        cloud_consent: $('consent').checked,
        reference_id: selectedReference,
        voice_id: cloud ? 'piper' : $('voiceId').value,
        voice_rate: Number($('voiceRate').value),
        voice_consent: $('voiceConsent').checked,
        seed: Number($('seed').value) || 42,
        suggested_plan: pendingSuggestedPlan,
      });
      pendingSuggestedPlan = null;
      selectJob(j.id);
      await loadHistory();
    } catch (e) {
      fail(e);
    } finally {
      $('start').disabled = false;
    }
  };

  function drawScenes() {
    if (!plan) return;
    const root = $('scenes');
    root.replaceChildren();
    plan.scenes.forEach((s, i) => {
      const card = document.createElement('div');
      card.className = 'scene';
      const head = document.createElement('div');
      head.className = 'scene-head';
      const heading = document.createElement('h3');
      heading.textContent = t('scenePrefix') + (i + 1);
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'danger';
      del.style.padding = '5px 10px';
      del.textContent = t('removeBtn');
      del.disabled = plan.scenes.length === 1;
      del.onclick = () => { plan.scenes.splice(i, 1); drawScenes(); };
      head.append(heading, del);
      card.append(head);

      for (const [key, label] of [
        ['narration', t('narrationLabel')],
        ['image_prompt', t('imagePromptLabel')],
        ['motion_prompt', t('motionPromptLabel')],
      ]) {
        const l = document.createElement('label');
        const ta = document.createElement('textarea');
        ta.id = 'scene-' + i + '-' + key;
        l.htmlFor = ta.id;
        l.textContent = label;
        ta.value = s[key] || '';
        ta.maxLength = 1800;
        ta.oninput = () => { s[key] = ta.value; };
        card.append(l, ta);
      }
      root.append(card);
    });
    $('addScene').disabled = plan.scenes.length >= 8;
  }

  $('addScene').onclick = () => {
    if (!plan) return;
    plan.scenes.push({ narration: '', image_prompt: '', motion_prompt: 'Subtle natural movement, steady camera.' });
    drawScenes();
  };

  $('approve').onclick = async () => {
    $('approve').disabled = true;
    $('error').textContent = '';
    try {
      plan.title = $('planTitle').value;
      plan.character_guide = $('guide').value;
      const chosenEngine = $('reviewEngine').value;
      if (chosenEngine === 'local_video' && health && !health.ltx_ready) {
        throw Error(t('errLtxMissingReview'));
      }
      await api('/api/jobs/' + active + '/approve', {
        plan,
        reviewed: $('checked').checked,
        voice_id: $('voiceId').value,
        voice_rate: Number($('voiceRate').value),
        voice_consent: $('voiceConsent').checked,
        engine: chosenEngine,
      });
      await poll();
      await loadHistory();
    } catch (e) {
      fail(e);
    } finally {
      $('approve').disabled = false;
    }
  };

  async function poll() {
    if (!active || busy) return;
    busy = true;
    const id = active;
    try {
      const j = await api('/api/jobs/' + id);
      if (id !== active) return;
      $('empty').hidden = true;
      $('status').textContent = statusLabel(j.status) + ' · ' + j.message;
      const running = ['queued', 'drafting', 'rendering'].includes(j.status);
      $('activity').hidden = !running;
      if (running && j.created_at) {
        const secs = Math.max(0, Math.floor(Date.now() / 1000 - j.created_at));
        $('elapsed').textContent = t('elapsedFmt', { m: Math.floor(secs / 60), s: secs % 60 });
      } else {
        $('elapsed').textContent = '';
      }
      $('retry').hidden = j.status !== 'error' || j.spec.engine === 'huggingface';
      $('review').hidden = j.status !== 'review';
      $('log').hidden = !(j.events?.length);
      $('downloadLog').href = '/api/jobs/' + id + '/files/production.log';
      $('events').replaceChildren();
      const locale = getLang() === 'tr' ? 'tr-TR' : 'en-US';
      for (const event of j.events || []) {
        const li = document.createElement('li');
        li.textContent = new Date(event.time * 1000).toLocaleTimeString(locale) + ' · ' + event.message;
        $('events').append(li);
      }
      if (j.status === 'review' && shown !== id) {
        plan = structuredClone(j.plan);
        $('voiceId').value = j.spec.voice_id || 'piper';
        $('voiceRate').value = String(j.spec.voice_rate || 0);
        $('voiceConsent').checked = !!j.spec.voice_consent;
        $('reviewEngine').value = j.spec.engine === 'local_video' ? 'local_video' : 'local';
        voiceOptions();
        $('planTitle').value = plan.title;
        $('guide').value = plan.character_guide;
        $('checked').checked = false;
        drawScenes();
        shown = id;
      }
      const pics = await api('/api/jobs/' + id + '/previews');
      if (id !== active) return;
      for (const name of pics) {
        if ([...$('previews').children].some(el => el.dataset.name === name)) continue;
        const img = document.createElement('img');
        img.dataset.name = name;
        img.alt = t('sceneAlt') + (Number(name.slice(6, 8)) + 1);
        img.src = '/api/jobs/' + id + '/files/' + name;
        $('previews').append(img);
      }
      if (j.status === 'done' && rendered !== id) {
        rendered = id;
        $('result').replaceChildren();
        const v = document.createElement('video');
        v.controls = true;
        v.src = '/api/jobs/' + id + '/files/final.mp4';
        const dl = document.createElement('div');
        dl.className = 'downloads';
        const files = j.spec.engine === 'huggingface'
          ? ['final.mp4', 'settings.json']
          : ['final.mp4', 'script.md', 'captions.srt', 'scenes.json', 'prompts.md', 'voice.wav'];
        for (const name of files) {
          const a = document.createElement('a');
          a.href = '/api/jobs/' + id + '/files/' + name;
          a.textContent = name + ' ↓';
          a.download = name;
          dl.append(a);
        }
        $('result').append(v, dl);
        loadHistory();
      }
    } catch (e) {
      fail(e);
    } finally {
      busy = false;
    }
  }

  async function loadHistory() {
    try {
      const list = await api('/api/jobs');
      $('history').replaceChildren();
      if (!list.length) {
        const emptyEl = document.createElement('small');
        emptyEl.className = 'muted';
        emptyEl.textContent = t('noJobs');
        $('history').append(emptyEl);
        return;
      }
      for (const j of list) {
        const row = document.createElement('div');
        row.className = 'history-item';
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'open-btn';
        b.textContent = (j.plan?.title || j.spec.title || j.spec.topic) + ' · ' + statusLabel(j.status);
        b.onclick = () => selectJob(j.id);
        row.append(b);
        if (!['queued', 'drafting', 'rendering'].includes(j.status)) {
          const del = document.createElement('button');
          del.type = 'button';
          del.className = 'danger del-btn';
          del.title = t('deleteJobTitle');
          del.textContent = '×';
          del.onclick = async () => {
            if (!confirm(t('confirmDeleteJob'))) return;
            try {
              await api('/api/jobs/' + j.id, undefined, 'DELETE');
              if (active === j.id) {
                active = null;
                localStorage.removeItem('studio.active');
                $('empty').hidden = false;
                $('result').replaceChildren();
                $('previews').replaceChildren();
                $('review').hidden = true;
                $('log').hidden = true;
                $('status').textContent = t('initialStatus');
              }
              await loadHistory();
            } catch (e) {
              fail(e);
            }
          };
          row.append(del);
        }
        $('history').append(row);
      }
    } catch (e) {
      fail(e);
    }
  }

  function addPill(text, ok) {
    const span = document.createElement('span');
    span.className = 'pill ' + (ok ? 'ok' : 'warn');
    const dot = document.createElement('span');
    dot.className = 'dot';
    span.append(dot, document.createTextNode(text));
    $('servicePills').append(span);
  }

  function renderReadiness() {
    if (!health) return;
    $('servicePills').replaceChildren();
    addPill(health.ollama?.error ? t('pillOllamaOff') : (health.llm_ready ? t('pillLlmOk') : t('pillLlmMissing')), !health.ollama?.error && health.llm_ready);
    addPill(health.comfyui?.error ? t('pillComfyOff') : (health.checkpoint_ready ? t('pillImageOk') : t('pillImageMissing')), !health.comfyui?.error && health.checkpoint_ready);
    addPill(health.ltx_ready ? t('pillLtxOk') : t('pillLtxOpt'), health.ltx_ready);
    addPill(health.voice_ready ? t('pillVoiceOk') : t('pillVoiceMissing'), health.voice_ready);
    addPill(health.vision_ready ? t('pillVisionOk') : t('pillVisionOpt'), health.vision_ready);
    addPill(health.whisper_ready ? t('pillWhisperOk') : t('pillWhisperOpt'), health.whisper_ready);

    const hasCloudOpt = [...$('engine').options].some(o => o.value === 'huggingface');
    if (health.cloud_enabled && !hasCloudOpt) {
      $('engine').add(new Option(t('engineCloud'), 'huggingface'));
    } else if (health.cloud_enabled && hasCloudOpt) {
      const opt = [...$('engine').options].find(o => o.value === 'huggingface');
      if (opt) opt.textContent = t('engineCloud');
    } else if (!health.cloud_enabled && hasCloudOpt) {
      if ($('engine').value === 'huggingface') { $('engine').value = 'local'; mode(); }
      [...$('engine').options].find(o => o.value === 'huggingface')?.remove();
    }

    const missing = [];
    if (!health.ollama?.error && !health.llm_ready) missing.push(`LLM (${health.model})`);
    if (!health.comfyui?.error && !health.checkpoint_ready) missing.push(`Image (${health.checkpoint})`);
    if (!health.voice_ready) missing.push(t('missingVoice'));
    if (!health.comfyui?.error && !health.ltx_ready) missing.push(t('missingLtx'));
    if (!health.ollama?.error && !health.vision_ready) missing.push(`Vision (${health.vision_model})`);
    if (!health.whisper_ready) missing.push(t('missingWhisper'));
    $('setupGuide').hidden = missing.length === 0;
    if (missing.length) {
      $('setupText').textContent = t('setupMissingPrefix') + missing.join(', ') + '.';
    }
  }

  async function readiness() {
    try {
      health = await api('/api/health');
      renderReadiness();
    } catch {
      $('servicePills').replaceChildren();
      addPill(t('pillServerOff'), false);
    }
  }

  $('retry').onclick = async () => {
    $('retry').disabled = true;
    try {
      await api('/api/jobs/' + active + '/retry', {});
      $('previews').replaceChildren();
      await poll();
      await loadHistory();
    } catch (e) {
      fail(e);
    } finally {
      $('retry').disabled = false;
    }
  };
  $('refresh').onclick = loadHistory;

  function voiceOptions() {
    const val = $('voiceId').value || 'piper';
    $('voiceConsentLabel').hidden = val === 'piper' || val.startsWith('piper:');
    $('voiceAudio').hidden = true;
    $('voiceStatus').textContent = '';
  }
  $('voiceId').onchange = voiceOptions;
  $('voiceRate').onchange = () => { $('voiceAudio').hidden = true; };

  function beginAssist(kind, task) {
    if (kind === 'reference') $('analyzeRef').disabled = true;
    assistantTasks[kind] = task.id;
    localStorage.setItem('studio.assistantTasks', JSON.stringify(assistantTasks));
    pollAssist();
  }

  async function uploadLocalReference(file) {
    if (!file) return;
    if (file.size > 60 * 1024 * 1024) {
      $('refStatus').textContent = t('errFileTooBig');
      return;
    }
    $('analyzeRef').disabled = true;
    $('refStatus').textContent = t('uploadingRef');
    try {
      const r = await fetch('/api/references/upload', { method: 'POST', body: file });
      const task = await r.json();
      if (!r.ok) throw Error(typeof task.detail === 'string' ? task.detail : t('errUpload'));
      beginAssist('reference', task);
    } catch (e) {
      $('refStatus').textContent = e.message;
      $('analyzeRef').disabled = false;
    }
  }

  $('dropzone').onclick = () => $('refFile').click();
  $('dropzone').onkeydown = e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('refFile').click(); }
  };
  $('refFile').onchange = e => { uploadLocalReference(e.target.files?.[0]); e.target.value = ''; };
  $('dropzone').ondragover = e => { e.preventDefault(); $('dropzone').classList.add('drag'); };
  $('dropzone').ondragleave = () => $('dropzone').classList.remove('drag');
  $('dropzone').ondrop = e => {
    e.preventDefault();
    $('dropzone').classList.remove('drag');
    uploadLocalReference(e.dataTransfer?.files?.[0]);
  };

  $('analyzeRef').onclick = async () => {
    $('analyzeRef').disabled = true;
    $('refStatus').textContent = t('queueingRef');
    try {
      const task = await api('/api/references', { url: $('reelUrl').value });
      beginAssist('reference', task);
    } catch (e) {
      $('refStatus').textContent = e.message;
      $('analyzeRef').disabled = false;
    }
  };

  $('useRef').onclick = () => {
    selectedReference = analyzedReference;
    $('referenceSelected').textContent = t('refSelectedNote');
    $('clearRef').hidden = false;
  };
  $('clearRef').onclick = () => {
    selectedReference = '';
    $('referenceSelected').textContent = t('noRefSelected');
    $('clearRef').hidden = true;
  };

  function setThinking(on, label = t('thinkingDefault')) {
    $('suggestThinking').hidden = !on;
    $('suggest').disabled = on;
    $('suggest').setAttribute('aria-busy', String(on));
    $('suggest').textContent = on ? t('suggestBusyBtn') : t('suggestBtn');
    $('thinkingLabel').textContent = label;
    if (on) {
      if (!suggestionStarted) {
        suggestionStarted = Date.now();
        localStorage.setItem('studio.suggestionStarted', String(suggestionStarted));
      }
      thinkingClock();
    } else {
      suggestionStarted = 0;
      localStorage.removeItem('studio.suggestionStarted');
    }
  }

  function thinkingClock() {
    if (!suggestionStarted) return;
    const seconds = Math.max(0, Math.floor((Date.now() - suggestionStarted) / 1000));
    $('thinkingElapsed').textContent = t('thinkingElapsedFmt', {
      m: Math.floor(seconds / 60),
      s: String(seconds % 60).padStart(2, '0'),
    });
  }
  setInterval(thinkingClock, 1000);

  $('suggest').onclick = async () => {
    suggestionStarted = 0;
    setThinking(true, t('sendingReq'));
    $('suggestions').replaceChildren();
    $('suggestStatus').textContent = '';
    try {
      const task = await api('/api/suggestions', {
        topic: $('topic').value,
        age: $('age').value,
        seconds: Number($('seconds').value),
        reference_id: selectedReference,
      });
      beginAssist('suggestions', task);
    } catch (e) {
      $('suggestStatus').textContent = e.message;
      setThinking(false);
    }
  };

  $('previewVoice').onclick = async () => {
    $('previewVoice').disabled = true;
    $('voiceAudio').hidden = true;
    $('voiceStatus').textContent = t('preparingVoice');
    try {
      const task = await api('/api/voice-preview', {
        text: $('previewText').value,
        voice_id: $('voiceId').value,
        voice_rate: Number($('voiceRate').value),
        voice_consent: $('voiceConsent').checked,
      });
      beginAssist('voice', task);
    } catch (e) {
      $('voiceStatus').textContent = e.message;
      $('previewVoice').disabled = false;
    }
  };

  async function pollAssist() {
    if (assistantBusy) return;
    assistantBusy = true;
    try {
      for (const [kind, id] of Object.entries(assistantTasks)) {
        const statusEl = $(kind === 'reference' ? 'refStatus' : kind === 'voice' ? 'voiceStatus' : 'suggestStatus');
        try {
          const task = await api('/api/assistant/' + id);
          statusEl.textContent = task.message;
          if (kind === 'suggestions') {
            const pending = !['done', 'error'].includes(task.status);
            setThinking(pending, task.status === 'queued' ? t('suggestionQueued') : t('suggestionRunning'));
            if (pending) statusEl.textContent = '';
          }
          if (!['done', 'error'].includes(task.status)) continue;
          delete assistantTasks[kind];
          localStorage.setItem('studio.assistantTasks', JSON.stringify(assistantTasks));
          if (kind === 'reference') $('analyzeRef').disabled = false;
          else if (kind === 'voice') $('previewVoice').disabled = false;
          else $('suggest').disabled = false;
          if (task.status === 'error') continue;

          if (kind === 'reference') {
            analyzedReference = id;
            $('refBrief').textContent = task.result.brief;
            $('refLimit').textContent = task.result.limitation;
            $('referenceFrames').replaceChildren();
            const frames = task.result.frames || [{ file: 'frame-0.jpg' }, { file: 'frame-1.jpg' }, { file: 'frame-2.jpg' }, { file: 'frame-3.jpg' }];
            frames.forEach((fr, idx) => {
              const img = document.createElement('img');
              img.src = '/api/assistant/' + id + '/' + fr.file;
              img.alt = t('frameAlt') + (idx + 1);
              $('referenceFrames').append(img);
            });
            $('useRef').hidden = false;
          } else if (kind === 'voice') {
            $('voiceAudio').src = task.result.audio_url;
            $('voiceAudio').hidden = false;
            statusEl.textContent = t('voiceReady');
          } else {
            $('suggestions').replaceChildren();
            for (const suggestion of task.result.suggestions) {
              const card = document.createElement('div');
              card.className = 'scene';
              const title = document.createElement('h3');
              const body = document.createElement('p');
              const use = document.createElement('button');
              title.textContent = suggestion.title;
              body.textContent = suggestion.topic;
              use.type = 'button';
              use.className = 'secondary';
              use.textContent = t('useSuggestionBtn');
              use.onclick = () => {
                $('title').value = suggestion.title;
                $('topic').value = suggestion.topic;
                $('style').value = suggestion.style;
                pendingSuggestedPlan = { title: suggestion.title, scenes: suggestion.scenes };
                statusEl.textContent = t('suggestionApplied');
              };
              card.append(title, body, use);
              $('suggestions').append(card);
            }
          }
        } catch (e) {
          statusEl.textContent = e.message;
          if (kind === 'suggestions') setThinking(true, t('suggestionReconnecting'));
        }
      }
    } finally {
      assistantBusy = false;
    }
  }

  window.addEventListener('studio:langchange', () => {
    applyTheme(document.documentElement.dataset.theme || 'dark');
    mode();
    renderReadiness();
    loadVoices();
    loadSeries().catch(() => {});
    loadHistory();
    drawScenes();
    $('referenceSelected').textContent = selectedReference ? t('refSelectedNote') : t('noRefSelected');
    if (!active) $('status').textContent = t('initialStatus');
    if (!assistantTasks.suggestions) setThinking(false);
  });

  // Boot
  applyStaticTranslations();
  applyTheme(localStorage.getItem('studio.theme') || 'dark');
  mode();

  try { assistantTasks = JSON.parse(localStorage.getItem('studio.assistantTasks') || '{}'); } catch { assistantTasks = {}; }
  if (assistantTasks.suggestions) setThinking(true, t('suggestionChecking'));
  else setThinking(false);

  loadSeries().catch(fail);
  loadVoices();
  loadHistory();
  readiness();
  poll();
  pollAssist();
  setInterval(poll, 2500);
  setInterval(pollAssist, 3000);
  setInterval(readiness, 15000);
})();
