import React, {useId} from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';

export interface SceneItem {
  label: string;
  sublabel?: string;
  value?: number;
  active?: boolean;
}

export interface ScenePoint {
  label: string;
  value: number;
}

export interface SceneProps {
  title?: string;
  eyebrow?: string;
  metricValue?: string | number;
  metricUnit?: string;
  subtitle?: string;
  accent?: string;
  secondary?: string;
  isLight?: boolean;
  items?: SceneItem[];
  points?: ScenePoint[];
  highlightPhrase?: string;
  durationFrames?: number;
}

export interface TrueChartSceneProps extends SceneProps {
  mode?: 'bar' | 'line' | 'vs_split';
}

export interface RadarCrossSectionSceneProps extends SceneProps {
  projectile?: 'missile' | 'jet' | 'ball';
}

const W = 1080;
const H = 1920;
const SAFE_TOP = 165;
const SAFE_BOTTOM = 470;
const SIDE = 72;
const FONT = '-apple-system, BlinkMacSystemFont, "SF Pro Display", Inter, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
const SERIF = '"New York", "Iowan Old Style", Charter, Georgia, "Times New Roman", serif';
const CLAMP = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

interface Theme {
  bg: string;
  bgEdge: string;
  ink: string;
  muted: string;
  faint: string;
  glass: string;
  glassStrong: string;
  rim: string;
  shadow: string;
  accent: string;
  secondary: string;
  isLight: boolean;
}

const makeTheme = (p: SceneProps): Theme => {
  const light = p.isLight ?? false;
  return {
    bg: light ? '#F6F4EF' : '#0B1020',
    bgEdge: light ? '#E6E2D8' : '#04060D',
    ink: light ? '#12141A' : '#F5F7FF',
    muted: light ? '#5B6070' : '#9AA4C0',
    faint: light ? 'rgba(18,20,26,0.12)' : 'rgba(255,255,255,0.11)',
    glass: light ? 'rgba(255,255,255,0.66)' : 'rgba(255,255,255,0.055)',
    glassStrong: light ? '#FFFFFF' : '#171E33',
    rim: light ? 'rgba(255,255,255,0.9)' : 'rgba(255,255,255,0.14)',
    shadow: light ? 'rgba(40,36,24,0.18)' : 'rgba(0,0,0,0.55)',
    accent: p.accent ?? (light ? '#E5484D' : '#4DE1FF'),
    secondary: p.secondary ?? (light ? '#3355FF' : '#FF7A59'),
    isLight: light,
  };
};

const useScene = (props: SceneProps) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const duration = Math.max(45, props.durationFrames ?? durationInFrames);
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '');
  const enter = (delay: number, damping = 16, stiffness = 120): number =>
    spring({frame: frame - delay, fps, config: {damping, stiffness, mass: 0.8}});
  const progress = (from: number, to: number): number =>
    interpolate(frame, [from * duration, to * duration], [0, 1], {...CLAMP, easing: Easing.bezier(0.65, 0, 0.2, 1)});
  return {frame, fps, duration, uid, enter, progress, theme: makeTheme(props)};
};

const rise = (s: number, distance = 60): React.CSSProperties => ({
  opacity: Math.min(1, Math.max(0, s * 1.4)),
  transform: `translateY(${(1 - s) * distance}px)`,
  filter: `blur(${Math.max(0, 1 - s) * 12}px)`,
});

const formatNumber = (n: number, decimals?: number): string =>
  n.toLocaleString('en-US', {
    minimumFractionDigits: decimals ?? 0,
    maximumFractionDigits: decimals ?? 2,
  });

const toNumber = (v: string | number | undefined): number | null => {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  if (typeof v !== 'string' || v.trim() === '') return null;
  const m = v.replace(/,/g, '').match(/-?\d+(?:\.\d+)?/);
  if (!m) return null;
  const n = Number(m[0]);
  return Number.isFinite(n) ? n : null;
};

const countUp = (v: string | number, t: number): string => {
  const n = toNumber(v);
  if (n === null) return String(v);
  const rawStr = String(v);
  const decimals = rawStr.match(/\d+\.(\d+)/)?.[1]?.length ?? 0;
  const text = formatNumber(n * Math.min(1, t), decimals);
  const formatted = !rawStr.includes(',') ? text.replace(/,/g, '') : text;
  if (typeof v === 'string') {
    return rawStr.replace(/-?\d[\d,]*(?:\.\d+)?/, formatted);
  }
  return formatted;
};

const fitSize = (text: string, max: number, min: number, comfortable: number): number =>
  Math.max(min, Math.min(max, max * Math.sqrt(comfortable / Math.max(1, text.length))));

const clampLines = (lines: number): React.CSSProperties => ({
  display: '-webkit-box',
  WebkitLineClamp: lines,
  WebkitBoxOrient: 'vertical',
  overflow: 'hidden',
});

const Backdrop: React.FC<{theme: Theme; frame: number}> = ({theme, frame}) => (
  <AbsoluteFill style={{background: `radial-gradient(130% 90% at 50% 38%, ${theme.bg} 0%, ${theme.bgEdge} 100%)`}}>
    {[theme.accent, theme.secondary].map((color, i) => (
      <div
        key={i}
        style={{
          position: 'absolute',
          width: 900,
          height: 900,
          borderRadius: '50%',
          left: (i === 0 ? -360 : 520) + Math.sin(frame / 70 + i * 2) * 60,
          top: (i === 0 ? 180 : 920) + Math.cos(frame / 90 + i) * 70,
          background: `radial-gradient(circle, ${color} 0%, transparent 68%)`,
          opacity: theme.isLight ? 0.14 : 0.18,
        }}
      />
    ))}
    <svg width={W} height={H} style={{position: 'absolute', opacity: theme.isLight ? 0.5 : 0.35}}>
      {Array.from({length: 150}, (_, i) => (
        <circle key={i} cx={random(`gx${i}`) * W} cy={random(`gy${i}`) * H} r={random(`gr${i}`) * 1.8 + 0.5} fill={theme.muted} />
      ))}
    </svg>
  </AbsoluteFill>
);

interface FrameProps {
  props: SceneProps;
  children: React.ReactNode;
  hideHeader?: boolean;
  hideFooter?: boolean;
  metric?: string | number;
}

const STAGE_TOP = 445;
const STAGE_H = 695;
const STAGE_W = W - SIDE * 2;

const SceneFrame: React.FC<FrameProps> = ({props, children, hideHeader, hideFooter, metric}) => {
  const {frame, duration, enter, progress, theme} = useScene(props);
  const exit = interpolate(frame, [duration - 3, duration], [1, 0.94], CLAMP);
  const camera = interpolate(frame, [0, duration], [1, 1.025], CLAMP);
  const shownMetric = metric ?? props.metricValue;
  const metricText = shownMetric === undefined ? '' : `${shownMetric}${props.metricUnit ?? ''}`;
  return (
    <AbsoluteFill style={{fontFamily: FONT, color: theme.ink, overflow: 'hidden'}}>
      <Backdrop theme={theme} frame={frame} />
      <AbsoluteFill style={{opacity: exit}}>
        {!hideHeader && (
          <div style={{position: 'absolute', top: SAFE_TOP, left: SIDE, right: SIDE, height: STAGE_TOP - SAFE_TOP - 16}}>
            {props.eyebrow && (
              <div style={{...rise(enter(0), 30), display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16}}>
                <div style={{width: 48 * enter(4), height: 7, borderRadius: 4, background: theme.accent, boxShadow: `0 0 22px ${theme.accent}`}} />
                <div style={{fontSize: 28, fontWeight: 700, letterSpacing: 5, textTransform: 'uppercase', color: theme.accent}}>{props.eyebrow}</div>
              </div>
            )}
            {props.title && (
              <div style={{...clampLines(3), fontSize: fitSize(props.title, 76, 48, 34), fontWeight: 800, lineHeight: 1.06, letterSpacing: -2}}>
                {props.title.split(' ').map((word, i) => (
                  <span key={i} style={{display: 'inline-block', marginRight: '0.25em', ...rise(enter(4 + i * 2), 44)}}>
                    {word}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
        <AbsoluteFill style={{transform: `scale(${camera})`, transformOrigin: '50% 45%'}}>{children}</AbsoluteFill>
        {!hideFooter && (
          <div style={{position: 'absolute', left: SIDE, right: SIDE, bottom: SAFE_BOTTOM, textAlign: 'center'}}>
            {shownMetric !== undefined && String(shownMetric).trim() !== '' && (
              <div style={{...rise(enter(16), 46), display: 'flex', justifyContent: 'center', alignItems: 'baseline', gap: 16, whiteSpace: 'nowrap'}}>
                <span
                  style={{
                    fontSize: fitSize(metricText, 118, 60, 8),
                    fontWeight: 850,
                    letterSpacing: -3,
                    lineHeight: 1,
                    fontVariantNumeric: 'tabular-nums',
                    textShadow: theme.isLight ? 'none' : `0 0 48px ${theme.accent}88`,
                  }}
                >
                  {metric === undefined ? countUp(shownMetric, progress(0.12, 0.58)) : shownMetric}
                </span>
                {props.metricUnit && <span style={{fontSize: 42, fontWeight: 700, color: theme.accent}}>{props.metricUnit}</span>}
              </div>
            )}
            {props.subtitle && (
              <div style={{...rise(enter(22), 34), ...clampLines(2), marginTop: 12, fontSize: 32, lineHeight: 1.32, fontWeight: 500, color: theme.muted}}>
                {props.subtitle}
              </div>
            )}
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const glassStyle = (theme: Theme, radius = 40): React.CSSProperties => ({
  background: theme.glass,
  borderRadius: radius,
  boxShadow: `inset 0 1.5px 0 ${theme.rim}, 0 40px 90px -30px ${theme.shadow}`,
  backdropFilter: 'blur(24px)',
});

const Stage: React.FC<{children: React.ReactNode; style?: React.CSSProperties}> = ({children, style}) => (
  <div style={{position: 'absolute', top: STAGE_TOP, left: SIDE, width: STAGE_W, height: STAGE_H, ...style}}>{children}</div>
);

const Glow: React.FC<{id: string; blur?: number}> = ({id, blur = 10}) => (
  <filter id={id} filterUnits="userSpaceOnUse" x={-200} y={-200} width={1400} height={1200}>
    <feGaussianBlur stdDeviation={blur} result="b" />
    <feMerge>
      <feMergeNode in="b" />
      <feMergeNode in="SourceGraphic" />
    </feMerge>
  </filter>
);

const polar = (cx: number, cy: number, r: number, deg: number): [number, number] => {
  const a = ((deg - 90) * Math.PI) / 180;
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
};

const arcPath = (cx: number, cy: number, r: number, from: number, sweep: number): string => {
  const s = Math.min(359.9, Math.max(0.01, sweep));
  const [x1, y1] = polar(cx, cy, r, from);
  const [x2, y2] = polar(cx, cy, r, from + s);
  return `M ${x1} ${y1} A ${r} ${r} 0 ${s > 180 ? 1 : 0} 1 ${x2} ${y2}`;
};

const wrap24 = (h: number): number => ((h % 24) + 24) % 24;

const clockText = (h: number): string => {
  const minutes = Math.round(wrap24(h) * 60) % 1440;
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
};

export const WorldClockScene: React.FC<SceneProps> = (props) => {
  const {uid, enter, progress, theme, frame} = useScene(props);
  const a: SceneItem = props.items?.[0] ?? {label: 'IST (India)', value: 5.5};
  const b: SceneItem = props.items?.[1] ?? {label: 'EST (US)', value: -5};
  const offsetA = a.value ?? 5.5;
  const offsetB = b.value ?? -5;
  const metricHours = toNumber(props.metricValue);
  const span = Math.min(24, Math.max(1, metricHours !== null && metricHours <= 24 ? metricHours : Math.abs(offsetA - offsetB)));
  const sweep = progress(0.12, 0.78);
  const startA = 9;
  const nowA = startA + span * sweep;
  const nowB = nowA - offsetA + offsetB;
  const cx = STAGE_W / 2;
  const cy = 262;
  const dial = enter(6, 14, 90);
  const rings = [
    {r: 214, hour: nowA, color: theme.accent, from: startA},
    {r: 162, hour: nowB, color: theme.secondary, from: startA - offsetA + offsetB},
  ];
  return (
    <SceneFrame props={props}>
      <Stage>
        <svg width={STAGE_W} height={526} style={{overflow: 'visible', transform: `scale(${0.82 + 0.18 * dial})`, opacity: dial}}>
          <defs>
            <Glow id={`${uid}g`} blur={11} />
          </defs>
          <circle cx={cx} cy={cy} r={255} fill={theme.glass} stroke={theme.rim} strokeWidth={1.5} />
          {Array.from({length: 96}, (_, i) => {
            const major = i % 4 === 0;
            const [x1, y1] = polar(cx, cy, 247, i * 3.75);
            const [x2, y2] = polar(cx, cy, major ? 232 : 239, i * 3.75);
            return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} stroke={major ? theme.muted : theme.faint} strokeWidth={major ? 3 : 2} opacity={enter(8 + i * 0.25)} />;
          })}
          {Array.from({length: 8}, (_, i) => {
            const [x, y] = polar(cx, cy, 114, i * 45);
            return (
              <text key={i} x={x} y={y + 8} textAnchor="middle" fontSize={22} fontWeight={700} fill={theme.muted}>
                {String(i * 3).padStart(2, '0')}
              </text>
            );
          })}
          {rings.map((ring, i) => {
            const angle = wrap24(ring.hour) * 15;
            const from = wrap24(ring.from) * 15;
            const [hx, hy] = polar(cx, cy, ring.r, angle);
            return (
              <g key={i}>
                <circle cx={cx} cy={cy} r={ring.r} fill="none" stroke={theme.faint} strokeWidth={24} />
                {span * sweep > 0.01 && (
                  <path d={arcPath(cx, cy, ring.r, from, span * sweep * 15)} fill="none" stroke={ring.color} strokeWidth={24} strokeLinecap="round" filter={`url(#${uid}g)`} />
                )}
                {[3, 2, 1].map((k) => {
                  const [tx, ty] = polar(cx, cy, ring.r, angle - k * 4 * Math.sin(Math.PI * sweep));
                  return <circle key={k} cx={tx} cy={ty} r={18 - k * 2} fill={ring.color} opacity={0.22 - k * 0.04} />;
                })}
                <circle cx={hx} cy={hy} r={18 + Math.sin(frame / 6) * 1.5} fill="#FFFFFF" stroke={ring.color} strokeWidth={7} filter={`url(#${uid}g)`} />
              </g>
            );
          })}
          <text x={cx} y={cy + 4} textAnchor="middle" fontSize={48} fontWeight={850} fill={theme.ink} style={{fontVariantNumeric: 'tabular-nums'}}>
            {formatNumber(span * sweep, Number.isInteger(span) ? 0 : 1)}h
          </text>
          <text x={cx} y={cy + 38} textAnchor="middle" fontSize={19} fontWeight={700} letterSpacing={4} fill={theme.muted}>
            ACTIVE WINDOW
          </text>
        </svg>
        <div style={{display: 'flex', gap: 24, marginTop: 10}}>
          {[
            {zone: a, hour: nowA, color: theme.accent},
            {zone: b, hour: nowB, color: theme.secondary},
          ].map((card, i) => (
            <div key={i} style={{...glassStyle(theme, 28), ...rise(enter(16 + i * 5)), flex: 1, padding: '16px 26px'}}>
              <div style={{display: 'flex', alignItems: 'center', gap: 12, fontSize: 25, fontWeight: 700, color: theme.muted}}>
                <div style={{width: 15, height: 15, borderRadius: 8, background: card.color, boxShadow: `0 0 18px ${card.color}`}} />
                {card.zone.label}
              </div>
              <div style={{fontSize: 60, fontWeight: 800, letterSpacing: -2, fontVariantNumeric: 'tabular-nums'}}>{clockText(card.hour)}</div>
            </div>
          ))}
        </div>
      </Stage>
    </SceneFrame>
  );
};

export const CalendarBlocksScene: React.FC<SceneProps> = (props) => {
  const {enter, progress, theme, frame} = useScene(props);
  const unit = (props.metricUnit ?? 'days').trim();
  const singular = unit.replace(/s$/i, '') || 'day';
  const count = Math.min(31, Math.max(2, Math.round(toNumber(props.metricValue) ?? 7)));
  const blocks: SceneItem[] = props.items?.length ? props.items.slice(0, 31) : Array.from({length: count}, (_, i) => ({label: String(i + 1), sublabel: singular}));
  const n = blocks.length;
  const cols = n <= 4 ? 2 : n <= 9 ? 3 : n <= 20 ? 4 : 5;
  const rows = Math.ceil(n / cols);
  const gap = n > 20 ? 14 : 22;
  const size = Math.min((STAGE_W - gap * (cols - 1)) / cols, (STAGE_H - 40 - gap * (rows - 1)) / rows, 280);
  const cursor = progress(0.18, 0.8) * (n - 1);
  const hasExplicit = blocks.some((x) => x.active);
  const step = Math.min(3, 34 / n);
  return (
    <SceneFrame props={props}>
      <Stage style={{display: 'flex', flexWrap: 'wrap', alignContent: 'center', justifyContent: 'center', gap, perspective: 1400}}>
        {blocks.map((block, i) => {
          const flip = enter(8 + i * step, 13, 110);
          const reached = cursor >= i - 0.5;
          const active = hasExplicit ? Boolean(block.active) && reached : Math.round(cursor) === i;
          const passed = !hasExplicit && reached && !active;
          const pop = active ? 1.07 + Math.sin(frame / 7) * 0.012 : 1;
          return (
            <div
              key={i}
              style={{
                width: size,
                height: size,
                position: 'relative',
                zIndex: active ? 2 : 1,
                opacity: Math.min(1, flip * 1.6),
                transform: `rotateX(${(1 - flip) * -105}deg) translateZ(${active ? 40 : 0}px) scale(${pop})`,
                transformOrigin: '50% 0%',
                borderRadius: size * 0.17,
                background: active ? `linear-gradient(150deg, ${theme.accent}, ${theme.secondary})` : theme.glassStrong,
                boxShadow: active
                  ? `0 0 ${size * 0.35}px ${theme.accent}AA, inset 0 2px 0 rgba(255,255,255,0.5)`
                  : `inset 0 1.5px 0 ${theme.rim}, 0 ${size * 0.08}px 0 ${theme.faint}, 0 24px 40px -18px ${theme.shadow}`,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'center',
                alignItems: 'center',
                color: active ? '#FFFFFF' : theme.ink,
                overflow: 'hidden',
              }}
            >
              <div style={{position: 'absolute', top: 0, left: 0, right: 0, height: size * 0.13, background: passed ? theme.accent : theme.faint}} />
              <div style={{fontSize: Math.min(size * 0.4, (size * 1.35) / Math.max(1, block.label.length)), fontWeight: 850, letterSpacing: -1, marginTop: size * 0.08}}>{block.label}</div>
              {block.sublabel && size > 105 && (
                <div style={{fontSize: size * 0.11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: 2, opacity: 0.65}}>{block.sublabel}</div>
              )}
              <div style={{position: 'absolute', top: '56%', left: 0, right: 0, height: 2, background: theme.shadow, opacity: 0.18}} />
            </div>
          );
        })}
      </Stage>
    </SceneFrame>
  );
};

const wavePath = (y: number, amp: number, phase: number, close: boolean): string => {
  const pts = Array.from({length: 61}, (_, i) => {
    const x = (i / 60) * STAGE_W;
    return `${i === 0 ? 'M' : 'L'} ${x} ${y + Math.sin(i * 0.52 + phase) * amp + Math.sin(i * 0.21 - phase * 0.6) * amp * 0.5}`;
  }).join(' ');
  return close ? `${pts} L ${STAGE_W} ${STAGE_H} L 0 ${STAGE_H} Z` : pts;
};

export const RadarCrossSectionScene: React.FC<RadarCrossSectionSceneProps> = (props) => {
  const {frame, fps, duration, uid, enter, progress, theme} = useScene(props);
  const kind = props.projectile ?? 'missile';
  const seaY = 515;
  const radar = {x: 808, y: 385};
  const start = {x: 40, y: kind === 'ball' ? 315 : 465};
  const target = {x: 790, y: 472};
  const flight = progress(0.16, 0.72);
  const impactFrame = Math.round(duration * 0.72);
  const impact = spring({frame: frame - impactFrame, fps, config: {damping: 200}, durationInFrames: 28});
  const hit = frame >= impactFrame;
  const shake = hit ? Math.sin(frame * 2.4) * 12 * Math.max(0, 1 - (frame - impactFrame) / 16) : 0;
  const position = (t: number): {x: number; y: number} => {
    const x = start.x + (target.x - start.x) * t;
    if (kind === 'ball') {
      const bounce = 0.6;
      const y =
        t < bounce
          ? start.y + (seaY - 14 - start.y) * Math.pow(t / bounce, 2)
          : seaY - 14 + (target.y - seaY + 14) * ((t - bounce) / (1 - bounce)) - Math.sin(Math.PI * ((t - bounce) / (1 - bounce))) * 62;
      return {x, y};
    }
    return {x, y: start.y + (target.y - start.y) * t + Math.sin(t * Math.PI * 5) * 7 * (1 - t)};
  };
  const now = position(flight);
  const ahead = position(Math.min(1, flight + 0.01));
  const behind = position(Math.max(0, flight - 0.01));
  const heading = (Math.atan2(ahead.y - behind.y, ahead.x - behind.x) * 180) / Math.PI;
  const trail = Array.from({length: 60}, (_, i) => position((flight * i) / 59));
  const beam = 276 + Math.sin(frame / 17) * 15;
  const cone = (deg: number): string => {
    const rad = (deg * Math.PI) / 180;
    return `${radar.x + Math.cos(rad - Math.PI / 2) * 760},${radar.y + Math.sin(rad - Math.PI / 2) * 760}`;
  };
  const labels = [
    {text: props.items?.[0]?.label ?? (kind === 'ball' ? 'Batter reaction window' : 'Enemy radar horizon'), color: theme.secondary, x: 40, y: 46},
    {text: props.items?.[1]?.label ?? (kind === 'ball' ? 'Yorker trajectory' : 'Sea-skimming path'), color: theme.accent, x: 40, y: 575},
    {text: props.items?.[2]?.label ?? (kind === 'ball' ? '22-yard pitch' : 'Sea level (10m)'), color: theme.muted, x: 40, y: 632},
  ];
  return (
    <SceneFrame props={props}>
      <Stage style={{...glassStyle(theme, 48), ...rise(enter(6), 70), overflow: 'hidden'}}>
        <svg width={STAGE_W} height={STAGE_H} style={{transform: `translate(${shake}px, ${shake * 0.4}px)`}}>
          <defs>
            <Glow id={`${uid}g`} blur={9} />
            <radialGradient id={`${uid}cone`} gradientUnits="userSpaceOnUse" cx={radar.x} cy={radar.y} r={760}>
              <stop offset="0%" stopColor={theme.secondary} stopOpacity={0.6} />
              <stop offset="100%" stopColor={theme.secondary} stopOpacity={0.02} />
            </radialGradient>
            <linearGradient id={`${uid}sea`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={theme.accent} stopOpacity={0.4} />
              <stop offset="100%" stopColor={theme.accent} stopOpacity={0.03} />
            </linearGradient>
          </defs>
          {Array.from({length: 10}, (_, i) => (
            <line key={`v${i}`} x1={i * 104} y1={0} x2={i * 104} y2={STAGE_H} stroke={theme.faint} />
          ))}
          {Array.from({length: 8}, (_, i) => (
            <line key={`h${i}`} x1={0} y1={i * 104} x2={STAGE_W} y2={i * 104} stroke={theme.faint} />
          ))}
          <polygon points={`${radar.x},${radar.y} ${cone(beam - 17)} ${cone(beam + 17)}`} fill={`url(#${uid}cone)`} opacity={enter(12)} />
          <line x1={radar.x} y1={radar.y} x2={Number(cone(beam + 17).split(',')[0])} y2={Number(cone(beam + 17).split(',')[1])} stroke={theme.secondary} strokeWidth={4} filter={`url(#${uid}g)`} />
          {[0, 1, 2].map((i) => {
            const t = ((frame + i * 20) % 60) / 60;
            return <path key={i} d={arcPath(radar.x, radar.y, 60 + t * 520, beam - 17, 34)} fill="none" stroke={theme.secondary} strokeWidth={3} opacity={(1 - t) * 0.6} />;
          })}
          <path d={`M 766 ${seaY} L 784 ${radar.y + 40} L 832 ${radar.y + 40} L 856 ${seaY} Z`} fill={theme.muted} />
          <rect x={radar.x - 5} y={radar.y} width={10} height={44} fill={theme.muted} />
          <ellipse cx={radar.x} cy={radar.y} rx={14} ry={40} fill={theme.ink} transform={`rotate(${beam - 270} ${radar.x} ${radar.y})`} />
          <polyline points={trail.map((p) => `${p.x},${p.y}`).join(' ')} fill="none" stroke={theme.accent} strokeWidth={4} strokeDasharray="14 12" opacity={0.7} />
          {!hit &&
            flight > 0 &&
            [5, 4, 3, 2, 1].map((k) => {
              const p = position(Math.max(0, flight - k * 0.016));
              return <circle key={k} cx={p.x} cy={p.y} r={15 - k * 2} fill={theme.accent} opacity={0.5 - k * 0.08} />;
            })}
          {!hit && (
            <g transform={`translate(${now.x} ${now.y}) rotate(${kind === 'ball' ? 0 : heading})`} filter={`url(#${uid}g)`}>
              {kind === 'ball' && <circle r={18} fill={theme.ink} stroke={theme.accent} strokeWidth={5} />}
              {kind === 'missile' && (
                <>
                  <path d="M -42 -9 L 22 -9 L 46 0 L 22 9 L -42 9 Z" fill={theme.ink} />
                  <path d="M -42 -9 L -54 -22 L -24 -9 Z M -42 9 L -54 22 L -24 9 Z" fill={theme.accent} />
                  <path d={`M -42 -6 L ${-76 - (frame % 3) * 7} 0 L -42 6 Z`} fill={theme.secondary} />
                </>
              )}
              {kind === 'jet' && <path d="M 52 0 L 14 -8 L -18 -42 L -32 -42 L -16 -9 L -38 -7 L -52 -22 L -58 -22 L -50 0 L -58 22 L -52 22 L -38 7 L -16 9 L -32 42 L -18 42 L 14 8 Z" fill={theme.ink} />}
            </g>
          )}
          <path d={wavePath(seaY, 8, frame / 9, true)} fill={`url(#${uid}sea)`} />
          <path d={wavePath(seaY, 8, frame / 9, false)} fill="none" stroke={theme.accent} strokeWidth={4} filter={`url(#${uid}g)`} />
          <path d={wavePath(seaY + 44, 6, -frame / 13, false)} fill="none" stroke={theme.accent} strokeWidth={2} opacity={0.3} />
          {hit && (
            <g>
              {[0, 1, 2].map((i) => {
                const t = Math.max(0, Math.min(1, impact * 1.5 - i * 0.22));
                return <circle key={i} cx={target.x} cy={target.y} r={t * (230 - i * 40)} fill="none" stroke={i === 1 ? theme.secondary : theme.ink} strokeWidth={14 * (1 - t)} opacity={1 - t} filter={`url(#${uid}g)`} />;
              })}
              {Array.from({length: 22}, (_, i) => {
                const angle = Math.PI + random(`a${i}`) * Math.PI;
                const reach = 70 + random(`d${i}`) * 170;
                const x = target.x + Math.cos(angle) * reach * impact;
                const y = target.y + Math.sin(angle) * reach * impact + 90 * impact * impact;
                return <line key={i} x1={x} y1={y} x2={x - Math.cos(angle) * 28 * (1 - impact)} y2={y - Math.sin(angle) * 28 * (1 - impact)} stroke={theme.secondary} strokeWidth={6} strokeLinecap="round" opacity={1 - impact} />;
              })}
              <circle cx={target.x} cy={target.y} r={34 + impact * 60} fill="#FFF3C4" opacity={Math.max(0, 1 - impact * 1.6)} filter={`url(#${uid}g)`} />
            </g>
          )}
        </svg>
        {labels.map((label, i) => (
          <div key={i} style={{...rise(enter(16 + i * 6), 24), position: 'absolute', left: label.x, top: label.y, display: 'flex', alignItems: 'center', gap: 14, fontSize: 26, fontWeight: 700, color: theme.ink}}>
            <div style={{width: 28, height: 8, borderRadius: 4, background: label.color, boxShadow: `0 0 16px ${label.color}`}} />
            {label.text}
          </div>
        ))}
      </Stage>
    </SceneFrame>
  );
};

export const NationNodesScene: React.FC<SceneProps> = (props) => {
  const {frame, duration, uid, enter, progress, theme} = useScene(props);
  const target = toNumber(props.metricValue) ?? props.items?.length ?? 27;
  const total = Math.min(48, Math.max(4, props.items?.length ?? Math.round(target)));
  const cx = STAGE_W / 2;
  const cy = STAGE_H / 2;
  const nodes = Array.from({length: total}, (_, i) => {
    const r = Math.sqrt((i + 0.35) / total);
    const angle = i * 2.399963;
    return {x: cx + Math.cos(angle) * r * 390, y: cy + Math.sin(angle) * r * 285, label: props.items?.[i]?.label};
  });
  const links = nodes.slice(1).map((node, index) => {
    const i = index + 1;
    const ranked = nodes
      .slice(0, i)
      .map((other, j) => ({j, d: Math.hypot(other.x - node.x, other.y - node.y)}))
      .sort((p, q) => p.d - q.d);
    return ranked.slice(0, 2).map((r) => ({from: r.j, to: i}));
  }).flat();
  const reveal = progress(0.1, 0.76);
  const lit = reveal * total;
  const radius = total > 36 ? 13 : 19;
  const counter = formatNumber(Math.round(target * reveal));
  return (
    <SceneFrame props={props} metric={counter}>
      <Stage style={{...glassStyle(theme, 48), ...rise(enter(6), 70)}}>
        <svg width={STAGE_W} height={STAGE_H} style={{overflow: 'visible'}}>
          <defs>
            <Glow id={`${uid}g`} blur={9} />
          </defs>
          {[115, 220, 310].map((r, i) => (
            <ellipse key={r} cx={cx} cy={cy} rx={r * 1.27} ry={r} fill="none" stroke={theme.faint} strokeWidth={1.5} strokeDasharray="4 12" strokeDashoffset={frame * (i % 2 ? 0.6 : -0.6)} />
          ))}
          {links.map((link, i) => {
            const a = nodes[link.from];
            const b = nodes[link.to];
            const t = Math.max(0, Math.min(1, lit - link.to));
            const pulse = ((frame + i * 11) % 45) / 45;
            return (
              <g key={i}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={theme.faint} strokeWidth={2} opacity={enter(8 + i * 0.2)} />
                {t > 0 && <line x1={a.x} y1={a.y} x2={a.x + (b.x - a.x) * t} y2={a.y + (b.y - a.y) * t} stroke={theme.accent} strokeWidth={3} opacity={0.55} />}
                {t === 1 && i % 3 === 0 && <circle cx={a.x + (b.x - a.x) * pulse} cy={a.y + (b.y - a.y) * pulse} r={5} fill={theme.secondary} filter={`url(#${uid}g)`} />}
              </g>
            );
          })}
          {nodes.map((node, i) => {
            const onAt = duration * 0.1 + (i / total) * duration * 0.55;
            const appear = enter(8 + i * (24 / total));
            const on = lit > i + 0.05;
            const burst = on ? Math.max(0, Math.min(1, lit - i)) : 0;
            const pop = on ? enter(Math.min(onAt, frame), 9, 170) : 0;
            return (
              <g key={i} opacity={appear}>
                {on && burst < 1 && <circle cx={node.x} cy={node.y} r={radius + burst * 38} fill="none" stroke={theme.accent} strokeWidth={4} opacity={1 - burst} />}
                <circle cx={node.x} cy={node.y} r={radius * (on ? 1 + 0.25 * Math.min(1.2, pop) : 0.8)} fill={on ? theme.accent : theme.glassStrong} stroke={on ? '#FFFFFF' : theme.muted} strokeWidth={on ? 4 : 2} filter={on ? `url(#${uid}g)` : undefined} />
                {node.label && (total <= 30 || i % 2 === 0) && (
                  <text x={node.x} y={node.y + radius + 26} textAnchor="middle" fontSize={19} fontWeight={750} fill={on ? theme.ink : theme.muted} stroke={theme.bg} strokeWidth={5} paintOrder="stroke">
                    {node.label}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </Stage>
    </SceneFrame>
  );
};

const niceStep = (range: number): number => {
  const raw = range / 4;
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const r = raw / magnitude;
  return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 2.5 ? 2.5 : r <= 5 ? 5 : 10) * magnitude;
};

const compact = (n: number): string => new Intl.NumberFormat('en-US', {notation: 'compact', maximumFractionDigits: 2}).format(n);

const shortValue = (n: number): string => (Math.abs(n) >= 10000 ? compact(n) : formatNumber(n));

export const TrueChartScene: React.FC<TrueChartSceneProps> = (props) => {
  const {uid, enter, progress, theme, frame} = useScene(props);
  const mode = props.mode ?? 'bar';
  const points = (props.points ?? []).filter((p) => Number.isFinite(p.value));
  const unit = props.metricUnit ?? '';

  if (points.length === 0 || (mode === 'vs_split' && points.length < 2)) {
    return (
      <SceneFrame props={props}>
        <Stage style={{...glassStyle(theme, 48), display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 40, fontWeight: 700, color: theme.muted}}>
          {props.metricValue || 'VERIFIED METRIC'}
        </Stage>
      </SceneFrame>
    );
  }

  if (mode === 'vs_split') {
    const pair = points.slice(0, 2);
    const largest = Math.max(...pair.map((p) => Math.abs(p.value))) || 1;
    const winner = pair[0].value >= pair[1].value ? 0 : 1;
    const grow = progress(0.12, 0.62);
    return (
      <SceneFrame props={props}>
        <Stage style={{display: 'flex', gap: 28}}>
          {pair.map((p, i) => {
            const color = i === 0 ? theme.accent : theme.secondary;
            const s = enter(6 + i * 6, 15, 100);
            const barH = (Math.abs(p.value) / largest) * 420 * grow;
            return (
              <div key={i} style={{...glassStyle(theme, 44), flex: 1, position: 'relative', opacity: s, transform: `translateX(${(1 - s) * (i === 0 ? -220 : 220)}px)`}}>
                <div style={{position: 'absolute', top: 30, left: 20, right: 20, textAlign: 'center'}}>
                  <div style={{...clampLines(2), fontSize: 34, fontWeight: 750, lineHeight: 1.15}}>{p.label}</div>
                </div>
                <div style={{position: 'absolute', bottom: 36, left: 56, right: 56, height: barH, borderRadius: 28, background: `linear-gradient(180deg, ${color}, ${color}44)`, boxShadow: i === winner ? `0 0 70px ${color}88` : 'none'}} />
                <div style={{position: 'absolute', bottom: 56 + barH, left: 0, right: 0, textAlign: 'center', fontSize: fitSize(shortValue(p.value) + unit, 68, 38, 6), fontWeight: 850, letterSpacing: -2, fontVariantNumeric: 'tabular-nums'}}>
                  {shortValue(Number((p.value * grow).toFixed(2)))}
                  <span style={{fontSize: '0.5em', color}}> {unit}</span>
                </div>
              </div>
            );
          })}
          <div style={{position: 'absolute', left: STAGE_W / 2 - 52, top: 150, width: 104, height: 104, borderRadius: 52, background: theme.glassStrong, boxShadow: `0 0 50px ${theme.shadow}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 38, fontWeight: 900, transform: `scale(${enter(20, 10, 160)})`}}>
            VS
          </div>
        </Stage>
      </SceneFrame>
    );
  }

  const values = points.map((p) => p.value);
  const rawMin = Math.min(0, ...values);
  const rawMax = Math.max(0, ...values);
  const step = niceStep(rawMax - rawMin || 1);
  const min = Math.floor(rawMin / step) * step;
  const max = Math.ceil(rawMax / step) * step || step;
  const range = max - min || 1;
  const ticks = Array.from({length: Math.round(range / step) + 1}, (_, i) => Number((min + i * step).toPrecision(12)));
  const plot = {left: 136, right: STAGE_W - 40, top: 126, bottom: STAGE_H - 95};
  const slot = (plot.right - plot.left) / points.length;
  const xAt = (i: number): number => plot.left + slot * (i + 0.5);
  const yAt = (v: number): number => plot.bottom - ((v - min) / range) * (plot.bottom - plot.top);
  const peak = values.indexOf(Math.max(...values));
  const labelEvery = Math.max(1, Math.ceil(points.length / 6));
  const draw = progress(0.14, 0.7);
  const lengths = points.slice(1).map((p, i) => Math.hypot(xAt(i + 1) - xAt(i), yAt(p.value) - yAt(points[i].value)));
  const totalLength = lengths.reduce((a, b) => a + b, 0);
  const distances = points.map((_, i) => lengths.slice(0, i).reduce((a, b) => a + b, 0));
  const travelled = totalLength * draw;
  const linePath = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i)} ${yAt(p.value)}`).join(' ');
  const peakIn = mode === 'line' ? progress(0.68, 0.8) : progress(0.6, 0.74);
  const pillText = `${shortValue(points[peak].value)}${unit && unit !== '%' ? ' ' : ''}${unit}`;
  const pillW = Math.max(150, pillText.length * 23 + 52);
  const pillX = Math.max(plot.left, Math.min(plot.right - pillW, xAt(peak) - pillW / 2));
  const pillY = yAt(points[peak].value) - 96;
  return (
    <SceneFrame props={props}>
      <Stage style={{...glassStyle(theme, 48), ...rise(enter(5), 70)}}>
        <svg width={STAGE_W} height={STAGE_H}>
          <defs>
            <Glow id={`${uid}g`} blur={10} />
            <linearGradient id={`${uid}area`} gradientUnits="userSpaceOnUse" x1={0} y1={plot.top} x2={0} y2={plot.bottom}>
              <stop offset="0%" stopColor={theme.accent} stopOpacity={0.38} />
              <stop offset="100%" stopColor={theme.accent} stopOpacity={0} />
            </linearGradient>
            <clipPath id={`${uid}clip`}>
              <rect x={0} y={0} width={xAt(0) + (xAt(points.length - 1) - xAt(0)) * draw} height={STAGE_H} />
            </clipPath>
          </defs>
          {ticks.map((tick, i) => {
            const s = enter(8 + i * 2);
            return (
              <g key={tick} opacity={s}>
                <line x1={plot.left} y1={yAt(tick)} x2={plot.left + (plot.right - plot.left) * s} y2={yAt(tick)} stroke={tick === 0 ? theme.muted : theme.faint} strokeWidth={tick === 0 ? 3 : 1.5} />
                <text x={plot.left - 18} y={yAt(tick) + 9} textAnchor="end" fontSize={26} fontWeight={650} fill={theme.muted}>
                  {compact(tick)}
                </text>
              </g>
            );
          })}
          {mode === 'bar' &&
            points.map((p, i) => {
              const s = enter(14 + i * Math.min(4, 40 / points.length), 15, 100);
              const width = Math.min(120, slot * 0.66);
              const height = Math.abs(yAt(p.value) - yAt(0)) * s;
              const y = p.value >= 0 ? yAt(0) - height : yAt(0);
              const isPeak = i === peak;
              return <rect key={i} x={xAt(i) - width / 2} y={y} width={width} height={Math.max(0, height)} rx={Math.min(18, width / 3, height / 2)} fill={isPeak ? theme.accent : theme.secondary} opacity={isPeak ? 1 : 0.55} filter={isPeak && height > 0 ? `url(#${uid}g)` : undefined} />;
            })}
          {mode === 'line' && (
            <g>
              <path d={`${linePath} L ${xAt(points.length - 1)} ${yAt(0)} L ${xAt(0)} ${yAt(0)} Z`} fill={`url(#${uid}area)`} clipPath={`url(#${uid}clip)`} />
              {points.length > 1 && <path d={linePath} fill="none" stroke={theme.accent} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={`${totalLength} ${totalLength}`} strokeDashoffset={totalLength - travelled} filter={`url(#${uid}g)`} opacity={draw > 0 ? 1 : 0} />}
              {points.map((p, i) => {
                const reached = travelled >= distances[i] - 0.5 && draw > 0;
                return <circle key={i} cx={xAt(i)} cy={yAt(p.value)} r={reached ? (points.length > 14 ? 6 : 11) : 0} fill={theme.glassStrong} stroke={theme.accent} strokeWidth={5} />;
              })}
            </g>
          )}
          {points.map((p, i) =>
            i % labelEvery === 0 ? (
              <text key={i} x={xAt(i)} y={plot.bottom + 50} textAnchor="middle" fontSize={26} fontWeight={i === peak ? 850 : 600} fill={i === peak ? theme.ink : theme.muted} opacity={enter(14 + i)}>
                {p.label.length > 10 ? `${p.label.slice(0, 9)}…` : p.label}
              </text>
            ) : null,
          )}
          <g opacity={peakIn} transform={`translate(0 ${(1 - peakIn) * 28})`}>
            <circle cx={xAt(peak)} cy={yAt(points[peak].value)} r={18 + ((frame % 36) / 36) * 28} fill="none" stroke={theme.accent} strokeWidth={3} opacity={1 - (frame % 36) / 36} />
            <path d={`M ${xAt(peak) - 12} ${pillY + 63} L ${xAt(peak)} ${pillY + 78} L ${xAt(peak) + 12} ${pillY + 63} Z`} fill={theme.ink} />
            <rect x={pillX} y={pillY} width={pillW} height={64} rx={32} fill={theme.ink} filter={`url(#${uid}g)`} />
            <text x={pillX + pillW / 2} y={pillY + 44} textAnchor="middle" fontSize={36} fontWeight={850} fill={theme.bg}>
              {pillText}
            </text>
          </g>
        </svg>
      </Stage>
    </SceneFrame>
  );
};

interface Token {
  text: string;
  from: number;
  to: number;
}

const Marked: React.FC<{text: string; phrase: string; progress: number}> = ({text, phrase, progress}) => {
  const start = phrase ? text.toLowerCase().indexOf(phrase.toLowerCase()) : -1;
  if (start < 0) return <>{text}</>;
  const match = text.slice(start, start + phrase.length);
  const tokens = (match.match(/\S+\s*/g) ?? []).reduce<Token[]>((acc, word) => {
    const from = acc.length ? acc[acc.length - 1].to : 0;
    return [...acc, {text: word, from, to: from + word.length}];
  }, []);
  const head = progress * match.length;
  return (
    <>
      {text.slice(0, start)}
      {tokens.map((token, i) => {
        const fill = Math.max(0, Math.min(1, (head - token.from) / (token.to - token.from))) * 100;
        return (
          <span
            key={i}
            style={{
              backgroundImage: 'linear-gradient(177deg, rgba(255,226,40,0.82), rgba(255,208,0,0.96))',
              backgroundRepeat: 'no-repeat',
              backgroundSize: `${fill}% 82%`,
              backgroundPosition: '0 68%',
              color: '#101114',
              whiteSpace: 'pre-wrap',
            }}
          >
            {token.text}
          </span>
        );
      })}
      {text.slice(start + phrase.length)}
    </>
  );
};

export const EditorialHighlightScene: React.FC<SceneProps> = (props) => {
  const {frame, duration, enter, progress, theme} = useScene(props);
  const phrase = props.highlightPhrase?.trim() ?? '';
  const title = props.title ?? '';
  const paragraphs = [props.subtitle, ...(props.items?.map((item) => item.label) ?? [])].filter((x): x is string => Boolean(x));
  const contains = (s: string): boolean => phrase !== '' && s.toLowerCase().includes(phrase.toLowerCase());
  const body = phrase && !contains(title) && !paragraphs.some(contains) ? [...paragraphs, phrase] : paragraphs;
  const markIndex = contains(title) ? -1 : body.findIndex(contains);
  const sweep = progress(0.24, 0.72);
  const card = enter(2, 17, 80);
  const drift = interpolate(frame, [0, duration], [0, 1], CLAMP);
  const chars = body.join(' ').length;
  const bodySize = fitSize(body.join(' '), 44, 28, 220);
  const paper = theme.isLight ? '#FFFFFF' : '#F7F4EC';
  return (
    <SceneFrame props={props} hideHeader hideFooter>
      <div style={{position: 'absolute', top: SAFE_TOP, bottom: SAFE_BOTTOM, left: SIDE, right: SIDE, display: 'flex', alignItems: 'center', perspective: 2200}}>
        <div
          style={{
            position: 'relative',
            width: '100%',
            transformStyle: 'preserve-3d',
            opacity: Math.min(1, card * 1.4),
            transform: `translateY(${(1 - card) * 240}px) rotateX(${7 - drift * 4 + (1 - card) * 24}deg) rotateY(${-8 + drift * 7}deg) rotateZ(${-1.4 + drift * 0.8}deg)`,
          }}
        >
          <div style={{...glassStyle(theme, 36), position: 'absolute', inset: '28px -18px -28px 18px', transform: 'rotateZ(3deg) translateZ(-90px)'}} />
          <div style={{position: 'relative', background: paper, borderRadius: 34, padding: '58px 56px 62px', color: '#15161A', boxShadow: `0 70px 120px -35px ${theme.shadow}, 0 16px 40px -12px ${theme.shadow}`, overflow: 'hidden', maxHeight: H - SAFE_TOP - SAFE_BOTTOM - 40, boxSizing: 'border-box'}}>
            {props.eyebrow && (
              <div style={{...rise(enter(10), 24), fontSize: 25, fontWeight: 800, letterSpacing: 5, textTransform: 'uppercase', color: '#B4232A', marginBottom: 22}}>{props.eyebrow}</div>
            )}
            {title && (
              <div style={{...rise(enter(14), 30), fontFamily: SERIF, fontSize: fitSize(title, 72, 44, 40), fontWeight: 800, lineHeight: 1.12, letterSpacing: -1}}>
                <Marked text={title} phrase={phrase} progress={sweep} />
              </div>
            )}
            <div style={{width: 120 * enter(18), height: 6, background: '#15161A', margin: '30px 0'}} />
            {body.map((paragraph, i) => (
              <div key={i} style={{...rise(enter(20 + i * 4), 30), fontFamily: SERIF, fontSize: bodySize, lineHeight: 1.52, marginBottom: chars > 400 ? 16 : 24, color: '#33353D'}}>
                <Marked text={paragraph} phrase={i === markIndex ? phrase : ''} progress={sweep} />
              </div>
            ))}
            {props.metricValue !== undefined && String(props.metricValue).trim() !== '' && (
              <div style={{...rise(enter(26), 30), display: 'flex', alignItems: 'baseline', gap: 14, marginTop: 18}}>
                <span style={{fontSize: 76, fontWeight: 850, letterSpacing: -3}}>{countUp(props.metricValue, progress(0.18, 0.58))}</span>
                {props.metricUnit && <span style={{fontSize: 32, fontWeight: 700, color: '#6A6D78'}}>{props.metricUnit}</span>}
              </div>
            )}
            <div style={{position: 'absolute', top: 0, bottom: 0, width: 260, left: -400 + progress(0.05, 0.9) * 1500, background: 'linear-gradient(100deg, transparent, rgba(255,255,255,0.35), transparent)', transform: 'skewX(-16deg)'}} />
          </div>
        </div>
      </div>
    </SceneFrame>
  );
};
