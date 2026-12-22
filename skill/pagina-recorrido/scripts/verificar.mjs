// Abre una página en Chrome sin ventana, guarda capturas (arriba, al bajar y con el menú abierto)
// y lista errores de consola y archivos 404.
// Uso: node verificar.mjs <url> <carpeta> [movil]
// Chrome en otra ruta: CHROME="/ruta/a/chrome" node verificar.mjs ...
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const [url, sal, movil] = process.argv.slice(2);
if (!url || !sal) { console.log('uso: node verificar.mjs <url> <carpeta> [movil]'); process.exit(1); }
fs.mkdirSync(sal, { recursive: true });
const perfil = fs.mkdtempSync(path.join(os.tmpdir(), 'verificar-'));
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PUERTO = 9341;
const ch = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PUERTO}`, '--window-size=1440,900',
  '--enable-gpu', '--ignore-gpu-blocklist', `--user-data-dir=${perfil}`, 'about:blank'], { stdio: 'ignore' });
const espera = ms => new Promise(r => setTimeout(r, ms));
// espera a que Chrome abra su puerto (hasta 15 s)
let tabs;
for (let i = 0; i < 60 && !tabs; i++) {
  await espera(250);
  tabs = await fetch(`http://127.0.0.1:${PUERTO}/json`).then(r => r.json()).catch(() => null);
}
if (!tabs) { console.log('Chrome no arrancó. Revisa la ruta en CHROME.'); ch.kill(); process.exit(1); }
const ws = new WebSocket(tabs.find(t => t.type === 'page').webSocketDebuggerUrl);
let id = 0; const pend = {}; const errores = [];
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (pend[m.id]) { pend[m.id](m.result); delete pend[m.id]; }
  else if (m.method === 'Runtime.exceptionThrown') errores.push('EXCEPCIÓN ' + JSON.stringify(m.params.exceptionDetails).slice(0, 300));
  else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errores.push('CONSOLA ' + JSON.stringify(m.params.args).slice(0, 300));
  else if (m.method === 'Network.responseReceived' && m.params.response.status >= 400) errores.push(m.params.response.status + ' ' + m.params.response.url);
};
await new Promise(r => ws.onopen = r);
const cmd = (method, params = {}) => new Promise(r => { pend[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async x => (await cmd('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true })).result.value;
const foto = async n => { const { data } = await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 80 }); fs.writeFileSync(path.join(sal, `${n}.jpg`), Buffer.from(data, 'base64')); };

await cmd('Runtime.enable'); await cmd('Network.enable');
if (movil) await cmd('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
await cmd('Page.navigate', { url });
await espera(url.includes('plano') ? 7000 : 4500);
const pre = (movil ? 'movil-' : '') + path.basename(new URL(url).pathname, '.html');
await foto(`${pre}-1-arriba`);
const alto = await ev('document.documentElement.scrollHeight'), vh = await ev('innerHeight');
const pasos = Math.min(6, Math.ceil(alto / vh) - 1);
for (let i = 1; i <= pasos; i++) {
  await ev(`scrollTo({top:${Math.round((alto - vh) * i / pasos)},behavior:'instant'})`);
  await espera(1600); await foto(`${pre}-2-baja${i}`);
}
await ev(`scrollTo({top:0,behavior:'instant'})`); await espera(600);
await ev(`document.querySelector('.burger')?.click()`); await espera(1400);
await foto(`${pre}-3-menu`);
console.log(JSON.stringify({ url, menu_abierto: await ev(`document.documentElement.classList.contains('menu-on')`), errores }, null, 1));
ch.kill(); await new Promise(r => ch.once('exit', r));  // borra el perfil cuando Chrome ya cerró
try { fs.rmSync(perfil, { recursive: true, force: true }); } catch {}
process.exit(errores.length ? 1 : 0);
