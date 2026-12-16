import React from "react";
import { Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { DOC_PALETTE, FONT_BODY, FONT_DISPLAY, sanitizeDocColors } from "../styles/typography";

export interface TacticalMapShotProps {
  headline?: string;
  subHeadline?: string;
  videoUrl?: string;
  mediaUrl?: string;
  isVideo?: boolean;
  locationName?: string;
  regionLabel?: string;
  coordinatesText?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
}

const resolveMediaSrc = (url?: string) => {
  if (!url) return undefined;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return staticFile(url.replace(/^\/+/, ""));
};

export const TacticalMapShot: React.FC<TacticalMapShotProps> = ({
  headline = "TACTICAL VECTOR",
  subHeadline = "",
  videoUrl,
  mediaUrl,
  locationName = "MUMBAI SECTOR",
  badgeText = "2.5D TACTICAL MAP",
  primaryColor = DOC_PALETTE.crimson,
  secondaryColor = DOC_PALETTE.gold,
  creditText = "",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const palette = sanitizeDocColors(primaryColor, secondaryColor, DOC_PALETTE.obsidian);

  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 120, mass: 0.8 },
  });

  const resolvedVideo = resolveMediaSrc(videoUrl);
  const resolvedMedia = resolveMediaSrc(mediaUrl);
  const badgeLabel = (locationName || badgeText || "TACTICAL MAP").toUpperCase();

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: DOC_PALETTE.obsidian,
        fontFamily: FONT_BODY,
      }}
    >
      {resolvedVideo ? (
        <OffthreadVideo
          src={resolvedVideo}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      ) : resolvedMedia ? (
        <>
          <Img
            src={resolvedMedia}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(26px) brightness(0.38) saturate(1.15)",
              transform: "scale(1.14)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 390,
              bottom: 470,
              left: 44,
              right: 44,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: 22,
              overflow: "hidden",
              border: `2px solid rgba(255,255,255,0.16)`,
              boxShadow: "0 24px 60px rgba(0,0,0,0.72)",
              backgroundColor: "rgba(6,11,24,0.85)",
            }}
          >
            <Img
              src={resolvedMedia}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "contain",
                transform: `scale(${interpolate(frame, [0, 90], [1.0, 1.05], { extrapolateRight: "clamp" })})`,
              }}
            />
          </div>
        </>
      ) : (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "radial-gradient(circle at 50% 48%, #0b1b38 0%, #060B18 75%, #02050d 100%)",
          }}
        />
      )}

      {/* Subtle Top Gradient Scrim so Headline pops cleanly while leaving map center 100% crisp */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 390,
          background: "linear-gradient(180deg, rgba(4, 10, 22, 0.90) 0%, rgba(4, 10, 22, 0.45) 62%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 4,
        }}
      />

      {/* Sharp Red-Bar Tactical Location Tag & Anton Documentary Title */}
      <div
        style={{
          position: "absolute",
          top: 132,
          left: 52,
          right: 52,
          zIndex: 8,
          opacity: enterSpring,
          transform: `translateY(${(1 - enterSpring) * -14}px)`,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "6px 18px 6px 12px",
            backgroundColor: "rgba(6, 11, 24, 0.92)",
            borderLeft: `6px solid ${palette.primary}`,
            borderTop: "1px solid rgba(255,255,255,0.16)",
            borderRight: "1px solid rgba(255,255,255,0.16)",
            borderBottom: "1px solid rgba(255,255,255,0.16)",
            marginBottom: 10,
            boxShadow: "0 10px 26px rgba(0, 0, 0, 0.72)",
          }}
        >
          <span
            style={{
              fontFamily: FONT_BODY,
              fontSize: 15,
              fontWeight: 800,
              letterSpacing: "0.14em",
              color: palette.secondary,
              textTransform: "uppercase",
            }}
          >
            {badgeLabel}
          </span>
        </div>

        <h1
          style={{
            margin: 0,
            fontFamily: FONT_DISPLAY,
            fontSize: 64,
            fontWeight: 400,
            lineHeight: 1.03,
            color: DOC_PALETTE.ice,
            textTransform: "uppercase",
            letterSpacing: "0.02em",
            textShadow: "0 6px 24px rgba(0, 0, 0, 0.96), 0 2px 6px rgba(0, 0, 0, 0.95)",
          }}
        >
          {headline}
        </h1>
        {subHeadline && (
          <p
            style={{
              margin: "8px 0 0 0",
              fontFamily: FONT_BODY,
              fontSize: 21,
              fontWeight: 600,
              color: "rgba(226, 232, 240, 0.90)",
              lineHeight: 1.3,
              textShadow: "0 2px 12px rgba(0, 0, 0, 0.95)",
              maxWidth: 940,
            }}
          >
            {subHeadline}
          </p>
        )}
      </div>

      {creditText && (
        <div style={{ position: "absolute", bottom: 445, left: 52, zIndex: 9 }}>
          <span
            style={{
              fontFamily: FONT_BODY,
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.78)",
              backgroundColor: "rgba(6, 11, 24, 0.84)",
              padding: "5px 12px",
              borderLeft: `3px solid ${palette.primary}`,
              borderTop: "1px solid rgba(255, 255, 255, 0.14)",
              borderRight: "1px solid rgba(255, 255, 255, 0.14)",
              borderBottom: "1px solid rgba(255, 255, 255, 0.14)",
            }}
          >
            {creditText}
          </span>
        </div>
      )}
    </div>
  );
};
