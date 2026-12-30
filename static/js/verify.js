const form = document.getElementById('verifyForm');
const fileInput = document.getElementById('image');
const video = document.getElementById('video');
const preview = document.getElementById('preview');
const captureBtn = document.getElementById('capture');
const resultBox = document.getElementById('result');
let photo = null, stream = null;

const RESULT_WORDS = {
  'en-IN': { match:['✅ Correct Tablet','You can take this tablet'], mismatch:['❌ Wrong Tablet','DO NOT TAKE this tablet'], unreliable:['⚠️ Cannot Identify','Take photo again in good light'], predicted:'Predicted tablet', confidence:'Model confidence', letters:'Letters read' },
  'hi-IN': { match:['✅ सही टैबलेट','आप यह टैबलेट ले सकते हैं'], mismatch:['❌ गलत टैबलेट','यह टैबलेट मत लीजिए'], unreliable:['⚠️ पहचान नहीं हुई','अच्छी रोशनी में फिर से फोटो लें'], predicted:'पहचानी गई टैबलेट', confidence:'विश्वास', letters:'पढ़े गए अक्षर' },
  'kn-IN': { match:['✅ ಸರಿಯಾದ ಟ್ಯಾಬ್ಲೆಟ್','ನೀವು ಈ ಟ್ಯಾಬ್ಲೆಟ್ ತೆಗೆದುಕೊಳ್ಳಬಹುದು'], mismatch:['❌ ತಪ್ಪು ಟ್ಯಾಬ್ಲೆಟ್','ಈ ಟ್ಯಾಬ್ಲೆಟ್ ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ'], unreliable:['⚠️ ಗುರುತಿಸಲು ಆಗಲಿಲ್ಲ','ಉತ್ತಮ ಬೆಳಕಿನಲ್ಲಿ ಮತ್ತೆ ಫೋಟೋ ತೆಗೆಯಿರಿ'], predicted:'ಗುರುತಿಸಿದ ಟ್ಯಾಬ್ಲೆಟ್', confidence:'ವಿಶ್ವಾಸ', letters:'ಓದಿದ ಅಕ್ಷರಗಳು' },
  'te-IN': { match:['✅ సరైన టాబ్లెట్','మీరు ఈ టాబ్లెట్ తీసుకోవచ్చు'], mismatch:['❌ తప్పు టాబ్లెట్','ఈ టాబ్లెట్ తీసుకోకండి'], unreliable:['⚠️ గుర్తించలేకపోయాము','మంచి వెలుగులో మళ్లీ ఫోటో తీయండి'], predicted:'గుర్తించిన టాబ్లెಟ್', confidence:'నమ్మకం', letters:'చదివిన అక్షరాలు' },
  'ta-IN': { match:['✅ சரியான மாத்திரை','நீங்கள் இந்த மாத்திரையை எடுக்கலாம்'], mismatch:['❌ தவறான மாத்திரை','இந்த மாத்திரையை எடுக்காதீர்கள்'], unreliable:['⚠️ அடையாளம் காண முடியவில்லை','நல்ல வெளிச்சத்தில் மீண்டும் புகைப்படம் எடுக்கவும்'], predicted:'அடையாளம் கண்ட மாத்திரை', confidence:'நம்பிக்கை', letters:'படித்த எழுத்துகள்' },
  'ml-IN': { match:['✅ ശരിയായ ടാബ്‌ലെറ്റ്','നിങ്ങൾക്ക് ഈ ടാബ്‌ലെറ്റ് കഴിക്കാം'], mismatch:['❌ തെറ്റായ ടാബ്‌ലെറ്റ്','ഈ ടാബ്‌ലെറ്റ് കഴിക്കരുത്'], unreliable:['⚠️ തിരിച്ചറിയാൻ കഴിഞ്ഞില്ല','നല്ല വെളിച്ചത്തിൽ വീണ്ടും ഫോട്ടോ എടുക്കുക'], predicted:'തിരിച്ചറിഞ്ഞ ടാബ്‌ലെറ്റ്', confidence:'വിശ്വാസം', letters:'വായിച്ച അക്ഷരങ്ങൾ' },
  'mr-IN': { match:['✅ बरोबर गोळी','तुम्ही ही गोळी घेऊ शकता'], mismatch:['❌ चुकीची गोळी','ही गोळी घेऊ नका'], unreliable:['⚠️ ओळखता आले नाही','चांगल्या प्रकाशात पुन्हा फोटो घ्या'], predicted:'ओळखलेली गोळी', confidence:'विश्वास', letters:'वाचलेली अक्षरे' }
};
const VOICE_WORDS = {
  match: 'Correct tablet. You can take this tablet.',
  mismatch: 'Warning. Wrong tablet. Do not take this tablet.',
  unreliable: 'Warning. Cannot identify the tablet. Please take the photo again in good light.'
};

function setPhoto(blob) {
  photo = blob;
  preview.src = URL.createObjectURL(blob);
  preview.classList.remove('d-none');
}
function stopCamera() {
  stream?.getTracks().forEach(t => t.stop());
  stream = null;
  video.classList.add('d-none');
  captureBtn.classList.add('d-none');
}
fileInput.addEventListener('change', () => { if (fileInput.files[0]) { stopCamera(); setPhoto(fileInput.files[0]); } });

document.getElementById('openCamera').addEventListener('click', async () => {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
    video.srcObject = stream;
    video.classList.remove('d-none');
    captureBtn.classList.remove('d-none');
  } catch (e) {
    alert('Camera not available. Please upload a photo instead.');
  }
});
captureBtn.addEventListener('click', () => {
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  canvas.toBlob(blob => { setPhoto(blob); stopCamera(); }, 'image/jpeg', 0.92);
});

document.getElementById('saved')?.addEventListener('change', e => {
  const o = e.target.selectedOptions[0];
  document.getElementById('prescribed_name').value = o.dataset.name || '';
  document.getElementById('strength').value = o.dataset.strength || '';
});

function el(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  if (text) node.textContent = text;
  return node;
}

function warningSound(times, freq) {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    for (let i = 0; i < times; i++) {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = 'square'; o.frequency.value = freq; g.gain.value = 0.25;
      o.connect(g); g.connect(ctx.destination);
      const start = ctx.currentTime + i * 0.45;
      o.start(start); o.stop(start + 0.35);
    }
  } catch (e) {}
  if (navigator.vibrate) navigator.vibrate(times === 1 ? [200] : [400,200,400,200,400]);
}

function show(data) {
  const words = RESULT_WORDS[mvLang] || RESULT_WORDS['en-IN'];
  const colour = { match:'success', mismatch:'danger', unreliable:'warning' }[data.result];

  if (data.result === 'mismatch') warningSound(3, 880);
  else if (data.result === 'unreliable') warningSound(2, 660);
  else warningSound(1, 523);

  const card = el('div', `card reveal p-4 border border-3 border-${colour} text-center`);
  const head = el('h2', `text-${colour}`, words[data.result][0]);
  head.style.fontSize = '36px'; head.style.fontWeight = 'bold';
  const sub = el('p', '', words[data.result][1]);
  sub.style.fontSize = '24px'; sub.style.fontWeight = 'bold';
  card.append(head, sub);

  if (data.predicted) {
    card.append(el('p', 'mb-1', `${words.predicted}: ${data.predicted}`),
                el('p', 'mb-1', `${words.confidence}: ${(data.confidence * 100).toFixed(1)}%`));
    const bar = el('div', 'progress mb-2');
    const fill = el('div', `progress-bar bg-${colour}`);
    fill.style.width = `${data.confidence * 100}%`;
    bar.append(fill);
    card.append(bar);
  }
  if (data.message) card.append(el('p', 'mb-1', data.message));
  if (data.imprint) card.append(el('p', 'mb-1', `${words.letters}: ${data.imprint}`));
  if (data.google_url) {
    const a = el('a', 'btn btn-outline-primary btn-lg mt-2', '🔍 Check on Google');
    a.href = data.google_url;
    a.target = '_blank';
    a.rel = 'noopener';
    a.style.fontSize = '22px'; a.style.padding = '14px';
    card.append(a);
  }

  const reminderId = form.elements.reminder_id?.value;
  if (reminderId) {
    const matched = data.result === 'match';
    const btn = el('button', `btn btn-lg btn-${matched ? 'success' : 'outline-danger'}`,
      matched ? 'I have taken it' : 'I checked the label myself and took it');
    btn.style.fontSize = '22px'; btn.style.padding = '16px';
    btn.addEventListener('click', async () => {
      if (!matched && !confirm('The scan did NOT confirm this tablet. Did you check the pack label or ask a pharmacist?')) return;
      if (await ack(reminderId, { action: 'taken', label_checked: !matched })) location.href = '/history';
    });
    card.append(btn);
  }
  resultBox.replaceChildren(card);
  speak(VOICE_WORDS[data.result]);
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  if (!photo) return alert('Choose or take a photo first.');
  const data = new FormData(form);
  data.append('image', photo, 'tablet.jpg');
  const button = document.getElementById('submitBtn');
  button.disabled = true;
  document.getElementById('photoBox').classList.add('scanning');
  resultBox.replaceChildren(el('div', 'alert alert-info', 'Checking... the first scan can take a minute.'));
  try {
    const res = await fetch('/api/verify', { method: 'POST', body: data, headers: { 'X-CSRF-Token': csrf } });
    const json = await res.json();
    if (!res.ok) throw new Error(json.error);
    show(json);
  } catch (err) {
    warningSound(2, 660);
    resultBox.replaceChildren(el('div', 'alert alert-danger', err.message || 'Something went wrong.'));
    speak('Warning. Something went wrong. Please try again.');
  } finally {
    button.disabled = false;
    document.getElementById('photoBox').classList.remove('scanning');
  }
});