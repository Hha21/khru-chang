import React from 'react';
import {
  AbsoluteFill, Audio, Img, OffthreadVideo, Series, continueRender, delayRender, interpolate, spring,
  staticFile, useCurrentFrame, useVideoConfig, Easing,
} from 'remotion';
import meta from '../public/meta.json';
import {HAS_EXPLODE} from './explode';

// ---- fonts (local files, so the render works offline) ------------------------------------
const FONTS: [string, string, string][] = [
  ['NS', 'fonts/NotoSans-Regular.ttf', '400'], ['NS', 'fonts/NotoSans-Bold.ttf', '700'],
  ['NS', 'fonts/NotoSans-Black.ttf', '900'], ['NST', 'fonts/NotoSansThai-Regular.ttf', '400'],
  ['NST', 'fonts/NotoSansThai-Bold.ttf', '700'], ['NST', 'fonts/NotoSansThai-Black.ttf', '900'],
];
const fontHandle = delayRender('fonts');
Promise.all(FONTS.map(([f, u, w]) => new FontFace(f, `url(${staticFile(u)})`, {weight: w}).load()
  .then((ff) => { (document.fonts as any).add(ff); })))
  .then(() => continueRender(fontHandle)).catch(() => continueRender(fontHandle));

// ---- picture-book palette -----------------------------------------------------------------
const C = {
  cream: '#F6EEDC', paper: '#FBF6EA', ink: '#27335C', tur: '#E2A532', terra: '#C0583A', leaf: '#4E8A47',
  blush: '#F0B9A6', mute: '#5B6488', night: '#1F2849', sand: '#E9DCC0',
};
const FONT = 'NS, NST, sans-serif';
const THAI = 'NST, NS, sans-serif';
const M: any = meta;

// ---- motion helpers -----------------------------------------------------------------------
const useSpring = (delay = 0, damping = 15) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({frame: f - delay, fps, config: {damping, mass: 0.9, stiffness: 110}});
};

const Pop: React.FC<{delay?: number; y?: number; x?: number; style?: React.CSSProperties; children: React.ReactNode}> =
  ({delay = 0, y = 40, x = 0, style, children}) => {
    const s = useSpring(delay);
    return <div style={{opacity: Math.min(1, s * 1.2), transform: `translate(${(1 - s) * x}px, ${(1 - s) * y}px) scale(${0.94 + 0.06 * s})`, ...style}}>{children}</div>;
  };

const Scene: React.FC<{dur: number; bg?: string; children: React.ReactNode}> = ({dur, bg = C.cream, children}) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [0, 8, dur - 8, dur], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: bg, fontFamily: FONT, color: C.ink}}>
      {bg === C.cream && <AbsoluteFill style={{background: 'radial-gradient(circle at 20% 15%, #FFF9EC 0%, rgba(255,249,236,0) 55%), radial-gradient(circle at 85% 90%, #F1E2C4 0%, rgba(241,226,196,0) 50%)'}} />}
      <AbsoluteFill style={{opacity: o}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

const Kicker: React.FC<{children: React.ReactNode; color?: string}> = ({children, color = C.terra}) => (
  <div style={{fontWeight: 900, fontSize: 30, letterSpacing: 4, textTransform: 'uppercase', color}}>{children}</div>
);

const Card: React.FC<{style?: React.CSSProperties; children: React.ReactNode; fill?: string}> = ({style, children, fill = C.paper}) => (
  <div style={{background: fill, border: `5px solid ${C.ink}`, borderRadius: 34, boxShadow: `0 10px 0 ${C.sand}`, ...style}}>{children}</div>
);

const Phone: React.FC<{src: string; h?: number; pos?: string; style?: React.CSSProperties}> = ({src, h = 820, pos = 'top', style}) => (
  <div style={{width: h * 0.462, height: h, borderRadius: 46, border: `8px solid ${C.ink}`, overflow: 'hidden', background: C.paper,
    boxShadow: `0 14px 0 ${C.sand}, 0 30px 60px rgba(39,51,92,0.18)`, ...style}}>
    <Img src={staticFile(src)} style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: pos}} />
  </div>
);

/** The box's real OLED frames (from backend/display.py), glowing. */
const Oled: React.FC<{frames: string[]; every?: number; w?: number; style?: React.CSSProperties}> = ({frames, every = 20, w = 560, style}) => {
  const f = useCurrentFrame();
  const src = frames[Math.min(frames.length - 1, Math.floor(f / every)) % frames.length];
  return (
    <div style={{width: w + 56, padding: 28, borderRadius: 40, background: '#141821', border: `6px solid ${C.ink}`,
      boxShadow: `0 12px 0 ${C.sand}, 0 0 0 10px ${C.tur}`, ...style}}>
      <Img src={staticFile(`oled/${src}.png`)} style={{width: w, imageRendering: 'pixelated', display: 'block',
        filter: 'drop-shadow(0 0 6px rgba(190,225,255,0.85)) drop-shadow(0 0 18px rgba(150,200,255,0.35))'}} />
    </div>
  );
};

const Sub: React.FC<{th?: string; en: string; delay?: number}> = ({th, en, delay = 6}) => (
  <div style={{position: 'absolute', left: 0, right: 0, bottom: 46, display: 'flex', justifyContent: 'center'}}>
    <Pop delay={delay} y={20}>
      <div style={{maxWidth: 1500, background: 'rgba(31,40,73,0.92)', color: C.paper, borderRadius: 26, padding: '16px 34px', textAlign: 'center'}}>
        {th && <div style={{fontFamily: THAI, fontWeight: 700, fontSize: 38, lineHeight: 1.35}}>{th}</div>}
        <div style={{fontSize: th ? 28 : 34, opacity: 0.92, marginTop: th ? 4 : 0}}>{en}</div>
      </div>
    </Pop>
  </div>
);

const Title: React.FC<{k: string; t: string; th?: string; sub?: string; delay?: number; w?: number; color?: string}> =
  ({k, t, th, sub, delay = 0, w = 900, color = C.ink}) => (
    <div style={{width: w}}>
      <Pop delay={delay}><Kicker>{k}</Kicker></Pop>
      <Pop delay={delay + 5}><div style={{fontWeight: 900, fontSize: 82, lineHeight: 1.04, marginTop: 14, color}}>{t}</div></Pop>
      {th && <Pop delay={delay + 10}><div style={{fontFamily: THAI, fontWeight: 700, fontSize: 46, color: C.terra, marginTop: 14}}>{th}</div></Pop>}
      {sub && <Pop delay={delay + 14}><div style={{fontSize: 36, lineHeight: 1.35, color: C.mute, marginTop: 18}}>{sub}</div></Pop>}
    </div>
  );

// ---- scenes -------------------------------------------------------------------------------
const Hook: React.FC = () => {
  const grades = ['ป.1', 'ป.2', 'ป.3', 'ป.4', 'ป.5', 'ป.6'];
  return (
    <Scene dur={150}>
      <div style={{position: 'absolute', left: 140, top: 170}}>
        <Pop><Kicker>A small school in Isan, Thailand</Kicker></Pop>
        <Pop delay={6}><div style={{fontWeight: 900, fontSize: 150, lineHeight: 1, marginTop: 26}}>One teacher,</div></Pop>
        <Pop delay={18}><div style={{fontWeight: 900, fontSize: 150, lineHeight: 1.05}}>six grades.</div></Pop>
        <Pop delay={28}><div style={{fontFamily: THAI, fontWeight: 700, fontSize: 54, color: C.terra, marginTop: 22}}>ครูหนึ่งคน สอนหกชั้น ในห้องเดียว</div></Pop>
      </div>
      <div style={{position: 'absolute', left: 140, top: 760, display: 'flex', gap: 22}}>
        {grades.map((g, i) => (
          <Pop key={g} delay={40 + i * 7} y={60}>
            <div style={{width: 150, height: 110, borderRadius: 30, border: `5px solid ${C.ink}`, background: [C.tur, C.blush, '#D7E5C8', C.paper, C.tur, C.blush][i],
              boxShadow: `0 8px 0 ${C.sand}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: THAI, fontWeight: 900, fontSize: 46}}>{g}</div>
          </Pop>
        ))}
      </div>
      <Pop delay={30} x={80} y={0} style={{position: 'absolute', right: 120, top: 210}}>
        <Oled frames={['idle-0', 'idle-1']} every={26} w={480} />
      </Pop>
    </Scene>
  );
};

const Stat: React.FC<{n: string; label: string; delay: number; color: string}> = ({n, label, delay, color}) => (
  <Pop delay={delay} y={70}>
    <Card style={{width: 500, height: 420, padding: '40px 44px'}} fill={C.paper}>
      <div style={{fontWeight: 900, fontSize: n.length > 6 ? 72 : 120, color, lineHeight: 1.05}}>{n}</div>
      <div style={{fontSize: 36, lineHeight: 1.3, marginTop: 18}}>{label}</div>
    </Card>
  </Pop>
);

const Problem: React.FC = () => (
  <Scene dur={180}>
    <div style={{position: 'absolute', left: 140, top: 100}}>
      <Title k="The problem" t="Thailand's small schools are short of teachers" w={1600} />
    </div>
    <div style={{position: 'absolute', left: 140, top: 450, display: 'flex', gap: 60}}>
      <Stat n="15,000" label="schools have fewer than 120 pupils" delay={20} color={C.ink} />
      <Stat n="64%" label="of primary schools are critically short of teachers" delay={36} color={C.terra} />
      <Stat n="Specialists" label="don't move to villages: small schools get less experienced teachers" delay={52} color={C.leaf} />
    </div>
    <div style={{position: 'absolute', left: 140, bottom: 40, fontSize: 24, color: C.mute}}>Sources: World Bank (2016, 2017). Details in docs/results.md</div>
  </Scene>
);

const Meet: React.FC = () => {
  const f = useCurrentFrame();
  const z = interpolate(f, [0, 240], [1.02, 1.12]);
  return (
    <Scene dur={240}>
      <AbsoluteFill style={{overflow: 'hidden'}}>
        <Img src={staticFile('render-hero-elephant-1920x1080.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${z})`, transformOrigin: '70% 50%'}} />
        <AbsoluteFill style={{background: 'linear-gradient(90deg, rgba(246,238,220,0.97) 0%, rgba(246,238,220,0.9) 36%, rgba(246,238,220,0) 62%)'}} />
      </AbsoluteFill>
      <div style={{position: 'absolute', left: 130, top: 150}}>
        <Title k="Meet" t="Khru Chang" th="ครูช้าง" sub="A teaching assistant in a $249 box. It runs its own WiFi and needs no internet." w={820} />
      </div>
      <Pop delay={90} y={60} style={{position: 'absolute', left: 130, top: 690, display: 'flex', alignItems: 'center', gap: 30}}>
        <Oled frames={['idle-0', 'idle-1', 'qr-wifi', 'qr-wifi', 'qr-app', 'qr-app']} every={30} w={400} />
        <div style={{fontSize: 32, color: C.ink, width: 360, lineHeight: 1.35}}>
          <b>Its screen</b> shows the elephant, then QR codes to join its WiFi and open the app.
        </div>
      </Pop>
    </Scene>
  );
};

const Inside: React.FC = () => {
  const f = useCurrentFrame();
  const mix = interpolate(f, [60, 100], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  const z = interpolate(f, [0, 210], [1.0, 1.06]);
  const parts: [string, string][] = [
    ['3D-printed shell, ears and base', C.blush], ['Two OLED screens on four wires each', C.tur],
    ['Jetson Orin Nano Super · 8 GB · 7–25 W', C.leaf], ['Held together by a few screws', C.terra],
  ];
  return (
    <Scene dur={210}>
      <Pop x={-60} y={0} style={{position: 'absolute', left: 110, top: 240}}>
        <div style={{width: 1200, height: 675, borderRadius: 34, overflow: 'hidden', border: `6px solid ${C.ink}`, boxShadow: `0 14px 0 ${C.sand}`, position: 'relative', background: '#F7F0E1'}}>
          {HAS_EXPLODE ? (
            <OffthreadVideo src={staticFile('explode.mp4')} muted style={{position: 'absolute', width: '100%', height: '100%', objectFit: 'cover'}} />
          ) : (
            <>
              <Img src={staticFile('assembly-assembled.jpg')} style={{position: 'absolute', width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${z})`}} />
              <Img src={staticFile('assembly-exploded.jpg')} style={{position: 'absolute', width: '100%', height: '100%', objectFit: 'cover', opacity: mix, transform: `scale(${z})`}} />
            </>
          )}
        </div>
      </Pop>
      <div style={{position: 'absolute', left: 110, top: 70}}>
        <Pop><Kicker>What's inside</Kicker></Pop>
        <Pop delay={6}><div style={{fontWeight: 900, fontSize: 70, marginTop: 6}}>Printable parts, one small board</div></Pop>
      </div>
      <div style={{position: 'absolute', left: 1380, top: 300, width: 470}}>
        {parts.map(([t, c], i) => (
          <Pop key={t} delay={(HAS_EXPLODE ? 110 : 100) + i * 10} x={50} y={0} style={{display: 'flex', alignItems: 'center', gap: 18, marginBottom: 34}}>
            <div style={{width: 34, height: 34, borderRadius: 17, background: c, border: `4px solid ${C.ink}`, flexShrink: 0}} />
            <div style={{fontSize: 34, fontWeight: 700, lineHeight: 1.25}}>{t}</div>
          </Pop>
        ))}
      </div>
    </Scene>
  );
};

const PhotoStep: React.FC<{dur: number; img: string; k: string; t: string; th: string; sub: string; extra?: React.ReactNode}> =
  ({dur, img, k, t, th, sub, extra}) => (
    <Scene dur={dur}>
      <Pop x={-80} y={0} style={{position: 'absolute', left: 150, top: 70}}>
        <div style={{transform: 'rotate(-2deg)', border: `8px solid ${C.ink}`, borderRadius: 26, overflow: 'hidden', boxShadow: `0 14px 0 ${C.sand}`, background: '#fff'}}>
          <Img src={staticFile(img)} style={{height: 900, display: 'block'}} />
        </div>
      </Pop>
      <div style={{position: 'absolute', left: 900, top: 200}}>
        <Title k={k} t={t} th={th} sub={sub} delay={8} w={880} />
        {extra}
      </div>
    </Scene>
  );

const InkBars: React.FC = () => {
  const ink: number[] = M.ink || [5.9, 0, 5.5, 4.4, 5.3];
  return (
    <div style={{display: 'flex', gap: 26, marginTop: 50, alignItems: 'flex-end', height: 230}}>
      {ink.map((v, i) => {
        const s = useSpring(30 + i * 6);
        const blank = v < 1.2;
        return (
          <div key={i} style={{textAlign: 'center', width: 120}}>
            <div style={{fontWeight: 900, fontSize: 30, color: blank ? C.terra : C.leaf}}>{blank ? 'blank' : `${v}%`}</div>
            <div style={{height: Math.max(10, v * 26 * s), background: blank ? C.terra : C.leaf, borderRadius: 14, border: `4px solid ${C.ink}`, marginTop: 8}} />
            <div style={{fontWeight: 700, fontSize: 28, marginTop: 8}}>Q{i + 1}</div>
          </div>
        );
      })}
    </div>
  );
};

const Strip: React.FC = () => (
  <Scene dur={120}>
    <Pop x={-60} y={0} style={{position: 'absolute', left: 260, top: 90}}>
      <div style={{border: `8px solid ${C.ink}`, borderRadius: 26, overflow: 'hidden', boxShadow: `0 14px 0 ${C.sand}`, background: '#fff', padding: 20}}>
        <Img src={staticFile('strip.jpg')} style={{height: 820, display: 'block', imageRendering: 'auto'}} />
      </div>
    </Pop>
    <div style={{position: 'absolute', left: 900, top: 230}}>
      <Title k="Step 3 · the model reads" t="Only the handwriting" th="อ่านแค่ลายมือ ไม่เห็นโจทย์" sub="The small on-device model never sees the questions, so it has nothing to solve. Q2 isn't sent: code already saw it was blank." delay={6} w={880} />
    </div>
  </Scene>
);

const Result: React.FC = () => {
  const ws = M.worksheet || {};
  const q1 = (ws.items || [])[0] || {explanation_th: '7 บวก 5 ได้ 12 เขียน 2 แล้วทด 1 ไปหลักสิบ หลักสิบเป็น 2 + 1 + 1 = 4 คำตอบคือ 42 จ้ะ', explanation_en: '7 plus 5 is 12: write 2 and carry 1 to the tens. Tens: 2 + 1 + 1 = 4. The answer is 42.'};
  const f = useCurrentFrame();
  const phase2 = f > 120;
  return (
    <Scene dur={420}>
      <Audio src={staticFile('voice-worksheet.wav')} />
      <div style={{position: 'absolute', left: 130, top: 90}}>
        <Pop><Kicker>Step 4 · code marks, Khru Chang explains</Kicker></Pop>
      </div>
      <Pop delay={8} style={{position: 'absolute', left: 130, top: 180}}>
        <Card style={{width: 1050, padding: '44px 54px'}}>
          <div style={{display: 'flex', alignItems: 'center', gap: 30}}>
            <div style={{fontWeight: 900, fontSize: 150, lineHeight: 1}}>3<span style={{fontSize: 80, color: C.mute}}>/5</span></div>
            <div style={{fontSize: 40, fontWeight: 700}}>Marked by code in {ws.seconds ? Number(ws.seconds).toFixed(1) : '3.8'} s<br /><span style={{color: C.mute, fontWeight: 400}}>on the box, offline</span></div>
          </div>
          <div style={{fontFamily: 'monospace', fontWeight: 700, fontSize: 76, marginTop: 34, whiteSpace: 'nowrap'}}>
            27 + 15 = <span style={{color: C.terra, textDecoration: 'line-through'}}>32</span> <span style={{color: C.mute}}>→</span> <span style={{color: C.leaf}}>42</span>
          </div>
          <Pop delay={40}><div style={{display: 'inline-block', marginTop: 20, background: C.terra, color: C.paper, borderRadius: 20, padding: '10px 24px', fontWeight: 900, fontSize: 34}}>forgot to carry · Q2 left blank</div></Pop>
        </Card>
      </Pop>
      <Pop delay={30} x={80} y={0} style={{position: 'absolute', right: 110, top: 220}}>
        <Oled frames={['thinking-0', 'thinking-1', 'encouraging-0', 'encouraging-1']} every={36} w={500} />
        <div style={{textAlign: 'center', marginTop: 24, fontSize: 30, color: C.mute}}>the box's own screen</div>
      </Pop>
      <div style={{position: 'absolute', left: 130, top: 680, display: 'flex', gap: 22}}>
        {((ws.items || []) as any[]).map((it: any, i: number) => {
          const blank = !it.child_answer;
          const wrong = i === 0;
          const col = blank ? C.tur : wrong ? C.terra : C.leaf;
          return (
            <Pop key={i} delay={50 + i * 8} y={40}>
              <div style={{width: 318, height: 128, borderRadius: 26, border: `5px solid ${C.ink}`, background: C.paper, boxShadow: `0 8px 0 ${C.sand}`,
                display: 'flex', alignItems: 'center', gap: 16, padding: '0 22px'}}>
                <div style={{width: 58, height: 58, borderRadius: 29, background: col, color: C.paper, fontWeight: 900, fontSize: 34,
                  display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>{blank ? '?' : wrong ? '✗' : '✓'}</div>
                <div>
                  <div style={{fontWeight: 700, fontSize: 30, whiteSpace: 'nowrap'}}>{it.question} = {blank ? '▢' : it.child_answer}</div>
                  <div style={{fontSize: 24, color: col, fontWeight: 700, whiteSpace: 'nowrap'}}>{blank ? 'blank: no ink' : wrong ? 'forgot to carry' : 'correct'}</div>
                </div>
              </div>
            </Pop>
          );
        })}
      </div>
      <Sub th={phase2 ? q1.explanation_th : ws.feedback_th || 'เก่งมาก ถูก 3 ข้อจาก 5 ข้อ'}
           en={phase2 ? q1.explanation_en : (ws.feedback_en || 'Good work, 3 out of 5!') + '  (the box\'s real Thai voice)'} delay={phase2 ? 0 : 10} />
    </Scene>
  );
};

const Practise: React.FC = () => (
  <Scene dur={150}>
    <Pop x={-60} y={0} style={{position: 'absolute', left: 200, top: 60}}><Phone src="x-phone-result.jpg" h={900} pos="bottom" /></Pop>
    <div style={{position: 'absolute', left: 760, top: 150}}>
      <Title k="Step 5 · practise to mastery" t="3 more, aimed at the mistake" th="ฝึกอีก 3 ข้อ → เก่งแล้ว!" delay={4} w={1000} />
      <Pop delay={30} style={{marginTop: 50}}><Oled frames={['celebrate-0', 'celebrate-1']} every={12} w={560} /></Pop>
    </div>
  </Scene>
);

const More: React.FC<{dur: number; k: string; t: string; th?: string; sub: string; children: React.ReactNode; audio?: string; subs?: [string, string]}> =
  ({dur, k, t, th, sub, children, audio, subs}) => (
    <Scene dur={dur}>
      {audio && <Audio src={staticFile(audio)} />}
      <div style={{position: 'absolute', left: 130, top: 170}}><Title k={k} t={t} th={th} sub={sub} w={820} /></div>
      <div style={{position: 'absolute', left: 1000, top: 60, right: 80, bottom: 60, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 40}}>{children}</div>
      {subs && <Sub th={subs[0]} en={subs[1]} delay={14} />}
    </Scene>
  );

const Coding: React.FC = () => {
  const frames = Array.from({length: M.coding_frames || 8}, (_, i) => `coding-${String(i).padStart(2, '0')}`);
  return (
    <More dur={120} k="Computing science, from ป.1" t="The elephant coding game" th="ช้างหาทาง" sub="Plan the steps, press Run. Code walks the route and says exactly where it went wrong.">
      <Pop x={60} y={0}><Phone src="x-d13-5-fail-hint.jpg" h={760} pos="top" /></Pop>
      <Pop delay={16} x={60} y={0}><Oled frames={frames} every={12} w={360} /></Pop>
    </More>
  );
};

const Ask: React.FC = () => {
  const a = M.ask || {};
  return (
    <More dur={120} k="Ask anything · offline" t="All of Thai Wikipedia on the box" sub="Answers come only from the article found, and the source is shown.">
      <Pop x={60} y={0}>
        <Card style={{width: 760, padding: '36px 42px'}}>
          <div style={{fontFamily: THAI, fontWeight: 700, fontSize: 40}}>{a.question || 'ภูเขาไฟเกิดจากอะไร'}</div>
          <div style={{fontSize: 28, color: C.mute}}>What causes volcanoes?</div>
          <div style={{marginTop: 24, background: '#FFF3D6', borderRadius: 24, padding: '22px 26px', border: `4px solid ${C.tur}`}}>
            <div style={{fontFamily: THAI, fontSize: 32, lineHeight: 1.45}}>{a.answer_th}</div>
            <div style={{fontSize: 24, color: C.mute, marginTop: 10, lineHeight: 1.4}}>{a.answer_en}</div>
          </div>
          <div style={{display: 'inline-block', marginTop: 20, background: C.ink, color: C.paper, borderRadius: 18, padding: '8px 20px', fontFamily: THAI, fontWeight: 700, fontSize: 28}}>
            วิกิพีเดีย · {a.source_title || 'ภูเขาไฟ'}
          </div>
        </Card>
      </Pop>
    </More>
  );
};

const Dash: React.FC = () => (
  <More dur={120} k="For the teacher" t="Who's stuck, at a glance" sub="Every child across every grade, plus a morning briefing that groups them by skill.">
    <Pop x={60} y={0}>
      <div style={{border: `8px solid ${C.ink}`, borderRadius: 28, overflow: 'hidden', boxShadow: `0 14px 0 ${C.sand}`, width: 860}}>
        <Img src={staticFile('shot-teacher-dashboard.jpg')} style={{width: '100%', display: 'block'}} />
      </div>
    </Pop>
  </More>
);

const Family: React.FC = () => (
  <More dur={260} k="For the family at home" t="Read aloud for grandparents" sub="In the Northeast nearly 1 child in 3 is raised by grandparents. One tap reads the report aloud, and a LINE message reaches parents in the city."
    audio="voice-family.wav" subs={['ช่วงนี้ต้น ทำใบงาน 1 ชุด เก่งเรื่องการทดแล้วค่ะ', 'Recently Ton did 1 worksheet and has mastered carrying. (the box reading Ton\'s family page)']}>
    <Pop x={60} y={0}><Phone src="x-4-family-ton.jpg" h={800} pos="top" /></Pop>
    <Pop delay={30} x={60} y={0}>
      <div style={{width: 420, border: `6px solid ${C.ink}`, borderRadius: 26, overflow: 'hidden', boxShadow: `0 10px 0 ${C.sand}`}}>
        <Img src={staticFile('x-6-copy-line.jpg')} style={{width: '100%', display: 'block'}} />
      </div>
    </Pop>
  </More>
);

const Proof: React.FC = () => {
  const tiles: [string, string, string][] = [
    ['70/70', 'answers read right on photo-realistic renders of our printed worksheets', C.leaf],
    ['92/92', 'on synthetic photos, every blank caught', C.leaf],
    ['3.2 s', 'per worksheet, on the Jetson', C.ink],
    ['$249', 'NVIDIA Jetson dev kit, one per school', C.terra],
    ['7–25 W', 'low enough for solar', C.tur],
    ['0', 'internet needed: data stays in the school', C.ink],
  ];
  return (
    <Scene dur={165}>
      <div style={{position: 'absolute', left: 140, top: 80}}><Title k="Measured on the box" t="It works today" w={1500} /></div>
      <div style={{position: 'absolute', left: 140, top: 330, display: 'grid', gridTemplateColumns: 'repeat(3, 520px)', gap: 40}}>
        {tiles.map(([n, l, c], i) => (
          <Pop key={n} delay={12 + i * 8} y={50}>
            <Card style={{height: 300, padding: '30px 38px'}}>
              <div style={{fontWeight: 900, fontSize: 96, color: c, lineHeight: 1.05}}>{n}</div>
              <div style={{fontSize: 30, lineHeight: 1.3, marginTop: 10}}>{l}</div>
            </Card>
          </Pop>
        ))}
      </div>
      <div style={{position: 'absolute', left: 140, bottom: 36, fontSize: 24, color: C.mute}}>Maths sheets. Children's own handwriting not yet measured; the Thai still needs a native-speaker review.</div>
    </Scene>
  );
};

const Real: React.FC = () => {
  const f = useCurrentFrame();
  const z = interpolate(f, [0, 150], [1.0, 1.12]);
  return (
    <Scene dur={150}>
      <div style={{position: 'absolute', left: 130, top: 190}}>
        <Title k="The real thing" t="And this one runs today" th="เครื่องจริง ใช้งานได้วันนี้"
          sub="The prototype: a bare Jetson dev kit, an OLED on four wires, and any phone on the box's WiFi." w={820} />
      </div>
      <Pop x={70} y={0} style={{position: 'absolute', left: 1080, top: 60}}>
        <div style={{width: 700, height: 900, borderRadius: 34, overflow: 'hidden', border: `8px solid ${C.ink}`, boxShadow: `0 14px 0 ${C.sand}`, transform: 'rotate(1.5deg)'}}>
          <Img src={staticFile('real-setup.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${z})`, transformOrigin: '45% 40%'}} />
        </div>
      </Pop>
      <Pop delay={40} y={60} style={{position: 'absolute', left: 930, top: 700}}>
        <div style={{width: 330, height: 330, borderRadius: 40, overflow: 'hidden', border: `7px solid ${C.ink}`, boxShadow: `0 12px 0 ${C.sand}, 0 0 0 10px ${C.tur}`, transform: 'rotate(-3deg)'}}>
          <Img src={staticFile('oled-closeup.jpg')} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        </div>
      </Pop>
    </Scene>
  );
};

const Close: React.FC = () => (
  <Scene dur={150} bg={C.night}>
    <div style={{position: 'absolute', left: 140, top: 250, width: 1050}}>
      <Pop><div style={{fontWeight: 900, fontSize: 92, lineHeight: 1.1, color: C.paper}}>The satellite brings the lesson.</div></Pop>
      <Pop delay={16}><div style={{fontWeight: 900, fontSize: 92, lineHeight: 1.1, color: C.tur, marginTop: 10}}>Khru Chang lets the children ask it questions.</div></Pop>
      <Pop delay={34}><div style={{fontSize: 36, color: C.blush, marginTop: 50}}><span style={{fontFamily: THAI, fontWeight: 700}}>ครูช้าง</span> · Khru Chang · Harry + Patrick</div></Pop>
    </div>
    <Pop delay={10} x={60} y={0} style={{position: 'absolute', right: 140, top: 330}}>
      <Oled frames={['celebrate-0', 'celebrate-1']} every={14} w={460} />
    </Pop>
  </Scene>
);

const DUR = {hook: 150, problem: 180, meet: 240, inside: 210, photo: 120, boxes: 120, strip: 120, result: 420, practise: 150,
  coding: 120, ask: 120, dash: 120, family: 260, proof: 165, real: 150, close: 150};
export const TOTAL = Object.values(DUR).reduce((a, b) => a + b, 0);

export const KhruChang: React.FC = () => (
  <AbsoluteFill style={{background: C.cream}}>
    <Series>
      <Series.Sequence durationInFrames={DUR.hook}><Hook /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.problem}><Problem /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.meet}><Meet /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.inside}><Inside /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.photo}>
        <PhotoStep dur={DUR.photo} img="handdrawn-photo.jpg" k="Step 1 · a real photo" t="Fah photographs her worksheet" th="ฟ้าถ่ายรูปใบงาน"
          sub="Hand-drawn boxes. One answer wrong, one left blank." />
      </Series.Sequence>
      <Series.Sequence durationInFrames={DUR.boxes}>
        <PhotoStep dur={DUR.boxes} img="handdrawn-boxes.jpg" k="Step 2 · code, not AI" t="Find the boxes, measure the ink" th="กล่องว่าง = ยังไม่ได้ตอบ"
          sub="A blank box is decided by code, so it can never be marked right." extra={<InkBars />} />
      </Series.Sequence>
      <Series.Sequence durationInFrames={DUR.strip}><Strip /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.result}><Result /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.practise}><Practise /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.coding}><Coding /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.ask}><Ask /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.dash}><Dash /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.family}><Family /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.proof}><Proof /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.real}><Real /></Series.Sequence>
      <Series.Sequence durationInFrames={DUR.close}><Close /></Series.Sequence>
    </Series>
  </AbsoluteFill>
);

