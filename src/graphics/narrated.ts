// Narrated long videos (Yalla 90 TikTok, for the Creator Rewards Program; owner approved the sample on 8 Dec).
// TikTok rejected the account for "slides format": text cards with music only. These videos are built around a
// voice: every line of the narration is spoken (OpenAI text-to-speech), the captions follow it word by word, and
// each line brings its own visual beat (a score slamming in, a timeline filling, bars growing, a counter running),
// while a camera keeps moving over a 3D pitch. Cuts between scenes are whip pans with a green slash.
//
// A scene is plain HTML whose elements say when they arrive: data-a="pop|slam|stamp|up|fade|flip|draw|pitch" with
// data-l (the line of the scene that brings it) and data-at (seconds after that line starts). data-count / data-w /
// data-ring animate numbers, bar widths and rings; data-hl hides an element when that line starts.
// The page exposes render(t); the recorder calls it for every frame, so the picture always matches the voice.
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { FFMPEG } from "./video";
import { musicWav, hashSeed } from "./music";
import type { VideoPage } from "./videos";

export interface NScene {
  id: string;
  lines: string[]; // spoken, one visual beat each
  html: string;
  hues?: [string, string]; // colours of the light behind (club colours when known)
  counter?: string; // the chip top right ("2/4")
  optional?: boolean; // a recap, used only when the video would otherwise end before MIN_SECONDS
}
export interface Narrated { title: string; accent: string; sub: string; scenes: NScene[] }
export interface Line { scene: number; i: number; text: string; t0: number; t1: number }

export const MIN_SECONDS = 62; // TikTok's Creator Rewards count videos over 1 minute
const FPS = 24;

const escText = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

function ffmpeg(args: string[], input?: Buffer): Promise<Buffer> {
  return new Promise((ok, bad) => {
    const p = spawn(FFMPEG, ["-y", "-loglevel", "error", ...args]);
    const out: Buffer[] = []; let err = "";
    p.stdout.on("data", (d) => out.push(d)); p.stderr.on("data", (d) => { err += d; });
    p.on("error", bad); p.on("close", (c) => (c === 0 ? ok(Buffer.concat(out)) : bad(new Error(`ffmpeg ${c}: ${err.slice(0, 300)}`))));
    if (input) p.stdin.end(input); else p.stdin.end();
  });
}

const RATE = 48000;
/** One line of narration as raw 48 kHz mono 16-bit PCM. OpenAI first (2 models, 3 tries); LOCAL_TTS_CMD for tests. */
export async function speak(text: string): Promise<Buffer> {
  let wav: Buffer | undefined;
  if (process.env.LOCAL_TTS_CMD) {
    const dir = await mkdtemp(join(tmpdir(), "tts-"));
    try {
      await new Promise<void>((ok, bad) => {
        const p = spawn(process.env.LOCAL_TTS_CMD!, [text, join(dir, "v.wav")], { stdio: "ignore" });
        p.on("error", bad); p.on("close", (c) => (c === 0 ? ok() : bad(new Error(`local tts ${c}`))));
      });
      wav = await readFile(join(dir, "v.wav"));
    } finally { await rm(dir, { recursive: true, force: true }); }
  } else {
    const key = process.env.OPENAI_API_KEY;
    if (!key) throw new Error("no OPENAI_API_KEY for the voice-over");
    let last = "";
    for (let attempt = 0; attempt < 3 && !wav; attempt++) {
      for (const model of [process.env.OPENAI_TTS_MODEL || "gpt-4o-mini-tts", "tts-1-hd"]) {
        try {
          const res = await fetch("https://api.openai.com/v1/audio/speech", {
            method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
            body: JSON.stringify({ model, voice: process.env.OPENAI_NARRATOR_VOICE || "ash", input: text, response_format: "wav", speed: 1.05,
              ...(model.startsWith("gpt") ? { instructions: "A confident, warm football (soccer) analyst telling fans what happened and why it matters. American English, clear, natural, lively but not shouting, medium-fast pace." } : {}) }),
            signal: AbortSignal.timeout(45_000),
          });
          if (res.ok) { wav = Buffer.from(await res.arrayBuffer()); break; }
          last = `${model} ${res.status} ${(await res.text()).slice(0, 160)}`;
        } catch (e) { last = `${model} ${String(e).slice(0, 160)}`; }
      }
      if (!wav) await new Promise((r) => setTimeout(r, 2000 * (attempt + 1)));
    }
    if (!wav) throw new Error(`voice-over failed: ${last}`);
  }
  // Any WAV (OpenAI's streamed header has no real length) -> raw PCM, silence trimmed at both ends.
  return ffmpeg(["-i", "pipe:0", "-af", "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
    "-ar", String(RATE), "-ac", "1", "-f", "s16le", "pipe:1"], wav);
}

/**
 * Speaks every line and lays them out in time: short pauses between lines, longer between scenes. Optional scenes
 * (recaps) are added, in order, only while the video is still shorter than MIN_SECONDS, so it never ends in silence.
 */
export async function narrate(n: Narrated): Promise<{ lines: Line[]; total: number; voice: Buffer; scenes: NScene[] }> {
  const pcm = new Map<NScene, Buffer[]>();
  const len = (sc: NScene) => (pcm.get(sc) ?? []).reduce((t, b) => t + b.length / 2 / RATE + 0.2, 0.35);
  for (const sc of n.scenes) if (!sc.optional) pcm.set(sc, await Promise.all(sc.lines.map(speak)));
  let used = n.scenes.filter((sc) => !sc.optional);
  for (const sc of n.scenes.filter((x) => x.optional)) {
    if (0.3 + used.reduce((t, x) => t + len(x), 0) >= MIN_SECONDS - 1.5) break;
    pcm.set(sc, await Promise.all(sc.lines.map(speak)));
    used = n.scenes.filter((x) => pcm.has(x));
  }
  const lines: Line[] = [], parts: Buffer[] = [];
  const silence = (s: number) => Buffer.alloc(Math.round(s * RATE) * 2);
  let t = 0.3; parts.push(silence(0.3));
  for (const [si, sc] of used.entries()) {
    for (const [li, text] of sc.lines.entries()) {
      const b = pcm.get(sc)![li], d = b.length / 2 / RATE;
      lines.push({ scene: si, i: li, text, t0: +t.toFixed(3), t1: +(t + d).toFixed(3) });
      parts.push(b); t += d;
      const gap = li < sc.lines.length - 1 ? 0.2 : 0.55;
      parts.push(silence(gap)); t += gap;
    }
  }
  const total = Math.max(MIN_SECONDS, Math.ceil(t + 0.8));
  parts.push(silence(total - t + 0.5));
  return { lines, total, voice: Buffer.concat(parts), scenes: used };
}

/** Voice on top, our own music underneath (ducked while the voice speaks), loudness for phones (-14 LUFS). */
export async function narrationMix(voice: Buffer, total: number, seed: string): Promise<Buffer> {
  const dir = await mkdtemp(join(tmpdir(), "nar-"));
  try {
    await writeFile(join(dir, "voice.raw"), voice);
    await writeFile(join(dir, "music.wav"), musicWav(total + 1, hashSeed(seed), "calm", "a"));
    await ffmpeg(["-f", "s16le", "-ar", String(RATE), "-ac", "1", "-i", join(dir, "voice.raw"), "-i", join(dir, "music.wav"), "-filter_complex",
      `[0:a]aformat=sample_rates=${RATE}:channel_layouts=stereo,volume=1.6,asplit=2[v1][v2];[1:a]aresample=${RATE},aformat=channel_layouts=stereo,volume=0.22[m];`
      + `[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md];[v2][md]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]`,
      "-map", "[out]", "-ar", String(RATE), "-ac", "2", "-t", String(total), join(dir, "mix.wav")]);
    return await readFile(join(dir, "mix.wav"));
  } finally { await rm(dir, { recursive: true, force: true }); }
}

/** A club badge: the crest when we have it, else a coloured disc with the 3-letter code. */
export function badge(size: number, crest: string | undefined, code: string, colour = "#1d2a1a") {
  if (crest) return `<div class="badge img" style="width:${size}px;height:${size}px"><img src="${crest}" alt=""></div>`;
  return `<div class="badge" style="width:${size}px;height:${size}px;font-size:${Math.round(size * 0.32)}px;background:radial-gradient(circle at 35% 30%,${colour}ee,${colour} 60%,#000 140%)">${escText(code)}</div>`;
}

const CSS = `*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;background:#070A07;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}
#world{position:absolute;inset:0;overflow:hidden}
#pitchwrap{position:absolute;left:-600px;right:-600px;top:700px;height:2200px;perspective:1100px;perspective-origin:50% 0}
#pitch{position:absolute;left:50%;top:0;width:1500px;height:2300px;margin-left:-750px;transform-origin:50% 0;background:repeating-linear-gradient(0deg,#0d160c 0 160px,#0b130a 160px 320px);border:4px solid rgba(124,226,26,.35)}
#pitch .l{position:absolute;border:4px solid rgba(124,226,26,.30)}
#sky{position:absolute;inset:0;background:radial-gradient(ellipse 120% 60% at 50% 0%,#18240f 0%,#070A07 70%)}
.orb{position:absolute;border-radius:50%;filter:blur(110px);opacity:.35}
#fog{position:absolute;inset:0;background:linear-gradient(180deg,#070A07 0%,rgba(7,10,7,.2) 38%,rgba(7,10,7,.55) 75%,#070A07 100%)}
#grain{position:absolute;inset:0;opacity:.08;mix-blend-mode:overlay;z-index:40;pointer-events:none;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
#cam{position:absolute;inset:0;transform-origin:540px 820px}
.scene{position:absolute;left:60px;right:150px;top:360px;height:920px;opacity:0}
.hdr{position:absolute;left:60px;right:150px;top:232px;display:flex;align-items:center;gap:22px;z-index:10}
.hdr img{width:92px;height:92px;object-fit:contain}
.hdr .t{font-family:'Barlow Condensed';font-weight:800;font-size:40px;letter-spacing:3px;line-height:1}
.hdr .t span{color:#7CE21A}.hdr .s{font-size:28px;color:#aab3a5;letter-spacing:2px;margin-top:4px}
.hdr .n{margin-left:auto;font-family:'Barlow Condensed';font-weight:800;font-size:40px;background:#7CE21A;color:#07100a;padding:2px 16px;border-radius:8px;white-space:nowrap}
.badge{flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;color:#fff;box-shadow:0 18px 40px rgba(0,0,0,.55),inset 0 -10px 24px rgba(0,0,0,.25);border:6px solid rgba(255,255,255,.9)}
.badge.img{background:radial-gradient(circle at 40% 30%,#2a3627,#111811);border-color:rgba(124,226,26,.8)}.badge.img img{width:74%;height:74%;object-fit:contain;filter:drop-shadow(0 4px 10px rgba(0,0,0,.5))}
.sb{position:absolute;left:0;right:0;top:10px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px}
.sb .side{display:flex;flex-direction:column;align-items:center;gap:14px;min-width:0}
.sb .tn{font-family:'Barlow Condensed';font-weight:800;font-size:44px;line-height:1;text-align:center}
.sb .sc{font-family:'Barlow Condensed';font-weight:800;font-size:170px;line-height:1;white-space:nowrap}
.sb .sc i{color:#7CE21A;font-style:normal;padding:0 8px}
.panel{position:absolute;left:0;right:0;background:rgba(14,20,13,.86);border:2px solid rgba(124,226,26,.25);border-radius:28px;padding:30px 36px}
.big{font-family:'Barlow Condensed';font-weight:900;font-style:italic;line-height:.9}
.g{color:#7CE21A}
.lbl{font-family:'Barlow Condensed';font-weight:800;font-size:38px;letter-spacing:3px;color:#cfd8c9}
.bar{height:46px;border-radius:10px;background:rgba(255,255,255,.08);overflow:hidden}
.bar i{display:block;height:100%;border-radius:10px;width:0}
.photo{position:absolute;inset:0;border-radius:28px;overflow:hidden}.photo img{width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.photo:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(7,10,7,0) 40%,rgba(7,10,7,.9) 100%)}
.cr{position:absolute;right:16px;bottom:10px;font-size:16px;color:rgba(255,255,255,.6);z-index:2}
#cap{position:absolute;left:60px;right:150px;top:1300px;height:190px;display:flex;align-items:center;justify-content:center;flex-wrap:wrap;align-content:center;text-align:center;z-index:20}
#cap .w{display:inline-block;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:80px;line-height:1.02;margin:0 9px;color:#fff;text-shadow:0 6px 0 rgba(0,0,0,.6),0 0 30px rgba(0,0,0,.6);-webkit-text-stroke:2px #000;paint-order:stroke fill}
#cap .w.on{color:#7CE21A}
#prog{position:absolute;left:60px;right:150px;top:1490px;height:10px;border-radius:5px;background:rgba(255,255,255,.14);z-index:20;overflow:hidden}
#prog i{display:block;height:100%;background:#7CE21A;transform-origin:left}
#slash{position:absolute;inset:-300px;background:#7CE21A;z-index:30;transform:skewX(-18deg) translateX(-2400px)}
svg text{font-family:'Barlow Condensed';font-weight:800}`;

// The page's clock: everything on screen is a function of t (seconds), so every frame is exact and matches the voice.
const RUNTIME = `
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)), eo=x=>1-Math.pow(1-x,3), back=x=>{const c=1.9;x=x-1;return 1+(c+1)*x*x*x+c*x*x;}, P=(t,a,d=.5)=>clamp((t-a)/d);
const N=TL.scenes.length, cam=document.getElementById('cam');
const SC=TL.scenes.map((s,k)=>{const ls=TL.lines.filter(l=>l.scene===k);return {t0:k?ls[0].t0-0.3:0,t1:k===N-1?TL.total+1:ls[ls.length-1].t1+0.45,lines:ls};});
const els=[...document.querySelectorAll('.scene')].map(d=>[...d.querySelectorAll('[data-a],[data-count],[data-w],[data-ring],[data-hl]')]);
const scenes=[...document.querySelectorAll('.scene')];
const lt=(k,i)=>{const l=SC[k].lines[Math.min(i,SC[k].lines.length-1)];return l?l.t0:SC[k].t0;};
const chunks=[];for(const l of TL.lines){const ws=l.text.replace(/[,.?!;:"]/g,'').split(/\\s+/).filter(Boolean);
 const w8=ws.map(w=>w.length+2),tot=w8.reduce((a,b)=>a+b,0)||1;let t=l.t0;const wt=ws.map((w,i)=>{const s=t;t+=(l.t1-l.t0)*w8[i]/tot;return {w,s,e:t};});
 for(let i=0;i<wt.length;i+=4){let g=wt.slice(i,i+4);if(wt.length-(i+4)===1){g=wt.slice(i,i+5);i++;}chunks.push(g);}}
const capEl=document.getElementById('cap'),pitch=document.getElementById('pitch'),orbA=document.getElementById('orbA'),orbB=document.getElementById('orbB'),slash=document.getElementById('slash'),cnt=document.getElementById('cnt'),prog=document.querySelector('#prog i');
let lastChunk=null,lastScene=-1;
window.render=function(t){
 pitch.style.transform='rotateX(62deg) rotateZ('+(Math.sin(t*0.09)*14)+'deg) translateY('+(-((t*38)%320))+'px)';
 let cur=0;for(let k=0;k<N;k++)if(t>=SC[k].t0)cur=k;
 if(cur!==lastScene){const h=TL.scenes[cur].hues||['#7CE21A','#2b5a12'];orbA.style.background=h[0];orbB.style.background=h[1];cnt.textContent=TL.scenes[cur].counter||'';cnt.style.visibility=TL.scenes[cur].counter?'visible':'hidden';lastScene=cur;}
 orbA.style.transform='translate('+Math.sin(t*.3)*120+'px,'+Math.cos(t*.23)*90+'px)';orbB.style.transform='translate('+Math.cos(t*.27)*140+'px,'+Math.sin(t*.2)*110+'px)';
 for(let k=0;k<N;k++){const s=SC[k],el=scenes[k];
  if(t<s.t0-0.01||t>s.t1+0.4){el.style.opacity=0;el.style.visibility='hidden';continue;}
  el.style.visibility='visible';
  const pin=k===0?1:eo(P(t,s.t0,.35)),pout=P(t,s.t1,.35);
  el.style.opacity=pout>0?1-pout:pin;
  const blur=(1-pin)*14+pout*14;el.style.transform='translateX('+((1-pin)*500-pout*600)+'px)';el.style.filter=blur>.2?'blur('+blur+'px)':'none';
  for(const e of els[k]){const d=e.dataset,l0=lt(k,+(d.l||0));
   if(d.a){const at=l0+ +(d.at||0),a=d.a,p=P(t,at,a==='draw'?+(d.dd||1.1):.45);
    if(a==='pop'){const b=back(p);e.style.transform='scale('+Math.max(0,b)+')';e.style.opacity=p>0?1:0;}
    else if(a==='slam'){const b=eo(p);e.style.transform='scale('+(2.4-1.4*b)+')';e.style.opacity=b;}
    else if(a==='stamp'){const b=back(p);e.style.transform='scale('+(1.8-.8*b)+') rotate('+((1-p)*-6)+'deg)';e.style.opacity=clamp(p*3);}
    else if(a==='up'){const b=eo(p);e.style.transform='translateY('+((1-b)*90)+'px)';e.style.opacity=b;}
    else if(a==='fade'){e.style.opacity=p;}
    else if(a==='dot'){const b=back(P(t,at,.35));e.style.transformBox='fill-box';e.style.transformOrigin='center';e.style.transform='scale('+Math.max(0,b)+')';e.style.opacity=b>0?1:0;}
    else if(a==='draw'){e.style.strokeDashoffset=1-eo(p);}
    else if(a==='kb'){const q=P(t,s.t0,s.t1-s.t0+.6);e.style.transform='scale('+(1.18-.12*q)+') translate('+((q-.5)*-30)+'px,'+((q-.5)*20)+'px)';e.style.opacity=eo(P(t,at,.6));}
    else if(a==='flip'){const b=eo(P(t,at,.4));e.style.transform='perspective(600px) rotateY('+((1-b)*180)+'deg)';e.style.opacity=b>.5?1:0;}}
   if(d.hl){const h=P(t,lt(k,+d.hl)-0.1,.3);if(h>0){e.style.opacity=String(Math.min(+(e.style.opacity||1),1-h));e.style.transform=(e.style.transform||'')+' translateY('+(-h*60)+'px) scale('+(1-h*.1)+')';}}
   if(d.count){const p=eo(P(t,l0+ +(d.cat||0),+(d.cd||1.5)));const v=p*+d.count;e.textContent=(+d.dec?v.toFixed(+d.dec):Math.round(v))+(d.suf||'');}
   if(d.w){const p=eo(P(t,l0+ +(d.at||0),+(d.wd||1)));e.style.width=(p*d.w)+'%';}
   if(d.ring){const p=eo(P(t,l0+ +(d.at||0),1.6));e.setAttribute('stroke-dasharray',(p*d.ring)+' 100');}
  }}
 cam.style.transform='scale('+(1+(t-SC[cur].t0)*0.004)+') translate('+Math.sin(t*.7)*4+'px,'+Math.cos(t*.53)*3+'px)';
 let fx=-2400;for(let k=1;k<N;k++){const p=P(t,SC[k].t0-0.18,.42);if(p>0&&p<1)fx=-2000+p*4400;}slash.style.transform='skewX(-18deg) translateX('+fx+'px)';
 const ch=chunks.find(g=>t>=g[0].s-0.05&&t<g[g.length-1].e+0.25);
 if(ch!==lastChunk){capEl.innerHTML=ch?ch.map(w=>'<span class="w">'+w.w.toUpperCase().replace(/[<>&]/g,'')+'</span>').join(' '):'';lastChunk=ch;}
 if(ch){const sp=capEl.children;capEl.style.transform='scale('+(.85+.15*back(P(t,ch[0].s-0.05,.18)))+')';ch.forEach((w,i)=>sp[i]&&sp[i].classList.toggle('on',t>=w.s&&t<w.e+0.05));}
 prog.style.transform='scaleX('+Math.min(1,t/TL.total)+')';
};
window.render(0);`;

/** The page for a narrated video, already timed to the voice. */
export function narratedHtml(n: Narrated, lines: Line[], total: number, logo: string): string {
  const tl = { total, lines: lines.map((l) => ({ ...l, text: l.text.replace(/\bYalla Ninety\b/gi, "Yalla 90") })), scenes: n.scenes.map((s) => ({ hues: s.hues, counter: s.counter })) };
  return `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,600;0,700;0,800;1,900&family=Barlow:wght@500;600;700&display=block" rel="stylesheet">
<style>${CSS}</style></head><body data-narrated>
<div id="world"><div id="sky"></div>
<div class="orb" id="orbA" style="width:900px;height:900px;left:-250px;top:150px"></div><div class="orb" id="orbB" style="width:800px;height:800px;right:-300px;top:900px"></div>
<div id="pitchwrap"><div id="pitch"><div class="l" style="left:0;right:0;top:1148px;height:0"></div><div class="l" style="left:550px;top:948px;width:400px;height:400px;border-radius:50%"></div>
<div class="l" style="left:300px;top:0;width:900px;height:340px;border-top:0"></div><div class="l" style="left:530px;top:0;width:440px;height:120px;border-top:0"></div>
<div class="l" style="left:300px;bottom:0;width:900px;height:340px;border-bottom:0"></div></div></div><div id="fog"></div></div>
<div id="cam">${n.scenes.map((s) => `<div class="scene">${s.html}</div>`).join("\n")}</div>
<div class="hdr"><img src="${logo}" alt=""><div class="t">${escText(n.title.toUpperCase())} <span>${escText(n.accent.toUpperCase())}</span><div class="s">${escText(n.sub.toUpperCase())}</div></div><div class="n" id="cnt"></div></div>
<div id="cap"></div><div id="prog"><i></i></div><div id="slash"></div><div id="grain"></div>
<script>const TL=${JSON.stringify(tl).replace(/</g, "\\u003c")};${RUNTIME}</script></body></html>`;
}

/** Voice, timing, sound and page: a finished video page (recorded at 24 fps with its own sound). */
export async function narratedVideo(n: Narrated, logo: string, seed: string): Promise<VideoPage> {
  const { lines, total, voice, scenes } = await narrate(n);
  const audio = await narrationMix(voice, total, seed);
  return { html: narratedHtml({ ...n, scenes }, lines, total, logo), seconds: total, fps: FPS, audio, final: true };
}
