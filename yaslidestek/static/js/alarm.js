// Sesli uyarı: siren (WebAudio), Türkçe konuşma ve isteğe bağlı sesli yanıt.
let ses = null;
let siren = null;
let tanima = null;
let seviye = 0.8;

export const sesSeviyesi = (yuzde) => { seviye = yuzde / 100; };

/** Tarayıcı sesi ancak bir dokunuştan sonra açar; her dokunuşta çağrılabilir. */
export function sesiAc() {
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  ses ??= new AC();
  if (ses.state === 'suspended') ses.resume();
}

export function sirenBaslat() {
  sirenDurdur();
  sesiAc();
  navigator.vibrate?.([500, 300, 500]);
  if (!ses) return;
  const kazanc = ses.createGain();
  kazanc.connect(ses.destination);
  const o = ses.createOscillator();
  o.type = 'square';
  o.connect(kazanc);
  const cal = () => {
    const t = ses.currentTime;
    // Konuşma duyulsun diye her turda iki bip ve ara.
    kazanc.gain.cancelScheduledValues(t);
    [0, 0.3].forEach((d, i) => {
      o.frequency.setValueAtTime(i ? 988 : 784, t + d);
      kazanc.gain.setValueAtTime(seviye * 0.35, t + d);
      kazanc.gain.setValueAtTime(0, t + d + 0.2);
    });
    navigator.vibrate?.([200, 100, 200]);
  };
  kazanc.gain.value = 0;
  o.start();
  cal();
  const tekrar = setInterval(cal, 1500);
  siren = () => { clearInterval(tekrar); o.stop(); kazanc.disconnect(); navigator.vibrate?.(0); };
}

export function sirenDurdur() { siren?.(); siren = null; }

export function konus(metin) {
  if (!('speechSynthesis' in window)) return;
  speechSynthesis.cancel();
  const k = new SpeechSynthesisUtterance(metin);
  k.lang = 'tr-TR';
  k.rate = 0.9;
  k.volume = seviye;
  speechSynthesis.speak(k);
}

const Tanima = window.SpeechRecognition || window.webkitSpeechRecognition;
export const sesliYanitVar = !!Tanima;

export function dinle(iyi, yardim) {
  if (!Tanima) return;
  dinlemeyiBirak();
  const t = new Tanima();
  tanima = t;
  t.lang = 'tr-TR';
  t.continuous = true;
  t.interimResults = true;
  t.onresult = (e) => {
    const s = [...e.results].slice(e.resultIndex).map((r) => r[0].transcript).join(' ').toLocaleLowerCase('tr-TR');
    if (/imdat|yardım edin/.test(s)) yardim();
    else if (/\biyiyim/.test(s)) iyi();
  };
  t.onend = () => { if (tanima === t) setTimeout(() => { if (tanima === t) try { t.start(); } catch { /* zaten açık */ } }, 300); };
  t.onerror = (e) => { if (e.error === 'not-allowed') tanima = null; };
  try { t.start(); } catch { tanima = null; }
}

export function dinlemeyiBirak() { const t = tanima; tanima = null; t?.abort(); }
