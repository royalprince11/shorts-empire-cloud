import React from "react";
import { useCameraMotion } from "./effects/ViralEffectsLayer";
import { Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { DOC_PALETTE, FONT_BODY, FONT_DISPLAY, sanitizeDocColors } from "../styles/typography";
import { OpeningHookBanner, RedCalloutPlaque, isDuplicateText } from "./RedCalloutPlaque";

export interface FullBleedBrollProps {
  showOverlay?: boolean;
  headline?: string;
  subHeadline?: string;
  mediaUrl?: string;
  videoUrl?: string;
  isVideo?: boolean;
  punchlineStamp?: string;
  captionLabel?: string;
  sourceCitation?: string;
  badgeText?: string;
  calloutLabel?: string;
  calloutSub?: string;
  showPointerPin?: boolean;
  isHookBanner?: boolean;
  hookTopLine?: string;
  hookYellowLine?: string;
  whipPan?: boolean;
  primaryColor?: string;
  secondaryColor?: string;
  panDirection?: "left" | "right" | "zoom_in" | "zoom_out" | "diag_up_right" | "diag_down_left" | "slow_drift";
  calloutStyle?: "none" | "circle_focus" | "arrow_pointer" | "glowing_frame" | "keyword_badge" | "stat_pill" | "cutout_card" | "highlighter_bar";
  cutoutMode?: boolean;
  accentLabel?: string;
  creditText?: string;
  layoutVariant?: string;
  skinBg?: string;
  objectPosition?: string;
  focalX?: number;
  focalY?: number;
  templateId?: string;
  captionStyle?: string;
  motionCurve?: string;
  badgeStyle?: string;
  mediaWidth?: number;
  mediaHeight?: number;
  isLandscape?: boolean;
  forceCinemaCard?: boolean;
}

const resolveMediaSrc = (url?: string) => {
  if (!url) return undefined;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return staticFile(url.replace(/^\/+/, ""));
};

export const FullBleedBroll: React.FC<FullBleedBrollProps> = ({
  showOverlay = true,
  headline,
  subHeadline,
  punchlineStamp,
  mediaUrl,
  videoUrl,
  isVideo = false,
  captionLabel,
  sourceCitation = "",
  badgeText = "",
  calloutLabel,
  calloutSub,
  showPointerPin = false,
  isHookBanner = false,
  hookTopLine,
  hookYellowLine,
  whipPan = false,
  primaryColor = "#3b82f6",
  secondaryColor = "#f59e0b",
  panDirection = "zoom_in",
  calloutStyle = "none",
  accentLabel,
  creditText,
  layoutVariant = "cinematic_full",
  skinBg = "#060B18",
  objectPosition = "50% 18%",
  focalX,
  focalY,
  mediaWidth = 0,
  mediaHeight = 0,
  isLandscape = false,
  forceCinemaCard = false,
}) => {
  const effectiveObjectPosition =
    typeof focalX === "number" && typeof focalY === "number"
      ? `${Math.round(Math.max(0, Math.min(1, focalX)) * 100)}% ${Math.round(Math.max(0, Math.min(1, focalY)) * 100)}%`
      : objectPosition || "50% 18%";
  const frame = useCurrentFrame();
  const { mediaTransform, mediaFilter } = useCameraMotion();
  const { fps, durationInFrames } = useVideoConfig();
  const whipX = whipPan ? interpolate(frame, [0, 7], [84, 0], { extrapolateRight: "clamp" }) : 0;
  const isLetterbox = layoutVariant === "anamorphic_letterbox";
  const isArchivalPlate = layoutVariant === "archival_plate";
  const isDuotone = layoutVariant === "duotone_focus";
  const isSplitReveal = layoutVariant === "split_reveal";
  const motionEnd = Math.max(1, Math.min(durationInFrames - 1, fps * 3.4));
  // Edge-to-edge full-bleed 9:16 is the default for all regular photos (focalX/focalY centered);
  // floating 16:9 card appears ONLY when explicitly requested via forceCinemaCard or anamorphic_letterbox.
  const aspectRatio = mediaWidth > 0 && mediaHeight > 0 ? mediaWidth / mediaHeight : 0;
  const detectedWide = Boolean((isLandscape && aspectRatio === 0) || aspectRatio > 1.08);
  // Milestone 3 Fix: Always render real photos true 9:16 edge-to-edge unless explicitly forced
  const landscapeMode = Boolean(forceCinemaCard || isLetterbox);

  // 1. Gentle smooth reveal (zero jarring spring overshoot bounce)
  const punchSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 120, mass: 0.8 },
  });

  // 2. Smooth subtle Ken Burns push-in/out (1.00 -> 1.055)
  const kbScale = interpolate(
    frame,
    [0, motionEnd],
    panDirection === "zoom_out" ? [1.035, 1.0] : panDirection === "slow_drift" ? [1.0, 1.028] : [1.0, 1.038],
    { extrapolateRight: "clamp" }
  );
  const finalScale = kbScale;

  const panX = landscapeMode
    ? 0
    : interpolate(
        frame,
        [0, motionEnd],
        panDirection === "left"
          ? [6, -6]
          : panDirection === "right" || panDirection === "diag_up_right"
            ? [-6, 6]
            : panDirection === "slow_drift"
              ? [-8, 8]
              : [0, 0],
        { extrapolateRight: "clamp" }
      );

  const panY = landscapeMode
    ? 0
    : interpolate(frame, [0, motionEnd], [0, -12], { extrapolateRight: "clamp" });

  const revealInset = isSplitReveal ? Math.max(0, interpolate(punchSpring, [0, 1], [18, 0])) : 0;

  // Entrance spring for overlay badges and stamps
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 100 },
  });

  // Callout animation springs
  const calloutSpring = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 10, stiffness: 130 },
  });

  const pulse = Math.sin((frame / fps) * Math.PI * 2.5) * 0.05;

  const isVideoClip = Boolean(isVideo || videoUrl || (mediaUrl && /\.(mp4|webm|mov)(\?.*)?$/i.test(mediaUrl)));
  const resolvedSrc = resolveMediaSrc(videoUrl || mediaUrl);
  const resolvedImgSrc = resolveMediaSrc(mediaUrl || videoUrl);
  const cinemaHeight = mediaWidth > 0 && mediaHeight > 0
    ? Math.max(580, Math.min(900, Math.round(1036 * (mediaHeight / mediaWidth))))
    : 640;
  const cinemaTop = Math.round((1320 - cinemaHeight) / 2) + 160;
  const rawCredit = (creditText || "").trim();
  const displayCredit = rawCredit
    ? (/^(source|credit|archive)\s*:/i.test(rawCredit) ? rawCredit : `Source: ${rawCredit}`)
    : (sourceCitation ? `Source: ${sourceCitation}` : "");

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: skinBg,
        transform: whipX ? `translateX(${whipX}px)` : undefined,
      }}
    >
      {/* 1. Respect Aspect Ratio: Crisp 16:9 Cinema Window + Blurred Ambient Backdrop for landscape media, or Full-Bleed for portrait */}
      {landscapeMode && resolvedSrc ? (
        <>
          <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
            {resolvedImgSrc && !/\.(mp4|webm|mov)(\?.*)?$/i.test(resolvedImgSrc) ? (
              <Img
                src={resolvedImgSrc}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: "scale(1.18)",
                  filter: "blur(24px) brightness(0.66) saturate(1.30)",
                }}
              />
            ) : (
              <div
                style={{
                  width: "100%",
                  height: "100%",
                  background: `radial-gradient(circle at 50% 42%, ${primaryColor}33 0%, ${skinBg} 85%)`,
                }}
              />
            )}
          </div>
          <div
            style={{
              position: "absolute",
              top: cinemaTop,
              left: 22,
              width: 1036,
              height: cinemaHeight,
              borderRadius: 22,
              overflow: "hidden",
              border: "2px solid rgba(255, 255, 255, 0.2)",
              boxShadow: `0 28px 70px rgba(0, 0, 0, 0.72), 0 0 36px ${primaryColor}28`,
            }}
          >
            <div
              style={{
                width: "100%",
                height: "100%",
                transform: `scale(${Math.min(finalScale, 1.032).toFixed(4)})`,
                transformOrigin: "center center",
              }}
            >
              {isVideoClip ? (
                <OffthreadVideo
                  src={resolvedSrc}
                  muted
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "contain",
                    objectPosition: effectiveObjectPosition,
                  }}
                />
              ) : (
                <Img
                  src={resolvedSrc}
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "contain",
                    objectPosition: "center center",
                    backgroundColor: "rgba(5, 8, 18, 0.72)",
                  }}
                />
              )}
            </div>
          </div>
        </>
      ) : (
        <div
          style={{
            position: "absolute",
            top: isArchivalPlate ? 90 : 0,
            left: isArchivalPlate ? 44 : 0,
            width: isArchivalPlate ? 992 : "100%",
            height: isArchivalPlate ? 1320 : "100%",
            border: isArchivalPlate ? `3px solid ${primaryColor}99` : undefined,
            borderRadius: isArchivalPlate ? 14 : 0,
            overflow: "hidden",
            clipPath: isSplitReveal && revealInset > 0.2 ? `inset(0 ${revealInset}% 0 ${revealInset}%)` : undefined,
            transform: `scale(${finalScale}) translate(${panX}px, ${panY}px)`,
            transformOrigin: "center 38%",
            filter: isDuotone ? "contrast(1.12) saturate(1.1)" : undefined,
          }}
        >
          {resolvedSrc ? (
            isVideoClip ? (
              <OffthreadVideo
                src={resolvedSrc}
                muted
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "contain",
                  objectPosition: effectiveObjectPosition,
                }}
              />
            ) : (
              <Img
                src={resolvedSrc}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: effectiveObjectPosition,
                }}
              />
            )
          ) : (
            <div
              style={{
                width: "100%",
                height: "100%",
                background: `radial-gradient(circle at 50% 40%, ${primaryColor}44 0%, ${skinBg} 90%)`,
              }}
            />
          )}
        </div>
      )}

      {/* Anamorphic Cinema Bars for filmic letterbox look */}
      {isLetterbox && (
        <>
          <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 185, backgroundColor: "#000000", zIndex: 5, borderBottom: `2px solid ${primaryColor}55` }} />
          <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 220, backgroundColor: "#000000", zIndex: 5, borderTop: `2px solid ${primaryColor}55` }} />
        </>
      )}

      {/* 2. Cinematic Vignette Overlay */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(circle at 50% 48%, transparent 55%, rgba(3, 7, 18, 0.58) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* 3. Subtle Bottom Scrim for Caption Clarity */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 480,
          background:
            "linear-gradient(to top, rgba(3, 7, 18, 0.75) 0%, rgba(3, 7, 18, 0.25) 60%, transparent 100%)",
          pointerEvents: "none",
        }}
      />

      {/* 4. Focused Callout Overlay (never draw pointless arrows or center circles into empty space) */}
      {false && calloutStyle === "circle_focus" && (
        <div
          style={{
            position: "absolute",
            top: 720,
            left: 540 - 150,
            width: 300,
            height: 300,
            transform: `scale(${calloutSpring * (1 + pulse)})`,
            opacity: calloutSpring,
            pointerEvents: "none",
            zIndex: 8,
          }}
        >
          <svg width="300" height="300" viewBox="0 0 300 300">
            <circle
              cx="150"
              cy="150"
              r="135"
              fill="none"
              stroke="#ef4444"
              strokeWidth="5"
              strokeDasharray="14 10"
            />
            <circle
              cx="150"
              cy="150"
              r="142"
              fill="none"
              stroke="#fbbf24"
              strokeWidth="2"
              opacity="0.75"
            />
          </svg>
          {accentLabel && (
            <div
              style={{
                position: "absolute",
                top: -18,
                left: "50%",
                transform: "translateX(-50%)",
                backgroundColor: "#ef4444",
                color: "#ffffff",
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 18,
                fontWeight: 900,
                letterSpacing: "0.12em",
                padding: "6px 18px",
                borderRadius: 999,
                boxShadow: "0 4px 20px rgba(239, 68, 68, 0.6)",
                whiteSpace: "nowrap",
                textTransform: "uppercase",
              }}
            >
              {accentLabel}
            </div>
          )}
        </div>
      )}

      {false && calloutStyle === "arrow_pointer" && (
        <div
          style={{
            position: "absolute",
            top: 760,
            left: 280,
            transform: `scale(${calloutSpring}) translateY(${Math.sin((frame / fps) * 6) * 10}px)`,
            opacity: calloutSpring,
            display: "flex",
            alignItems: "center",
            gap: 12,
            zIndex: 8,
          }}
        >
          <svg width="70" height="70" viewBox="0 0 70 70" fill="none">
            <path
              d="M10 35 L48 35 M36 20 L52 35 L36 50"
              stroke="#fbbf24"
              strokeWidth="8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          {accentLabel && (
            <div
              style={{
                backgroundColor: "rgba(15, 23, 42, 0.88)",
                border: "2px solid #fbbf24",
                color: "#ffffff",
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 22,
                fontWeight: 900,
                padding: "8px 20px",
                borderRadius: 14,
                boxShadow: "0 8px 30px rgba(0, 0, 0, 0.8), 0 0 20px rgba(251, 191, 36, 0.4)",
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              {accentLabel}
            </div>
          )}
        </div>
      )}

      {/* Glowing Neon Subject Frame */}
      {calloutStyle === "glowing_frame" && (
        <div
          style={{
            position: "absolute",
            top: 620,
            left: 120,
            right: 120,
            height: 520,
            borderRadius: 32,
            border: `3px solid ${primaryColor}`,
            boxShadow: `0 0 35px ${primaryColor}88, inset 0 0 25px ${primaryColor}33`,
            opacity: calloutSpring,
            transform: `scale(${calloutSpring})`,
            zIndex: 8,
            pointerEvents: "none",
          }}
        >
          {accentLabel && (
            <div
              style={{
                position: "absolute",
                top: -20,
                left: 36,
                backgroundColor: primaryColor,
                color: "#ffffff",
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 18,
                fontWeight: 900,
                letterSpacing: "0.12em",
                padding: "6px 18px",
                borderRadius: 999,
                boxShadow: `0 4px 20px ${primaryColor}88`,
                textTransform: "uppercase",
              }}
            >
              {accentLabel}
            </div>
          )}
        </div>
      )}

      {/* Animated Keyword Callout Badge / Rising Pill (NO Horizontal Orange Bar Cutting Across Faces) */}
      {(calloutStyle === "keyword_badge" || calloutStyle === "highlighter_bar" || calloutStyle === "stat_pill") && (
        <div
          style={{
            position: "absolute",
            bottom: 520,
            left: 70,
            zIndex: 8,
            opacity: calloutSpring,
            transform: `translateY(${(1 - calloutSpring) * 30}px) scale(${1 + pulse * 0.4})`,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 12,
              padding: "12px 24px",
              borderRadius: 20,
              backgroundColor: "rgba(15, 23, 42, 0.92)",
              border: `2px solid ${secondaryColor}`,
              boxShadow: `0 10px 30px rgba(0, 0, 0, 0.7), 0 0 20px ${secondaryColor}66`,
            }}
          >
            <div
              style={{
                width: 10,
                height: 10,
                borderRadius: "50%",
                backgroundColor: secondaryColor,
                boxShadow: `0 0 10px ${secondaryColor}`,
              }}
            />
            <span
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 22,
                fontWeight: 900,
                letterSpacing: "0.08em",
                color: "#ffffff",
                textTransform: "uppercase",
              }}
            >
              {accentLabel || "KEY INSIGHT"}
            </span>
          </div>
        </div>
      )}

      {/* Paper-Cutout Pop-In Card */}
      {calloutStyle === "cutout_card" && (
        <div
          style={{
            position: "absolute",
            top: 760,
            left: 80,
            right: 80,
            zIndex: 8,
            opacity: calloutSpring,
            transform: `scale(${calloutSpring}) translateY(${(1 - calloutSpring) * 20}px)`,
            backgroundColor: "rgba(10, 15, 30, 0.94)",
            border: `2px solid ${primaryColor}bb`,
            borderRadius: 24,
            padding: "20px 28px",
            boxShadow: `0 20px 50px rgba(0,0,0,0.85), 0 0 30px ${primaryColor}44`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 900, color: primaryColor, letterSpacing: "0.14em", textTransform: "uppercase" }}>
              VERIFIED DETAIL
            </span>
          </div>
          <p style={{ margin: 0, fontFamily: "system-ui, -apple-system, sans-serif", fontSize: 24, fontWeight: 800, color: "#ffffff", lineHeight: 1.25 }}>
            {accentLabel && !isDuplicateText(punchlineStamp || headline, accentLabel) ? accentLabel : ""}
          </p>
        </div>
      )}

      {/* 5. Opening Hook Banner (0-3.5s) OR Sharp Documentary Red-Bar Badge + Anton Power Headline */}
      {isHookBanner && (headline || punchlineStamp) ? (
        <OpeningHookBanner
          headline={punchlineStamp || headline || ""}
          topLine={hookTopLine}
          yellowLine={hookYellowLine}
        />
      ) : (
        showOverlay && (headline || punchlineStamp) && (
          <div
            style={{
              position: "absolute",
              top: 340,
              left: 56,
              right: 56,
              zIndex: 10,
              opacity: enterSpring,
              transform: `translateY(${(1 - enterSpring) * -16}px)`,
            }}
          >
            {badgeText.trim() && (
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 10,
                  padding: "6px 18px 6px 12px",
                  backgroundColor: "rgba(6, 11, 24, 0.90)",
                  borderLeft: `5px solid ${sanitizeDocColors(primaryColor, secondaryColor).primary}`,
                  borderTop: "1px solid rgba(255,255,255,0.14)",
                  borderRight: "1px solid rgba(255,255,255,0.14)",
                  borderBottom: "1px solid rgba(255,255,255,0.14)",
                  marginBottom: 12,
                  boxShadow: "0 8px 24px rgba(0, 0, 0, 0.65)",
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_BODY,
                    fontSize: 15,
                    fontWeight: 800,
                    letterSpacing: "0.14em",
                    color: sanitizeDocColors(primaryColor, secondaryColor).secondary,
                    textTransform: "uppercase",
                  }}
                >
                  {badgeText}
                </span>
              </div>
            )}

            {/* Sleek Gold-Amber Highlight Sweep Behind Anton Headline */}
            <div style={{ position: "relative", display: "inline-block" }}>
              <div
                style={{
                  position: "absolute",
                  bottom: 4,
                  left: -6,
                  right: -6,
                  height: "36%",
                  backgroundColor: `${sanitizeDocColors(primaryColor, secondaryColor).secondary}44`,
                  borderRadius: 4,
                  filter: "blur(4px)",
                  zIndex: -1,
                }}
              />
              <h1
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 64,
                  fontWeight: 400,
                  color: DOC_PALETTE.ice,
                  letterSpacing: "0.02em",
                  margin: 0,
                  lineHeight: 1.04,
                  textTransform: "uppercase",
                  WebkitTextStroke: "2px rgba(0, 0, 0, 0.9)",
                  paintOrder: "stroke fill",
                  textShadow:
                    "0 6px 26px rgba(0,0,0,0.95), 0 0 35px rgba(0,0,0,0.85)",
                  overflowWrap: "break-word",
                }}
              >
                {punchlineStamp || headline}
              </h1>
            </div>

            {subHeadline && !isDuplicateText(punchlineStamp || headline, subHeadline) && (
              <p
                style={{
                  fontFamily: FONT_BODY,
                  fontSize: 22,
                  fontWeight: 700,
                  color: "rgba(255, 255, 255, 0.92)",
                  margin: "12px 0 0 0",
                  letterSpacing: "0.01em",
                  textShadow: "0 2px 14px rgba(0,0,0,0.95)",
                  overflowWrap: "break-word",
                }}
              >
                {subHeadline}
              </p>
            )}
          </div>
        )
      )}

      {/* 3D Glossy Crimson/White Callout Plaque (only distinct numeric stats/years/entities, safe corner alignment) */}
      {calloutLabel && !isDuplicateText(punchlineStamp || headline, calloutLabel) && (
        <RedCalloutPlaque
          label={calloutLabel}
          sub={calloutSub}
          headline={punchlineStamp || headline}
          showPin={Boolean(showPointerPin)}
          top={isHookBanner ? 430 : 495}
          align="right"
        />
      )}

      {/* 6. Subtle Tiny Bottom-Left Credit Pill (Safe at bottom: 445, above capshade & captions) */}
      {displayCredit.trim() && (
        <div
          style={{
            position: "absolute",
            bottom: 445,
            left: 54,
            zIndex: 9,
            opacity: enterSpring,
          }}
        >
          <span
            style={{
              fontFamily: FONT_BODY,
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.78)",
              letterSpacing: "0.04em",
              backgroundColor: "rgba(6, 11, 24, 0.84)",
              padding: "4px 12px",
              borderLeft: `3px solid ${sanitizeDocColors(primaryColor, secondaryColor).primary}`,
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
