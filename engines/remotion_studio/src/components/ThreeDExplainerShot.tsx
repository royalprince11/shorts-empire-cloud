import React, { useEffect, useLayoutEffect, useMemo } from "react";
import { Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { DOC_PALETTE, FONT_BODY, FONT_DISPLAY, sanitizeDocColors } from "../styles/typography";
import { OpeningHookBanner, RedCalloutPlaque, isDuplicateText } from "./RedCalloutPlaque";

export interface ThreeDExplainerShotProps {
  mode?: "three_d_explainer" | "four_d_depth_scene" | "three_d_globe";
  showOverlay?: boolean;
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  mediaUrl?: string;
  videoUrl?: string;
  isVideo?: boolean;
  panDirection?: string;
  cutoutUrl?: string;
  metricNumber?: string;
  metricLabel?: string;
  calloutLabel?: string;
  calloutSub?: string;
  showPointerPin?: boolean;
  isHookBanner?: boolean;
  hookTopLine?: string;
  hookYellowLine?: string;
  whipPan?: boolean;
  locationName?: string;
  regionLabel?: string;
  coordinatesText?: string;
  originCoords?: [number, number]; // [lat, lon]
  destCoords?: [number, number];   // [lat, lon]
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
  objectPosition?: string;
  focalX?: number;
  focalY?: number;
  templateId?: string;
  captionStyle?: string;
  motionCurve?: string;
  badgeStyle?: string;
  isLandscape?: boolean;
  forceCinemaCard?: boolean;
  skinBg?: string;
}

const resolveMediaSrc = (url?: string) => {
  if (!url) return undefined;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return staticFile(url.replace(/^\/+/, ""));
};

/**
 * Exact spherical projection inverse for `cobe` (`createGlobe`).
 * Given [lat, lon] in degrees, returns `{ phi, theta }` that centers `(lat, lon)` facing +Z camera center.
 */
export function latLonToCobeAngles(lat: number, lon: number): { phi: number; theta: number } {
  const phi = ((270 - lon) * Math.PI) / 180;
  const theta = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  return { phi, theta };
}

function hexToUnitRgb(hex: string, fallback: [number, number, number]): [number, number, number] {
  const m = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec((hex || "").trim());
  if (!m) return fallback;
  return [
    Math.max(0.08, parseInt(m[1], 16) / 255),
    Math.max(0.08, parseInt(m[2], 16) / 255),
    Math.max(0.08, parseInt(m[3], 16) / 255),
  ];
}

const DeterministicAtmosphereCamera: React.FC<{ progress: number }> = ({ progress }) => {
  const { camera } = useThree();
  useLayoutEffect(() => {
    camera.position.set(Math.sin(progress * 0.45) * 0.35, 0.25, 5.4 - progress * 0.65);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
  }, [camera, progress]);
  return null;
};

/** Subtle dark-cinema starfield & warm golden atmospheric dust particles in R3F WebGL (zero purple boxes/grids). */
const ThreeDAtmosphericParticles: React.FC<{
  frame: number;
  durationInFrames: number;
  emberColor: string;
}> = ({ frame, durationInFrames, emberColor }) => {
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));

  const { goldGeo, iceGeo } = useMemo(() => {
    const buildCloud = (count: number, seedOffset: number) => {
      const pos = new Float32Array(count * 3);
      for (let i = 0; i < count; i++) {
        const s1 = Math.sin((i + seedOffset) * 12.9898 + 1.23) * 43758.5453;
        const s2 = Math.sin((i + seedOffset) * 78.233 + 4.56) * 28471.1327;
        const s3 = Math.sin((i + seedOffset) * 39.425 + 7.89) * 19532.8741;
        pos[i * 3] = (s1 - Math.floor(s1) - 0.5) * 9.5;
        pos[i * 3 + 1] = (s2 - Math.floor(s2) - 0.5) * 12.5;
        pos[i * 3 + 2] = (s3 - Math.floor(s3) - 0.5) * 5.2 - 0.8;
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      return g;
    };
    return { goldGeo: buildCloud(160, 0), iceGeo: buildCloud(140, 500) };
  }, []);

  useEffect(() => {
    return () => {
      goldGeo.dispose();
      iceGeo.dispose();
    };
  }, [goldGeo, iceGeo]);

  return (
    <>
      <DeterministicAtmosphereCamera progress={progress} />
      <ambientLight intensity={0.45} color="#cbd5e1" />
      <points geometry={iceGeo} rotation={[0, progress * 0.08, 0]}>
        <pointsMaterial size={0.036} color="#e2e8f0" transparent opacity={0.45} sizeAttenuation />
      </points>
      <points geometry={goldGeo} rotation={[0, -progress * 0.14, progress * 0.05]}>
        <pointsMaterial size={0.052} color={emberColor} transparent opacity={0.62} sizeAttenuation />
      </points>
    </>
  );
};

/** Clean volumetric 3D studio radial lighting backdrop when image/video is absent (ZERO dark cartoon cities, ZERO purple boxes). */
const VolumetricStudioBackdrop: React.FC<{
  progress: number;
  primaryColor: string;
  goldColor: string;
}> = ({ progress, primaryColor, goldColor }) => {
  const glowShift = interpolate(progress, [0, 1], [-8, 8]);
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden", zIndex: 0 }}>
      <div
        style={{
          position: "absolute",
          inset: -24,
          background:
            "radial-gradient(circle at 50% 34%, #17345E 0%, #0D1E3A 44%, #060D1C 86%, #030712 100%)",
          transform: `translateY(${glowShift}px)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: "-12%",
          right: "-12%",
          top: "14%",
          height: 820,
          background: `radial-gradient(ellipse 68% 58% at 50% 42%, rgba(56, 189, 248, 0.24) 0%, ${goldColor}18 45%, ${primaryColor}10 72%, transparent 92%)`,
        }}
      />
    </div>
  );
};

const ThreeDGlobeView: React.FC<{
  frame: number;
  durationInFrames: number;
  primaryColor: string;
  secondaryColor: string;
  originCoords?: [number, number];
  destCoords?: [number, number];
}> = ({ frame, durationInFrames, primaryColor, secondaryColor }) => {
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  return (
    <VolumetricStudioBackdrop
      progress={progress}
      primaryColor={primaryColor}
      goldColor={secondaryColor}
    />
  );
};

export const ThreeDExplainerShot: React.FC<ThreeDExplainerShotProps> = ({
  showOverlay = true,
  mode = "three_d_explainer",
  headline = "EXPLAINER BREAKDOWN",
  subHeadline = "",
  badgeText = "",
  mediaUrl,
  videoUrl,
  isVideo = false,
  panDirection = "zoom_in",
  cutoutUrl,
  metricNumber,
  metricLabel,
  calloutLabel,
  calloutSub,
  showPointerPin = false,
  isHookBanner = false,
  hookTopLine,
  hookYellowLine,
  whipPan = false,
  locationName,
  regionLabel,
  coordinatesText,
  originCoords,
  destCoords,
  primaryColor = DOC_PALETTE.crimson,
  secondaryColor = DOC_PALETTE.gold,
  creditText = "",
  objectPosition = "50% 34%",
  focalX,
  focalY,
  isLandscape = false,
  forceCinemaCard = false,
  skinBg = DOC_PALETTE.obsidian,
}) => {
  const effectiveObjectPosition =
    typeof focalX === "number" && typeof focalY === "number"
      ? `${Math.round(Math.max(0, Math.min(1, focalX)) * 100)}% ${Math.round(Math.max(0, Math.min(1, focalY)) * 100)}%`
      : objectPosition || "50% 34%";
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  const palette = sanitizeDocColors(primaryColor, secondaryColor, skinBg);

  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 120, mass: 0.8 },
  });
  const whipX = whipPan ? interpolate(frame, [0, 7], [78, 0], { extrapolateRight: "clamp" }) : 0;

  const resolvedMedia = resolveMediaSrc(mediaUrl);
  const resolvedVideo = resolveMediaSrc(videoUrl);
  const playVideo = Boolean((isVideo || videoUrl) && resolvedVideo);
  const resolvedCutout = resolveMediaSrc(cutoutUrl);
  const rawCredit = (creditText || "").trim();
  const displayCredit = rawCredit
    ? (/^(source|credit|archive)\s*:/i.test(rawCredit) ? rawCredit : `Source: ${rawCredit}`)
    : "";

  const bgScale = panDirection === "zoom_out"
    ? interpolate(progress, [0, 1], [1.14, 1.02])
    : interpolate(progress, [0, 1], [1.03, 1.12]);
  const bgPanX = panDirection === "pan_right"
    ? interpolate(progress, [0, 1], [-22, 18])
    : panDirection === "pan_left"
      ? interpolate(progress, [0, 1], [22, -18])
      : interpolate(progress, [0, 1], [10, -10]);
  const bgTiltY = interpolate(progress, [0, 1], [-1.4, 1.4]);
  const fgScale = interpolate(progress, [0, 1], [1.0, 1.08]);
  const fgPanX = interpolate(progress, [0, 1], [-16, 16]);
  const sweepX = interpolate(progress, [0, 1], [-360, 1280]);
  const showSub = Boolean(subHeadline && !isDuplicateText(headline, subHeadline));
  const showCallout = Boolean(calloutLabel && !isDuplicateText(headline, calloutLabel));

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: palette.skinBg,
        fontFamily: FONT_BODY,
        transform: whipX ? `translateX(${whipX}px)` : undefined,
      }}
    >
      {/* MODE A: FULL-BLEED 9:16 3D EXPLAINER STAGE (Animated LTX MP4 / Parallax 3D Keyframe / Studio Backdrop) */}
      {mode === "three_d_explainer" && (
        <>
          {playVideo && resolvedVideo ? (
            <div style={{ position: "absolute", inset: -8, zIndex: 0 }}>
              <OffthreadVideo
                src={resolvedVideo}
                muted
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: effectiveObjectPosition,
                  transform: `scale(${bgScale * 0.98})`,
                }}
              />
            </div>
          ) : resolvedMedia ? (
            (forceCinemaCard || isLandscape) ? (
              <>
                <div style={{ position: "absolute", inset: 0, overflow: "hidden", zIndex: 0 }}>
                  <Img
                    src={resolvedMedia}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "cover",
                      transform: "scale(1.18)",
                      filter: "blur(30px) brightness(0.40) saturate(1.1)",
                    }}
                  />
                </div>
                <div
                  style={{
                    position: "absolute",
                    top: 520,
                    left: 44,
                    width: 992,
                    height: 620,
                    borderRadius: 18,
                    overflow: "hidden",
                    border: "2px solid rgba(248, 250, 252, 0.22)",
                    boxShadow: "0 28px 70px rgba(0, 0, 0, 0.86)",
                    zIndex: 2,
                  }}
                >
                  <Img
                    src={resolvedMedia}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "contain",
                      objectPosition: "center center",
                      backgroundColor: "rgba(5, 8, 18, 0.72)",
                      transform: `scale(${Math.min(bgScale, 1.05).toFixed(4)})`,
                    }}
                  />
                </div>
              </>
            ) : (
              <div style={{ position: "absolute", inset: -24, zIndex: 0, perspective: 1200 }}>
                <Img
                  src={resolvedMedia}
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    objectPosition: effectiveObjectPosition,
                    transform: `scale(${bgScale}) translateX(${bgPanX}px) rotateY(${bgTiltY}deg)`,
                    filter: "brightness(0.88) contrast(1.06)",
                  }}
                />
              </div>
            )
          ) : (
            <VolumetricStudioBackdrop
              progress={progress}
              primaryColor={palette.primary}
              goldColor={palette.secondary}
            />
          )}

          {/* Lightweight SVG Atmospheric Dust Particles (Zero WebGL OOM/Pipe.onStreamRead crash) */}
          <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, zIndex: 3, pointerEvents: "none" }}>
            {Array.from({ length: 24 }).map((_, i) => {
              const cx = ((i * 173 + 97) % 1020) + 30 + Math.sin(frame * 0.03 + i) * 14;
              const cy = (((i * 251 + 140) - frame * (0.6 + (i % 4) * 0.25)) % 1920 + 1920) % 1920;
              const r = 2 + (i % 3) * 1.4;
              const op = 0.22 + (i % 5) * 0.08;
              return <circle key={i} cx={cx} cy={cy} r={r} fill={i % 2 === 0 ? palette.secondary : "#e2e8f0"} opacity={op} />;
            })}
          </svg>

          {/* Crisp Floating Stat Callout Strip (only when verified numeric stat exists) */}
          {metricNumber && (
            <div
              style={{
                position: "absolute",
                bottom: 515,
                left: 60,
                zIndex: 7,
                opacity: enterSpring,
                transform: `translateY(${(1 - enterSpring) * 18}px)`,
              }}
            >
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "baseline",
                  gap: 16,
                  padding: "14px 26px",
                  background: "rgba(6, 11, 24, 0.90)",
                  borderLeft: `6px solid ${palette.primary}`,
                  borderTop: "1px solid rgba(255,255,255,0.14)",
                  borderRight: "1px solid rgba(255,255,255,0.14)",
                  borderBottom: "1px solid rgba(255,255,255,0.14)",
                  boxShadow: "0 20px 50px rgba(0, 0, 0, 0.85)",
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: 64,
                    lineHeight: 0.95,
                    color: palette.secondary,
                    letterSpacing: "0.02em",
                  }}
                >
                  {metricNumber}
                </span>
                {metricLabel && (
                  <span
                    style={{
                      fontFamily: FONT_BODY,
                      fontSize: 20,
                      fontWeight: 800,
                      color: DOC_PALETTE.ice,
                      letterSpacing: "0.08em",
                      textTransform: "uppercase",
                    }}
                  >
                    {metricLabel}
                  </span>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {/* MODE B: TRUE 4D MULTI-LAYER PARALLAX DEPTH SCENE (Portrait-Guarded rembg Cutout) */}
      {mode === "four_d_depth_scene" && (
        <div style={{ position: "absolute", inset: 0, zIndex: 2, perspective: 1200 }}>
          {resolvedMedia ? (
            <div
              style={{
                position: "absolute",
                inset: -30,
                transform: `scale(${bgScale}) translateX(${bgPanX}px)`,
                filter: resolvedCutout ? "blur(14px) brightness(0.46) saturate(1.1)" : "brightness(0.74) contrast(1.06)",
              }}
            >
              <Img
                src={resolvedMedia}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: effectiveObjectPosition,
                }}
              />
            </div>
          ) : (
            <VolumetricStudioBackdrop
              progress={progress}
              primaryColor={palette.primary}
              goldColor={palette.secondary}
            />
          )}

          {/* Subtle Warm Gold Light Sweep */}
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              width: 340,
              transform: `translateX(${sweepX}px) skewX(-18deg)`,
              background: `linear-gradient(90deg, transparent, ${palette.secondary}1f, transparent)`,
              pointerEvents: "none",
              zIndex: 3,
            }}
          />

          {/* Foreground 4D Portrait Cutout Plane (only portrait subjects pass PortraitGuard) */}
          {resolvedCutout && (
            <div
              style={{
                position: "absolute",
                top: 390,
                left: 48,
                right: 48,
                height: 980,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                transform: `scale(${fgScale}) translateX(${fgPanX}px)`,
                filter: "drop-shadow(0 28px 46px rgba(0, 0, 0, 0.88))",
                zIndex: 6,
                opacity: enterSpring,
              }}
            >
              <Img
                src={resolvedCutout}
                style={{
                  maxWidth: 940,
                  maxHeight: 920,
                  width: "auto",
                  height: "auto",
                  objectFit: "contain",
                  objectPosition: objectPosition || "50% 26%",
                }}
              />
            </div>
          )}
        </div>
      )}

      {/* MODE C: COBE WEBGL 3D INTERACTIVE GLOBE FLY-TO (Accurate Lat/Lon Projection) */}
      {mode === "three_d_globe" && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "radial-gradient(circle at 50% 48%, #0d1c38 0%, #060B18 68%, #02050d 100%)",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            paddingTop: 110,
            zIndex: 3,
          }}
        >
          <ThreeDGlobeView
            frame={frame}
            durationInFrames={durationInFrames}
            primaryColor={palette.primary}
            secondaryColor={palette.secondary}
            originCoords={originCoords}
            destCoords={destCoords}
          />
          <div
            style={{
              marginTop: -36,
              padding: "10px 24px",
              background: "rgba(6, 11, 24, 0.92)",
              borderLeft: `5px solid ${palette.primary}`,
              borderTop: "1px solid rgba(255,255,255,0.16)",
              borderRight: "1px solid rgba(255,255,255,0.16)",
              borderBottom: "1px solid rgba(255,255,255,0.16)",
              color: DOC_PALETTE.ice,
              fontFamily: FONT_BODY,
              fontSize: 21,
              fontWeight: 800,
              letterSpacing: "0.09em",
              textTransform: "uppercase",
              zIndex: 6,
            }}
          >
            {locationName || regionLabel || headline}
            {coordinatesText ? ` • ${coordinatesText}` : ""}
          </div>
        </div>
      )}

      {/* Dark Cinema Top Scrim */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 520,
          background: "linear-gradient(180deg, rgba(3, 7, 18, 0.90) 0%, rgba(3, 7, 18, 0.56) 55%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 6,
        }}
      />

      {/* Opening Hook Banner (First 0-3.5s) OR Sharp Red-Bar Documentary Badge + Anton Power Headline */}
      {isHookBanner ? (
        <OpeningHookBanner headline={headline} topLine={hookTopLine} yellowLine={hookYellowLine} />
      ) : showOverlay ? (
        <div
          style={{
            position: "absolute",
            top: 170,
            left: 56,
            right: 56,
            zIndex: 10,
            opacity: enterSpring,
            transform: `translateY(${(1 - enterSpring) * -18}px)`,
          }}
        >
          {badgeText?.trim() ? (
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 10,
                padding: "7px 18px 7px 14px",
                backgroundColor: "rgba(6, 11, 24, 0.92)",
                borderLeft: `5px solid ${palette.primary}`,
                borderTop: "1px solid rgba(255,255,255,0.14)",
                borderRight: "1px solid rgba(255,255,255,0.14)",
                borderBottom: "1px solid rgba(255,255,255,0.14)",
                marginBottom: 14,
                boxShadow: "0 8px 24px rgba(0, 0, 0, 0.65)",
              }}
            >
              <span
                style={{
                  fontFamily: FONT_BODY,
                  fontSize: 16,
                  fontWeight: 800,
                  letterSpacing: "0.14em",
                  color: palette.secondary,
                  textTransform: "uppercase",
                }}
              >
                {badgeText}
              </span>
            </div>
          ) : null}
          <h1
            style={{
              margin: 0,
              fontFamily: FONT_DISPLAY,
              fontSize: 66,
              fontWeight: 400,
              lineHeight: 1.03,
              color: DOC_PALETTE.ice,
              textTransform: "uppercase",
              letterSpacing: "0.02em",
              WebkitTextStroke: "2px rgba(0, 0, 0, 0.92)",
              paintOrder: "stroke fill",
              textShadow: "0 8px 30px rgba(0, 0, 0, 0.96), 0 2px 8px rgba(0, 0, 0, 0.92)",
            }}
          >
            {headline}
          </h1>
          {showSub && (
            <p
              style={{
                margin: "12px 0 0 0",
                fontFamily: FONT_BODY,
                fontSize: 22,
                fontWeight: 700,
                color: "rgba(241, 245, 249, 0.92)",
                lineHeight: 1.32,
                textShadow: "0 3px 16px rgba(0,0,0,0.95)",
                maxWidth: 940,
              }}
            >
              {subHeadline}
            </p>
          )}
        </div>
      ) : null}

      {/* 3D Glossy Crimson/White Callout Plaque (only distinct stats/years/entities, safe corner alignment) */}
      {showCallout && calloutLabel && (
        <RedCalloutPlaque
          label={calloutLabel}
          sub={calloutSub}
          headline={headline}
          showPin={Boolean(showPointerPin)}
          top={isHookBanner ? 430 : 480}
          align="right"
        />
      )}

      {/* Bottom Scrim & Subtle Credit Pill Safe Above Capshade & Subtitles */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 460,
          background: "linear-gradient(to top, rgba(3, 7, 18, 0.92) 0%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 8,
        }}
      />
      {displayCredit && (
        <div style={{ position: "absolute", bottom: 445, left: 56, zIndex: 11 }}>
          <span
            style={{
              fontFamily: FONT_BODY,
              fontSize: 13,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.80)",
              backgroundColor: "rgba(6, 11, 24, 0.84)",
              padding: "5px 14px",
              borderLeft: `3px solid ${palette.primary}`,
              borderTop: "1px solid rgba(255, 255, 255, 0.14)",
              borderRight: "1px solid rgba(255, 255, 255, 0.14)",
              borderBottom: "1px solid rgba(255, 255, 255, 0.14)",
            }}
          >
            {displayCredit}
          </span>
        </div>
      )}
    </div>
  );
};
