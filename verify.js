// 从 index.html 抽出运行引擎，与 Python 参考实现逐项对比
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const a = html.indexOf('const VT=0.025852');
const b = html.indexOf('/*==MODEL-END');
if (a < 0 || b < 0) { console.error('markers not found'); process.exit(1); }
const src = html.slice(a, b);
const mod = new Function(src + '\nreturn {makeParams,measure,settle,record,video,meanLevel,VOUT:voutOf,TLINE};')();

const cases = [
  { name: 'default', p: {} },
  { name: 'amp1.6', p: { amp: 1.6 } },
  { name: 'amp3', p: { amp: 3 } },
  { name: 'R220k', p: { R: 220e3 } },
  { name: 'C4n7', p: { C: 4.7e-9 } },
  { name: 'RL470', p: { RL: 470 } },
  { name: 'black', p: { bright: 0.0 } },
  { name: 'white', p: { bright: 1.0 } },
];

const t0 = Date.now();
const out = {};
for (const c of cases) {
  const p = mod.makeParams(c.p);
  const m = mod.measure(p, 27, 60e-9);
  out[c.name] = {
    vc: +m.vcAvg.toFixed(4), vbmax: +m.vbMax.toFixed(4), vbmin: +m.vbMin.toFixed(4),
    amp: +m.pulseAmp.toFixed(4), voHi: +m.voMax.toFixed(4), voLo: +m.voMin.toFixed(4),
    w: +(m.pulseW * 1e6).toFixed(3), droop: +m.droop.toFixed(2)
  };
}
console.error('elapsed ms', Date.now() - t0);
console.log(JSON.stringify(out, null, 1));
