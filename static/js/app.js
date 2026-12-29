// Shared by every page: voice, alarm sound, reminders.
const csrf = document.querySelector('meta[name="csrf"]').content;

const LANGS = {
  'en-IN': ['English', 'Please scan the tablet.', 'Time to take your medicine.', 'Alarm and voice are on. Keep this page open.'],
  'hi-IN': ['हिन्दी Hindi', 'कृपया टैबलेट स्कैन करें।', 'दवाई लेने का समय हो गया है।', 'अलार्म और आवाज़ चालू है। इस पेज को खुला रखें।'],
  'kn-IN': ['ಕನ್ನಡ Kannada', 'ದಯವಿಟ್ಟು ಟ್ಯಾಬ್ಲೆಟ್ ಸ್ಕ್ಯಾನ್ ಮಾಡಿ.', 'ಔಷಧಿ ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯವಾಗಿದೆ.', 'ಅಲಾರಾಂ ಮತ್ತು ಧ್ವನಿ ಆನ್ ಆಗಿದೆ. ಈ ಪುಟವನ್ನು ತೆರೆದಿಡಿ.'],
  'te-IN': ['తెలుగు Telugu', 'దయచేసి టాబ్లెట్‌ను స్కాన్ చేయండి.', 'మందు వేసుకునే సమయం అయింది.', 'అలారం మరియు వాయిస్ ఆన్‌లో ఉన్నాయి. ఈ పేజీని తెరిచి ఉంచండి.'],
  'ta-IN': ['தமிழ் Tamil', 'தயவுசெய்து மாத்திரையை ஸ்கேன் செய்யவும்.', 'மருந்து எடுக்கும் நேரம் வந்துவிட்டது.', 'அலாரம் மற்றும் குரல் இயக்கத்தில் உள்ளது. இந்தப் பக்கத்தைத் திறந்து வைக்கவும்.'],
  'ml-IN': ['മലയാളം Malayalam', 'ദയവായി ടാബ്‌ലെറ്റ് സ്കാൻ ചെയ്യുക.', 'മരുന്ന് കഴിക്കാനുള്ള സമയമായി.', 'അലാറവും ശബ്ദവും ഓണാണ്. ഈ പേജ് തുറന്നു വയ്ക്കുക.'],
  'mr-IN': ['मराठी Marathi', 'कृपया गोळी स्कॅन करा.', 'औषध घेण्याची वेळ झाली आहे.', 'अलार्म आणि आवाज चालू आहे. हे पेज उघडे ठेवा.']
};
let mvLang = localStorage.getItem('mvLang') || 'en-IN';
if (!LANGS[mvLang]) mvLang = 'en-IN';

const langSel = document.createElement('select');
langSel.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:9999;padding:10px;border-radius:10px;font-size:16px';
for (const code in LANGS) {
  const o = document.createElement('option');
  o.value = code;
  o.textContent = LANGS[code][0];
  if (code === mvLang) o.selected = true;
  langSel.appendChild(o);
}
langSel.onchange = () => {
  mvLang = langSel.value;
  localStorage.setItem('mvLang', mvLang);
  speak('Alarm and voice are on. Keep this page open.');
};
document.body.appendChild(langSel);

async function speak(text) {
  const t = LANGS[mvLang] || LANGS['en-IN'];
  text = String(text)
    .replace(/It is time to take your medicine\.?/gi, t[2])
    .replace(/Time for your medicine\.?/gi, t[2])
    .replace(/Time to take your medicine\.?/gi, t[2])
    .replace(/Please scan the tablet\.?/gi, t[1])
    .replace(/Alarm and voice are on\. Keep this page open\.?/gi, t[3]);

  if (mvLang === 'en-IN') {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-IN';
    u.rate = 0.9;
    speechSynthesis.speak(u);
    return;
  }

  const lang = mvLang.slice(0, 2);
  let finalText = text;
  if (/^[A-Za-z0-9 ,.'-]+$/.test(text)) {
    try {
      const r = await fetch(`https://api.mymemory.translated.net/get?q=${encodeURIComponent(text)}&langpair=en|${lang}`);
      const d = await r.json();
      finalText = d.responseData.translatedText || text;
    } catch (e) {}
  }
  console.log('Speaking in', mvLang, finalText);
  const audio = new Audio(`/tts?lang=${lang}&text=${encodeURIComponent(finalText)}`);  audio.play();
}
speechSynthesis.getVoices();

let audioCtx;
function beep() {
  if (!audioCtx) return;               // browsers block sound until the user clicks
  [0, 0.4, 0.8].forEach(start => {
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.frequency.value = 880;
    gain.gain.value = 0.3;
    osc.connect(gain).connect(audioCtx.destination);
    osc.start(audioCtx.currentTime + start);
    osc.stop(audioCtx.currentTime + start + 0.25);
  });
}
function unlockAudio() {
  audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
  audioCtx.resume();
}
document.addEventListener('click', unlockAudio, { once: true });

document.getElementById('enableAlerts')?.addEventListener('click', () => {
  unlockAudio();
  if ('Notification' in window) Notification.requestPermission();
  speak('Alarm and voice are on. Keep this page open.');
  beep();
});

const HELP = {
  '/dashboard': 'This is your dashboard. Press Check a tablet, or Add a reminder.',
  '/verify': 'Enter your medicine name. Choose a photo of one tablet. Then press Check tablet.',
  '/reminders': 'Type the medicine name, dates and times. Then press Save reminder.',
  '/history': 'Here you can see your old scans and reminders.',
  '/pharmacy': 'Press a button to visit MedPlus or Apollo Pharmacy.',
  '/profile': 'You can change your name, phone number and password here.'
};
document.getElementById('readHelp')?.addEventListener('click',
  () => speak(HELP[location.pathname] || 'Use the menu at the top.'));

document.querySelectorAll('.speak').forEach(b => b.addEventListener('click', () => speak(b.dataset.text)));
document.querySelectorAll('.copy').forEach(b => b.addEventListener('click', async () => {
  await navigator.clipboard.writeText(b.dataset.text);
  b.textContent = 'Copied';
}));
document.querySelectorAll('.confirm-delete').forEach(f => f.addEventListener('submit', e => {
  if (!confirm('Remove this medicine and its reminders?')) e.preventDefault();
}));

async function ack(id, body) {
  const res = await fetch(`/api/reminders/${id}/ack`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(body)
  });
  const data = await res.json();
  if (!res.ok) alert(data.error);
  return res.ok;
}

// ---------- Reminders ----------
if (document.body.dataset.loggedIn) {
  const modalEl = document.getElementById('alarmModal');
  const modal = new bootstrap.Modal(modalEl);
  let current = null, lastRing = 0;

  const snoozed = id => Date.now() < Number(sessionStorage.getItem('snooze' + id) || 0);
  const announce = () => {
    beep();
    speak(`It is time to take your medicine, ${current.medicine_name}. Please scan the tablet.`);
    lastRing = Date.now();
  };

  async function poll() {
    const res = await fetch('/api/due');
    if (!res.ok || res.redirected) return;
    const due = (await res.json()).filter(r => !snoozed(r.id));
    // While scanning for a reminder, do not cover the scan screen.
    const scanning = new URLSearchParams(location.search).get('reminder');
    const next = due.find(r => String(r.id) !== scanning);
    if (scanning) {   // keep nudging gently until the dose is recorded
      if (due.some(r => String(r.id) === scanning) && Date.now() - lastRing > 60000) { beep(); lastRing = Date.now(); }
      modal.hide(); return;
    }
    if (!next) { modal.hide(); current = null; return; }
    const isNew = !current || current.id !== next.id;
    current = next;
    document.getElementById('alarmName').textContent = next.medicine_name;
    document.getElementById('alarmTime').textContent = 'Due at ' + next.due_at;
    document.getElementById('alarmScan').href = '/verify?reminder=' + next.id;
    modal.show();
    if (isNew && 'Notification' in window && Notification.permission === 'granted') {
      new Notification('MediVerify AI', { body: 'Time to take ' + next.medicine_name });
    }
    if (isNew || Date.now() - lastRing > 30000) announce();   // repeat until answered
  }

  function snooze() {
    sessionStorage.setItem('snooze' + current.id, Date.now() + 5 * 60 * 1000);
    speak('I will remind you in five minutes.');
    modal.hide();
    current = null;
  }
  document.getElementById('alarmSnooze').addEventListener('click', snooze);
  document.getElementById('alarmSkip').addEventListener('click', async () => {
    if (confirm('Skip this dose? It will be saved as skipped.') && await ack(current.id, { action: 'skipped' })) {
      modal.hide(); current = null;
    }
  });
  document.getElementById('alarmListen').addEventListener('click', () => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return alert('Voice commands work in Chrome or Edge.');
    const rec = new Recognition();
    rec.lang = 'en-IN';
    rec.onresult = e => {
      const said = e.results[0][0].transcript.toLowerCase();
      if (said.includes('snooze') || said.includes('later')) snooze();
      else if (said.includes('repeat')) announce();
      else speak('Please say repeat, or snooze.');
    };
    rec.start();
  });

  poll();
  setInterval(poll, 10000);
}
