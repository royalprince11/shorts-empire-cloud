import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

// ============================================================================
// COMPONENT 2: ANIMATED ZOOMING MAP (AnimatedMapZoom)
// Clean stylized dark-grid SVG map with smooth zoom, glowing highlight & pin drop
// ============================================================================

export interface AnimatedMapZoomProps {
  locationName?: string;
  regionLabel?: string;
  coordinatesText?: string;
  targetRegion?: "india" | "usa" | "china" | "pakistan" | "europe" | "world" | string;
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
}

export const AnimatedMapZoom: React.FC<AnimatedMapZoomProps> = ({
  locationName = "GLOBAL RADAR",
  regionLabel = "GLOBAL THEATER",
  coordinatesText = "INTEL COORDINATES",
  targetRegion = "world",
  headline,
  subHeadline,
  badgeText = "GEOPOLITICAL RADAR",
  primaryColor = "#06b6d4",
  secondaryColor = "#ef4444",
  creditText,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Normalize region strictly based on explicit inputs
  const reg = (targetRegion || locationName || "").toLowerCase();
  const isIndia = reg.includes("india") || reg.includes("delhi") || reg.includes("mumbai") || reg.includes("chennai") || reg.includes("kolkata") || reg.includes("kashmir") || reg.includes("punjab") || reg.includes("gujarat") || reg.includes("bengaluru") || reg.includes("haryana") || reg.includes("uttar pradesh") || reg.includes("bihar");
  const isUsa = reg.includes("usa") || reg.includes("america") || reg.includes("washington") || reg.includes("york") || reg.includes("california");
  const isChina = reg.includes("china") || reg.includes("beijing") || reg.includes("shanghai");
  const isJapan = reg.includes("japan") || reg.includes("tokyo") || reg.includes("osaka") || reg.includes("kyoto");
  const isPakistan = reg.includes("pakistan") || reg.includes("lahore") || reg.includes("karachi") || reg.includes("islamabad");
  const isEurope = reg.includes("europe") || reg.includes("london") || reg.includes("paris") || reg.includes("berlin") || reg.includes("uk") || reg.includes("britain");
  const isRussia = reg.includes("russia") || reg.includes("moscow");
  const isMiddleEast = reg.includes("dubai") || reg.includes("uae") || reg.includes("qatar") || reg.includes("saudi") || reg.includes("doha") || reg.includes("middle east");
  const isOlympicsOrWorld = reg.includes("olympic") || reg.includes("world") || reg.includes("global") || (!isIndia && !isUsa && !isChina && !isJapan && !isPakistan && !isEurope && !isRussia && !isMiddleEast);

  // Transform origin based on target region
  let origin = "50% 50%";
  let targetCoords = coordinatesText || "GLOBAL INTEL RADAR";
  let targetDisplay = locationName || "GLOBAL THEATER";
  let displayRegion = regionLabel || "INTERNATIONAL";

  if (isIndia) {
    origin = "56% 54%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "28.6139° N, 77.2090° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "NEW DELHI, INDIA";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "SOUTH ASIA / INDIA";
  } else if (isUsa) {
    origin = "28% 42%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "38.9072° N, 77.0369° W";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "WASHINGTON D.C., USA";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "NORTH AMERICA";
  } else if (isJapan) {
    origin = "84% 38%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "35.6762° N, 139.6503° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "TOKYO, JAPAN";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "EAST ASIA / PACIFIC";
  } else if (isChina) {
    origin = "72% 44%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "39.9042° N, 116.4074° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "BEIJING, CHINA";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "EAST ASIA";
  } else if (isPakistan) {
    origin = "51% 50%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "33.6844° N, 73.0479° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "ISLAMABAD, PAKISTAN";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "SOUTH ASIA";
  } else if (isEurope) {
    origin = "48% 36%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "51.5074° N, 0.1278° W";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "LONDON, EUROPE";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "WESTERN EUROPE";
  } else if (isRussia) {
    origin = "62% 26%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "55.7558° N, 37.6173° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "MOSCOW, RUSSIA";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "EURASIA";
  } else if (isMiddleEast) {
    origin = "56% 45%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "25.2048° N, 55.2708° E";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "DUBAI, MIDDLE EAST";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "MIDDLE EAST";
  } else {
    origin = "50% 50%";
    targetCoords = coordinatesText && coordinatesText !== "INTEL COORDINATES" ? coordinatesText : "GLOBAL INTEL RADAR";
    targetDisplay = locationName && locationName !== "GLOBAL RADAR" ? locationName : "INTERNATIONAL";
    displayRegion = regionLabel && regionLabel !== "GLOBAL THEATER" ? regionLabel : "GLOBAL THEATER";
  }

  // Camera Zoom Spring: 1.0 -> 1.65
  const zoomSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 60, mass: 0.8 },
  });
  const cameraScale = interpolate(zoomSpring, [0, 1], [1.0, 1.65]);

  // Entrance spring for UI elements
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 100 },
  });

  // Pin Drop Spring
  const pinSpring = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: { damping: 11, stiffness: 120 },
  });
  const pinY = interpolate(pinSpring, [0, 1], [-70, 0]);
  const pinOpacity = interpolate(pinSpring, [0, 0.5], [0, 1]);

  // Pulsing Radar Rings
  const radarCycle = (frame % 36) / 36;
  const radarScale1 = 1 + radarCycle * 2.2;
  const radarOpacity1 = Math.max(0, (1 - radarCycle) * 0.85);

  const radarCycle2 = ((frame + 18) % 36) / 36;
  const radarScale2 = 1 + radarCycle2 * 2.2;
  const radarOpacity2 = Math.max(0, (1 - radarCycle2) * 0.85);

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#070a13",
      }}
    >
      {/* 1. Technical Dark-Grid Background */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(to right, rgba(30, 41, 59, 0.35) 1px, transparent 1px), linear-gradient(to bottom, rgba(30, 41, 59, 0.35) 1px, transparent 1px)",
          backgroundSize: "60px 60px",
          pointerEvents: "none",
        }}
      />

      {/* Ambient Radial Vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse at 50% 50%, rgba(6, 182, 212, 0.08) 0%, transparent 60%, rgba(2, 6, 23, 0.85) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Top and Bottom Scrims */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 380,
          background:
            "linear-gradient(to bottom, rgba(7, 10, 19, 0.95) 0%, rgba(7, 10, 19, 0.6) 60%, transparent 100%)",
          zIndex: 4,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 480,
          background:
            "linear-gradient(to top, rgba(7, 10, 19, 0.95) 0%, rgba(7, 10, 19, 0.5) 60%, transparent 100%)",
          zIndex: 4,
          pointerEvents: "none",
        }}
      />

      {/* 2. Scalable Animated Map Viewport */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          transform: `scale(${cameraScale})`,
          transformOrigin: origin,
          transition: "transform 0.1s ease-out",
        }}
      >
        <svg
          viewBox="0 0 1000 1000"
          width="1000"
          height="1000"
          style={{ overflow: "visible" }}
        >
          <defs>
            <filter id="mapGlow" x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="8" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
            <radialGradient id="regionHighlight" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor={secondaryColor} stopOpacity="0.45" />
              <stop offset="100%" stopColor={secondaryColor} stopOpacity="0.05" />
            </radialGradient>
          </defs>

          {/* Coordinate Crosshairs */}
          <line x1="100" y1="500" x2="900" y2="500" stroke="#1e293b" strokeWidth="1" strokeDasharray="6 6" />
          <line x1="500" y1="100" x2="500" y2="900" stroke="#1e293b" strokeWidth="1" strokeDasharray="6 6" />
          <circle cx="500" cy="500" r="380" fill="none" stroke="#1e293b" strokeWidth="1" strokeDasharray="8 8" opacity="0.6" />

          {/* Context Landmasses (Muted Charcoal World Outline) */}
          {/* North America */}
          <path
            d="M120 220 L280 200 L340 280 L290 380 L230 420 L200 480 L160 410 L130 310 Z"
            fill="#131c2e"
            stroke="#1e293b"
            strokeWidth="2"
          />
          {/* South America */}
          <path
            d="M240 500 L330 530 L350 640 L300 760 L260 780 L230 630 Z"
            fill="#131c2e"
            stroke="#1e293b"
            strokeWidth="2"
          />
          {/* Europe */}
          <path
            d="M440 220 L530 210 L540 310 L470 330 L430 290 Z"
            fill={isEurope ? "url(#regionHighlight)" : "#131c2e"}
            stroke={isEurope ? secondaryColor : "#1e293b"}
            strokeWidth={isEurope ? "3" : "2"}
            filter={isEurope ? "url(#mapGlow)" : undefined}
          />
          {/* Africa */}
          <path
            d="M440 360 L540 360 L570 480 L540 640 L480 680 L440 540 Z"
            fill="#131c2e"
            stroke="#1e293b"
            strokeWidth="2"
          />
          {/* East Asia & China */}
          <path
            d="M620 250 L820 230 L850 370 L760 420 L660 380 Z"
            fill={isChina ? "url(#regionHighlight)" : "#131c2e"}
            stroke={isChina ? secondaryColor : "#1e293b"}
            strokeWidth={isChina ? "3" : "2"}
            filter={isChina ? "url(#mapGlow)" : undefined}
          />
          {/* Pakistan Landmass */}
          <path
            d="M510 420 L540 400 L555 450 L535 490 L505 460 Z"
            fill={isPakistan ? "url(#regionHighlight)" : "#131c2e"}
            stroke={isPakistan ? secondaryColor : "#1e293b"}
            strokeWidth={isPakistan ? "3" : "2"}
            filter={isPakistan ? "url(#mapGlow)" : undefined}
          />

          {/* India Subcontinent (Detailed Stylized Path) */}
          <path
            d="M545 425 
               L575 410 L605 435 L625 430 L635 460 
               L610 475 L590 535 L565 620 L555 640 
               L545 610 L530 540 L535 480 L550 450 Z"
            fill={isIndia ? "url(#regionHighlight)" : "#131c2e"}
            stroke={isIndia ? secondaryColor : "#1e293b"}
            strokeWidth={isIndia ? "4" : "2"}
            filter={isIndia ? "url(#mapGlow)" : undefined}
          />

          {/* Australia */}
          <path
            d="M740 600 L860 610 L870 710 L790 750 L730 680 Z"
            fill="#131c2e"
            stroke="#1e293b"
            strokeWidth="2"
          />

          {/* Japan Archipelago */}
          <path
            d="M840 280 L865 295 L875 330 L860 360 L848 350 L858 315 Z"
            fill={isJapan ? "url(#regionHighlight)" : "#131c2e"}
            stroke={isJapan ? secondaryColor : "#1e293b"}
            strokeWidth={isJapan ? "3" : "2"}
            filter={isJapan ? "url(#mapGlow)" : undefined}
          />

          {/* Pulsing Pin Marker on India (New Delhi / Center) */}
          {isIndia && (
            <g transform="translate(565, 490)">
              {/* Radar Rings */}
              <circle cx="0" cy="0" r="28" fill="none" stroke={secondaryColor} strokeWidth="3" transform={`scale(${radarScale1})`} opacity={radarOpacity1} />
              <circle cx="0" cy="0" r="28" fill="none" stroke={primaryColor} strokeWidth="2" transform={`scale(${radarScale2})`} opacity={radarOpacity2} />
              {/* Ground Pin Dot */}
              <circle cx="0" cy="0" r="6" fill={secondaryColor} />
              {/* Pin Drop */}
              <g transform={`translate(0, ${pinY})`} opacity={pinOpacity}>
                <path d="M0 -34 C-12 -34 -20 -24 -20 -12 C-20 4 0 0 0 0 C0 0 20 4 20 -12 C20 -24 12 -34 0 -34 Z" fill={secondaryColor} filter="url(#mapGlow)" />
                <circle cx="0" cy="-15" r="7" fill="#ffffff" />
              </g>
            </g>
          )}

          {/* Marker for other active regions */}
          {!isIndia && (
            <g transform={
              isUsa ? "translate(240, 310)" :
              isChina ? "translate(740, 320)" :
              isJapan ? "translate(860, 325)" :
              isPakistan ? "translate(525, 440)" :
              isEurope ? "translate(490, 260)" :
              isRussia ? "translate(620, 240)" :
              isMiddleEast ? "translate(555, 450)" :
              "translate(500, 500)"
            }>
              <circle cx="0" cy="0" r="28" fill="none" stroke={secondaryColor} strokeWidth="3" transform={`scale(${radarScale1})`} opacity={radarOpacity1} />
              <circle cx="0" cy="0" r="6" fill={secondaryColor} />
              <g transform={`translate(0, ${pinY})`} opacity={pinOpacity}>
                <path d="M0 -34 C-12 -34 -20 -24 -20 -12 C-20 4 0 0 0 0 C0 0 20 4 20 -12 C20 -24 12 -34 0 -34 Z" fill={secondaryColor} filter="url(#mapGlow)" />
                <circle cx="0" cy="-15" r="7" fill="#ffffff" />
              </g>
            </g>
          )}
        </svg>
      </div>

      {/* 3. Top Geo-Intelligence HUD */}
      <div
        style={{
          position: "absolute",
          top: 320,
          left: 60,
          right: 60,
          zIndex: 10,
          opacity: enterSpring,
          transform: `translateY(${(1 - enterSpring) * -16}px)`,
        }}
      >
        {/* Category Pill */}
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "6px 18px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.85)",
            border: `1.5px solid ${primaryColor}`,
            marginBottom: 16,
            boxShadow: `0 0 16px ${primaryColor}44`,
          }}
        >
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              backgroundColor: secondaryColor,
              boxShadow: `0 0 10px ${secondaryColor}`,
            }}
          />
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: "0.14em",
              color: "#ffffff",
              textTransform: "uppercase",
            }}
          >
            {badgeText}
          </span>
        </div>

        {/* Big Bold Location Display */}
        <h1
          style={{
            fontFamily: "system-ui, -apple-system, sans-serif",
            fontSize: 48,
            fontWeight: 900,
            color: "#ffffff",
            letterSpacing: "0.03em",
            margin: 0,
            lineHeight: 1.15,
            textTransform: "uppercase",
            textShadow: "0 4px 20px rgba(0,0,0,0.9), 0 0 24px rgba(6, 182, 212, 0.4)",
          }}
        >
          {targetDisplay}
        </h1>

        {/* Region & Coordinates Badges */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 16,
            marginTop: 14,
          }}
        >
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 16,
              fontWeight: 800,
              color: secondaryColor,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            REGION: {displayRegion}
          </span>
          <span style={{ color: "#475569" }}>•</span>
          <span
            style={{
              fontFamily: "ui-monospace, monospace",
              fontSize: 14,
              fontWeight: 600,
              color: "#94a3b8",
              letterSpacing: "0.06em",
            }}
          >
            {targetCoords}
          </span>
        </div>

        {subHeadline && (
          <p
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 22,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.88)",
              margin: "12px 0 0 0",
              textShadow: "0 2px 10px rgba(0,0,0,0.9)",
            }}
          >
            {subHeadline}
          </p>
        )}
      </div>

      {/* Subtle Source Pill at bottom: 430 */}
      {creditText && (
        <div
          style={{
            position: "absolute",
            bottom: 430,
            left: 54,
            zIndex: 9,
            opacity: enterSpring,
          }}
        >
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.72)",
              backgroundColor: "rgba(3, 7, 18, 0.7)",
              padding: "4px 12px",
              borderRadius: 6,
              border: "1px solid rgba(255, 255, 255, 0.12)",
            }}
          >
            {/^(source|credit|archive)\s*:/i.test(creditText) ? creditText : `Source: ${creditText}`}
          </span>
        </div>
      )}
    </div>
  );
};


// ============================================================================
// COMPONENT 3: NEWSPAPER / ARTICLE HIGHLIGHTER CUTOUT (NewsHighlightCutout)
// Textured editorial card floating over dark dot-grid with 3D tilt & yellow sweep
// ============================================================================

export interface NewsHighlightCutoutProps {
  publication?: string;
  dateStamp?: string;
  headline?: string;
  subHeadline?: string;
  highlightText?: string;
  stampText?: string;
  sourceCitation?: string;
  creditText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  badgeText?: string;
  mediaUrl?: string;
  layoutVariant?: string;
  skinBg?: string;
}

export const NewsHighlightCutout: React.FC<NewsHighlightCutoutProps> = ({
  publication = "EDITORIAL ARCHIVE",
  dateStamp = "SPECIAL INVESTIGATION REPORT",
  headline = "DOCUMENTED SHIFT CONFIRMED",
  subHeadline = "Verified evidence confirms key findings",
  highlightText,
  stampText = "VERIFIED REPORT",
  sourceCitation = "",
  creditText,
  primaryColor = "#0f172a",
  secondaryColor = "#eab308",
  badgeText = "NEWS DISCLOSURE",
  layoutVariant = "broadsheet_serif",
  skinBg = "#060911",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const isMemo = layoutVariant === "classified_memo";
  const isTabloid = layoutVariant === "breaking_tabloid";
  const sheetBg = isMemo ? "#FAF6EE" : "#FFFFFF";
  const sheetInk = "#0F172A";
  const subInk = "#475569";
  const markerGrad = isTabloid
    ? "linear-gradient(95deg, rgba(255, 230, 0, 0.88) 0%, rgba(250, 204, 21, 0.72) 100%)"
    : "linear-gradient(95deg, rgba(255, 230, 0, 0.82) 0%, rgba(56, 189, 248, 0.52) 100%)";

  // Smooth 3D perspective tilt animation
  const tiltSpring = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 120, mass: 0.85 },
  });
  const cardRotateZ = interpolate(tiltSpring, [0, 1], [-2.5, -1.0]);
  const cardRotateY = interpolate(tiltSpring, [0, 1], [-12, -5.5]);
  const cardScale = interpolate(tiltSpring, [0, 1], [0.94, 1.0]);
  const cardY = interpolate(tiltSpring, [0, 1], [24, 0]);

  // Animated Left-to-Right Cyan/Yellow Highlighter Sweep (frames 6 -> 26)
  const sweepSpring = spring({
    frame: Math.max(0, frame - 6),
    fps,
    config: { damping: 16, stiffness: 95 },
  });
  const sweepWidth = interpolate(sweepSpring, [0, 1], [0, 100]);

  const stampSpring = spring({
    frame: Math.max(0, frame - 14),
    fps,
    config: { damping: 11, stiffness: 160 },
  });

  const displayPub = publication || sourceCitation || "PUBLISHED REPORT";
  const evidencePhrase = highlightText || subHeadline || headline;
  const displayCredit = creditText || (sourceCitation ? `Source: ${sourceCitation}` : "");

  const headlineLen = (headline || "").length;
  const headlineFontSize =
    headlineLen > 65 ? 28 : headlineLen > 45 ? 32 : headlineLen > 28 ? 36 : 42;
  const headlineLineHeight = headlineLen > 45 ? 1.2 : 1.14;

  const evidenceLen = (evidencePhrase || "").length;
  const evidenceFontSize =
    evidenceLen > 90 ? 22 : evidenceLen > 60 ? 24 : 27;

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        background: "linear-gradient(155deg, #38BDF8 0%, #0284C7 56%, #0369A1 100%)",
        perspective: 1400,
      }}
    >
      {/* Bright Studio Grid Texture */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(255, 255, 255, 0.14) 1px, transparent 1px), linear-gradient(90deg, rgba(255, 255, 255, 0.14) 1px, transparent 1px)",
          backgroundSize: "48px 48px",
          opacity: 0.75,
        }}
      />

      {/* Crisp Studio Keylight Glow */}
      <div
        style={{
          position: "absolute",
          top: "38%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: 960,
          height: 960,
          background: "radial-gradient(circle, rgba(255, 255, 255, 0.34) 0%, transparent 65%)",
          pointerEvents: "none",
        }}
      />

      {/* Bottom Readability Scrim for Subtitles */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 440,
          background: "linear-gradient(to top, rgba(2, 16, 36, 0.88) 0%, rgba(2, 16, 36, 0.35) 55%, transparent 100%)",
          zIndex: 4,
          pointerEvents: "none",
        }}
      />

      {/* 3D Tilted White Webpage / Article Proof Card */}
      <div
        style={{
          position: "absolute",
          top: 420,
          left: 62,
          right: 62,
          transform: `translateY(${cardY}px) scale(${cardScale}) perspective(1400px) rotateY(${cardRotateY}deg) rotateX(4deg) rotate(${cardRotateZ}deg)`,
          transformOrigin: "center center",
          backgroundColor: sheetBg,
          borderRadius: 20,
          padding: "36px 40px 52px 40px",
          boxShadow:
            "0 40px 90px rgba(2, 24, 48, 0.45), 0 14px 30px rgba(0, 0, 0, 0.28), 0 0 0 2px rgba(255, 255, 255, 0.9)",
          border: isTabloid ? "3px solid #E01E1E" : "1px solid rgba(203, 213, 225, 0.8)",
          zIndex: 6,
        }}
      >
        {/* Minimal Clean Browser / Webpage Header Bar */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingBottom: 16, borderBottom: "2px solid #E2E8F0", marginBottom: 18 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: "#EF4444", display: "inline-block" }} />
            <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: "#F59E0B", display: "inline-block" }} />
            <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: "#10B981", display: "inline-block" }} />
          </div>
          <div style={{ backgroundColor: "#F1F5F9", padding: "5px 16px", borderRadius: 999, fontFamily: "system-ui, sans-serif", fontSize: 13, fontWeight: 700, color: "#475569", letterSpacing: "0.06em" }}>
            {displayPub}
          </div>
          <div style={{ width: 42 }} />
        </div>

        {/* Masthead */}
        <div style={{ borderBottom: "3px solid #0F172A", paddingBottom: 12 }}>
          <div
            style={{
              fontFamily: "Georgia, serif",
              fontSize: 26,
              fontWeight: 900,
              letterSpacing: "0.10em",
              color: "#E01E1E",
              textTransform: "uppercase",
            }}
          >
            {displayPub}
          </div>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginTop: 6,
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 12,
              fontWeight: 700,
              color: subInk,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            <span>{dateStamp}</span>
            <span>VERIFIED CITATION</span>
          </div>
        </div>

        {/* Main Headline */}
        <h2
          style={{
            fontFamily: "Georgia, serif",
            fontSize: headlineFontSize,
            fontWeight: 900,
            color: sheetInk,
            lineHeight: headlineLineHeight,
            margin: "22px 0 18px 0",
            letterSpacing: "-0.01em",
            overflowWrap: "break-word",
            wordBreak: "break-word",
          }}
        >
          {headline}
        </h2>

        {/* Evidence Quote with Left-to-Right Translucent Cyan/Yellow Highlighter Sweep */}
        <div style={{ position: "relative", marginTop: 18, padding: "10px 4px" }}>
          <div
            style={{
              position: "absolute",
              top: 4,
              bottom: 4,
              left: -8,
              width: `${sweepWidth}%`,
              maxWidth: "calc(100% + 16px)",
              background: markerGrad,
              borderRadius: 6,
              boxShadow: "0 2px 14px rgba(255, 230, 0, 0.45)",
              transform: "rotate(-0.3deg)",
              zIndex: 1,
            }}
          />
          <p
            style={{
              position: "relative",
              zIndex: 2,
              fontFamily: "Georgia, serif",
              fontSize: evidenceFontSize,
              fontWeight: 800,
              color: "#0F172A",
              lineHeight: 1.38,
              margin: 0,
              padding: "4px 8px",
              overflowWrap: "break-word",
              wordBreak: "break-word",
            }}
          >
            "{evidencePhrase}"
          </p>
        </div>

        {/* Clean Stamp */}
        <div
          style={{
            position: "absolute",
            bottom: 20,
            right: 30,
            transform: `rotate(-10deg) scale(${stampSpring})`,
            opacity: stampSpring,
            border: "3px solid #E01E1E",
            borderRadius: 8,
            padding: "5px 14px",
            color: "#E01E1E",
            fontFamily: "system-ui, -apple-system, sans-serif",
            fontSize: 14,
            fontWeight: 900,
            letterSpacing: "0.14em",
            textTransform: "uppercase",
          }}
        >
          {stampText}
        </div>
      </div>

      {/* Subtle Bottom Credit Pill at 430 */}
      {displayCredit && (
        <div
          style={{
            position: "absolute",
            bottom: 430,
            left: 54,
            zIndex: 9,
            opacity: tiltSpring,
          }}
        >
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.75)",
              backgroundColor: "rgba(3, 7, 18, 0.72)",
              padding: "4px 12px",
              borderRadius: 6,
              border: "1px solid rgba(255, 255, 255, 0.14)",
            }}
          >
            {displayCredit}
          </span>
        </div>
      )}
    </div>
  );
};


// ============================================================================
// COMPONENT 4: ANIMATED STAT / COMPARISON CARD (AnimatedStatComparison)
// Animated number counter (0 -> targetValue) OR 2-column side-by-side comparison
// ============================================================================

export interface AnimatedStatComparisonProps {
  headline?: string;
  subHeadline?: string;
  badgeText?: string;
  statNumber?: string | number;
  statValue?: string | number;
  statUnit?: string;
  comparisonBadge?: string;
  leftTitle?: string;
  leftValue?: string | number;
  leftMetric?: string;
  leftPoints?: string[];
  rightTitle?: string;
  rightValue?: string | number;
  rightMetric?: string;
  rightPoints?: string[];
  bars?: Array<{ label: string; value: number; formattedValue?: string }>;
  footerNote?: string;
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
}

export const AnimatedStatComparison: React.FC<AnimatedStatComparisonProps> = ({
  headline = "",
  subHeadline,
  badgeText = "VERIFIED METRIC",
  statNumber = "",
  statValue = "",
  statUnit = "",
  comparisonBadge = "",
  leftTitle,
  leftValue,
  leftMetric = "BASELINE",
  leftPoints,
  rightTitle,
  rightValue,
  rightMetric = "CURRENT REALITY",
  rightPoints,
  bars,
  footerNote,
  primaryColor = "#06b6d4",
  secondaryColor = "#fbbf24",
  creditText,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const rawStatDisplay =
    statNumber !== undefined && statNumber !== null && String(statNumber).trim() !== ""
      ? statNumber
      : statValue;
  const cleanStatStr =
    rawStatDisplay !== undefined && rawStatDisplay !== null ? String(rawStatDisplay).trim() : "";
  const hasValidNumericStat =
    /\d/.test(cleanStatStr) && !/^(?:none|null|undefined|nan|n\/a)$/i.test(cleanStatStr);

  const isComparisonMode = Boolean((leftTitle && rightTitle) || (leftValue && rightValue) || (bars && bars.length > 0));

  // Entrance spring
  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 13, stiffness: 100 },
  });

  // Animated Number Counter Spring (0 -> 1)
  const countSpring = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 18, stiffness: 80 },
  });

  // Progress Bar Spring
  const barSpring = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: { damping: 15, stiffness: 90 },
  });

  // Numeric count-up helper
  const renderAnimatedNumber = (rawVal: string | number | undefined, defaultNum: number = 100) => {
    if (rawVal === undefined || rawVal === null) return "";
    const strVal = String(rawVal).trim();
    if (!strVal) return "";
    const match = strVal.match(/[-+]?\d[\d,]*(?:\.\d+)?/);
    if (!match) return strVal;

    const numStr = match[0].replace(/,/g, "");
    const parsedNum = parseFloat(numStr);
    const targetNum = Number.isFinite(parsedNum) ? parsedNum : defaultNum;
    const isDecimal = numStr.includes(".");
    const isCalendarYear = !isDecimal && Number.isInteger(targetNum) && targetNum >= 1900 && targetNum <= 2099;
    const currentNum = countSpring * targetNum;
    const formattedNum = isDecimal
      ? currentNum.toFixed(1)
      : isCalendarYear
        ? String(Math.round(currentNum))
        : Math.round(currentNum).toLocaleString();

    return strVal.replace(match[0], formattedNum);
  };

  const isYearMetric = /^\s*(?:19\d{2}|20\d{2})\s*$/.test(cleanStatStr);
  const cleanStatUnit = isYearMetric && /^(?:year|years)$/i.test(String(statUnit || "").trim()) ? "" : statUnit;
  const statCharLen = cleanStatStr.length;
  const ringFontSize = statCharLen > 7 ? 64 : statCharLen > 4 ? 82 : 104;

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#060912",
      }}
    >
      {/* Dark Charcoal Dot-Grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: "radial-gradient(#1e293b 1.5px, transparent 1.5px)",
          backgroundSize: "32px 32px",
          opacity: 0.65,
        }}
      />

      {/* Golden/Cyan Radial Glow */}
      <div
        style={{
          position: "absolute",
          top: "46%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: 850,
          height: 850,
          background: `radial-gradient(circle, ${primaryColor}22 0%, ${secondaryColor}11 50%, transparent 70%)`,
          pointerEvents: "none",
        }}
      />

      {/* Top Scrim */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 340,
          background: "linear-gradient(to bottom, rgba(6, 9, 18, 0.95) 0%, transparent 100%)",
          zIndex: 4,
          pointerEvents: "none",
        }}
      />

      {/* Top Header */}
      <div
        style={{
          position: "absolute",
          top: 320,
          left: 60,
          right: 60,
          zIndex: 10,
          opacity: enterSpring,
          transform: `translateY(${(1 - enterSpring) * -16}px)`,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "6px 18px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.8)",
            border: `1.5px solid ${primaryColor}`,
            marginBottom: 16,
            boxShadow: `0 0 16px ${primaryColor}33`,
          }}
        >
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              backgroundColor: secondaryColor,
              boxShadow: `0 0 8px ${secondaryColor}`,
            }}
          />
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: "0.14em",
              color: "#ffffff",
              textTransform: "uppercase",
            }}
          >
            {badgeText}
          </span>
        </div>

        <h1
          style={{
            fontFamily: "system-ui, -apple-system, sans-serif",
            fontSize: 46,
            fontWeight: 900,
            color: "#ffffff",
            margin: 0,
            lineHeight: 1.15,
            textTransform: "uppercase",
            textShadow: "0 4px 20px rgba(0,0,0,0.9)",
          }}
        >
          {headline}
        </h1>

        {subHeadline && (
          <p
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 22,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.85)",
              margin: "12px 0 0 0",
              textShadow: "0 2px 10px rgba(0,0,0,0.8)",
            }}
          >
            {subHeadline}
          </p>
        )}
      </div>

      {/* Main Body: Mode A (Big Stat Counter ONLY when real numeric stat exists) OR Mode B (2-Column Comparison) */}
      {!isComparisonMode ? (
        hasValidNumericStat ? (
          // MODE A: Big Single Stat Counter with Glow Ring (always non-empty centered value + unit)
          <div
            style={{
              position: "absolute",
              top: 560,
              left: 60,
              right: 60,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              zIndex: 8,
              opacity: enterSpring,
            }}
          >
            {/* Luminous Core Ring */}
            <div
              style={{
                position: "relative",
                width: 480,
                height: 480,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <svg
                width="480"
                height="480"
                viewBox="0 0 480 480"
                style={{ position: "absolute", inset: 0, transform: "rotate(-90deg)", zIndex: 1 }}
              >
                <circle
                  cx="240"
                  cy="240"
                  r="210"
                  fill="none"
                  stroke="rgba(30, 41, 59, 0.6)"
                  strokeWidth="10"
                />
                <circle
                  cx="240"
                  cy="240"
                  r="210"
                  fill="none"
                  stroke={primaryColor}
                  strokeWidth="12"
                  strokeDasharray="1320"
                  strokeDashoffset={1320 * (1 - countSpring)}
                  strokeLinecap="round"
                />
              </svg>

              {/* Centered Numeric Value + Unit Inside Ring */}
              <div
                style={{
                  position: "relative",
                  zIndex: 3,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  textAlign: "center",
                  maxWidth: 370,
                  padding: "0 20px",
                }}
              >
                <div
                  style={{
                    fontFamily: "system-ui, -apple-system, sans-serif",
                    fontSize: ringFontSize,
                    fontWeight: 900,
                    color: "#ffffff",
                    letterSpacing: "-0.02em",
                    lineHeight: 1,
                    textShadow: `0 0 35px ${primaryColor}99, 0 4px 20px rgba(0,0,0,0.9)`,
                  }}
                >
                  {renderAnimatedNumber(cleanStatStr)}
                </div>

                {cleanStatUnit ? (
                  <div
                    style={{
                      fontFamily: "system-ui, -apple-system, sans-serif",
                      fontSize: 22,
                      fontWeight: 800,
                      color: secondaryColor,
                      letterSpacing: "0.14em",
                      textTransform: "uppercase",
                      marginTop: 14,
                    }}
                  >
                    {cleanStatUnit}
                  </div>
                ) : null}
              </div>
            </div>

            {/* Comparison Badge Below */}
            {comparisonBadge && (
              <div
                style={{
                  marginTop: 28,
                  padding: "10px 24px",
                  borderRadius: 999,
                  backgroundColor: "rgba(15, 23, 42, 0.9)",
                  border: "1.5px solid #22c55e",
                  color: "#4ade80",
                  fontFamily: "system-ui, -apple-system, sans-serif",
                  fontSize: 18,
                  fontWeight: 800,
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                  boxShadow: "0 0 20px rgba(34, 197, 94, 0.3)",
                }}
              >
                {comparisonBadge}
              </div>
            )}
          </div>
        ) : (
          // Safeguard: NEVER render an empty glowing ring if statNumber & statValue lack digits
          <div
            style={{
              position: "absolute",
              top: 620,
              left: 68,
              right: 68,
              zIndex: 8,
              opacity: enterSpring,
              backgroundColor: "rgba(15, 23, 42, 0.88)",
              border: `2px solid ${primaryColor}`,
              borderRadius: 24,
              padding: "44px 36px",
              boxShadow: `0 25px 60px rgba(0,0,0,0.85), 0 0 30px ${primaryColor}22`,
              textAlign: "center",
            }}
          >
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 38,
                fontWeight: 900,
                color: "#ffffff",
                lineHeight: 1.25,
                textTransform: "uppercase",
              }}
            >
              {headline || comparisonBadge || "VERIFIED EVIDENCE"}
            </div>
            {subHeadline && (
              <p
                style={{
                  fontFamily: "system-ui, -apple-system, sans-serif",
                  fontSize: 22,
                  fontWeight: 600,
                  color: "#cbd5e1",
                  marginTop: 18,
                  lineHeight: 1.4,
                }}
              >
                {subHeadline}
              </p>
            )}
          </div>
        )
      ) : (
        // MODE B: Clean 2-Column Side-by-Side Comparison
        <div
          style={{
            position: "absolute",
            top: 560,
            left: 54,
            right: 54,
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 20,
            zIndex: 8,
            opacity: enterSpring,
          }}
        >
          {/* Column A */}
          <div
            style={{
              backgroundColor: "rgba(15, 23, 42, 0.85)",
              border: `2px solid ${primaryColor}`,
              borderRadius: 20,
              padding: "28px 24px",
              boxShadow: `0 20px 50px rgba(0, 0, 0, 0.7), 0 0 25px ${primaryColor}22`,
            }}
          >
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 20,
                fontWeight: 800,
                color: "#ffffff",
                letterSpacing: "0.06em",
                textTransform: "uppercase",
              }}
            >
              {leftTitle || "BASELINE"}
            </div>
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 54,
                fontWeight: 900,
                color: primaryColor,
                lineHeight: 1.1,
                margin: "12px 0 6px 0",
              }}
            >
              {renderAnimatedNumber(leftValue || "100")}
            </div>
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 14,
                fontWeight: 600,
                color: "#94a3b8",
                textTransform: "uppercase",
              }}
            >
              {leftMetric}
            </div>

            {/* Animated Bar */}
            <div
              style={{
                width: "100%",
                height: 8,
                backgroundColor: "rgba(30, 41, 59, 0.8)",
                borderRadius: 4,
                margin: "18px 0",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${barSpring * 65}%`,
                  height: "100%",
                  backgroundColor: primaryColor,
                  borderRadius: 4,
                  boxShadow: `0 0 10px ${primaryColor}`,
                }}
              />
            </div>

            {leftPoints && (
              <ul style={{ margin: 0, paddingLeft: 18, color: "#cbd5e1", fontSize: 15, lineHeight: 1.5 }}>
                {leftPoints.slice(0, 3).map((pt, i) => (
                  <li key={i}>{pt}</li>
                ))}
              </ul>
            )}
          </div>

          {/* Column B */}
          <div
            style={{
              backgroundColor: "rgba(15, 23, 42, 0.85)",
              border: `2px solid ${secondaryColor}`,
              borderRadius: 20,
              padding: "28px 24px",
              boxShadow: `0 20px 50px rgba(0, 0, 0, 0.7), 0 0 25px ${secondaryColor}22`,
            }}
          >
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 20,
                fontWeight: 800,
                color: "#ffffff",
                letterSpacing: "0.06em",
                textTransform: "uppercase",
              }}
            >
              {rightTitle || "BREAKTHROUGH"}
            </div>
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 54,
                fontWeight: 900,
                color: secondaryColor,
                lineHeight: 1.1,
                margin: "12px 0 6px 0",
              }}
            >
              {renderAnimatedNumber(rightValue || "280")}
            </div>
            <div
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 14,
                fontWeight: 600,
                color: "#94a3b8",
                textTransform: "uppercase",
              }}
            >
              {rightMetric}
            </div>

            {/* Animated Bar */}
            <div
              style={{
                width: "100%",
                height: 8,
                backgroundColor: "rgba(30, 41, 59, 0.8)",
                borderRadius: 4,
                margin: "18px 0",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${barSpring * 95}%`,
                  height: "100%",
                  backgroundColor: secondaryColor,
                  borderRadius: 4,
                  boxShadow: `0 0 10px ${secondaryColor}`,
                }}
              />
            </div>

            {rightPoints && (
              <ul style={{ margin: 0, paddingLeft: 18, color: "#cbd5e1", fontSize: 15, lineHeight: 1.5 }}>
                {rightPoints.slice(0, 3).map((pt, i) => (
                  <li key={i}>{pt}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {/* Credit Pill at 430 */}
      {creditText && (
        <div
          style={{
            position: "absolute",
            bottom: 430,
            left: 54,
            zIndex: 9,
            opacity: enterSpring,
          }}
        >
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.72)",
              backgroundColor: "rgba(3, 7, 18, 0.7)",
              padding: "4px 12px",
              borderRadius: 6,
              border: "1px solid rgba(255, 255, 255, 0.12)",
            }}
          >
            {creditText}
          </span>
        </div>
      )}
    </div>
  );
};


// ============================================================================
// COMPONENT 5: KINETIC IMPACT TEXT (KineticImpactText)
// High-energy typography for 0-3s hook / twist / no-photo fallback beats
// ============================================================================

export interface KineticImpactTextProps {
  headline?: string;
  subHeadline?: string;
  punchlineText?: string;
  badgeText?: string;
  citationBadge?: string;
  metricNumber?: string;
  metricLabel?: string;
  primaryColor?: string;
  secondaryColor?: string;
  accentColor?: string;
  creditText?: string;
}

export const KineticImpactText: React.FC<KineticImpactTextProps> = ({
  headline = "THE CRITICAL BREAKTHROUGH",
  subHeadline = "Yeh sach aapko koi nahi batayega",
  punchlineText,
  badgeText = "CRITICAL REVEAL",
  citationBadge,
  metricNumber,
  metricLabel,
  primaryColor = "#facc15",
  secondaryColor = "#ef4444",
  accentColor,
  creditText,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const activeColor = accentColor || primaryColor;

  // Staggered Spring Pop for Punch Words
  const popSpring = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 130, mass: 0.6 },
  });
  const textScale = interpolate(popSpring, [0, 1], [0.90, 1.0]);
  const textOpacity = interpolate(popSpring, [0, 0.3], [0, 1]);

  // Underline expansion spring
  const lineSpring = spring({
    frame: Math.max(0, frame - 5),
    fps,
    config: { damping: 14, stiffness: 120 },
  });
  const lineWidth = interpolate(lineSpring, [0, 1], [0, 90]);

  // Entrance spring for card container
  const cardSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 90 },
  });
  const cardScale = interpolate(cardSpring, [0, 1], [0.94, 1.0]);
  const cardOpacity = interpolate(cardSpring, [0, 0.4], [0, 1]);

  const rawWords = (punchlineText || headline || "").trim().split(/\s+/);
  const words = rawWords.slice(0, 10);

  // Subtle pulsing glow
  const pulse = Math.sin((frame / fps) * Math.PI * 2) * 0.15 + 0.85;

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#050811",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "0 60px",
        textAlign: "center",
      }}
    >
      {/* 1. Animated Technical Grid Background */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(to right, rgba(30, 41, 59, 0.3) 1px, transparent 1px), linear-gradient(to bottom, rgba(30, 41, 59, 0.3) 1px, transparent 1px)",
          backgroundSize: "60px 60px",
          backgroundPosition: `${(frame * 0.3) % 60}px ${(frame * 0.3) % 60}px`,
          opacity: 0.75,
        }}
      />

      {/* 2. Rotating Geometric Reticle Behind Card */}
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: `translate(-50%, -50%) rotate(${frame * 0.15}deg)`,
          width: 920,
          height: 920,
          borderRadius: "50%",
          border: "1.5px dashed rgba(255, 255, 255, 0.08)",
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            position: "absolute",
            inset: 60,
            borderRadius: "50%",
            border: `1px solid ${activeColor}15`,
          }}
        />
      </div>

      {/* 3. Deep Radial Flares & Ambient Glow */}
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: 850,
          height: 850,
          background: `radial-gradient(circle, ${activeColor}24 0%, ${secondaryColor}14 45%, transparent 70%)`,
          filter: "blur(40px)",
          opacity: pulse,
          pointerEvents: "none",
        }}
      />

      {/* 4. Balanced Center-Aligned Frosted Glass Dossier Card */}
      <div
        style={{
          width: 960,
          minHeight: 760,
          position: "relative",
          zIndex: 8,
          borderRadius: 36,
          background: "linear-gradient(180deg, rgba(15, 23, 42, 0.94) 0%, rgba(6, 10, 20, 0.97) 100%)",
          border: "1.5px solid rgba(255, 255, 255, 0.14)",
          boxShadow: `0 30px 80px rgba(0,0,0,0.85), 0 0 50px ${activeColor}22`,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          padding: "60px 48px",
          transform: `scale(${cardScale})`,
          opacity: cardOpacity,
        }}
      >
        {/* Card Header: Category Badge + Citation */}
        <div
          style={{
            width: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 36,
            paddingBottom: 20,
            borderBottom: "1px solid rgba(255, 255, 255, 0.08)",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "8px 20px",
              borderRadius: 999,
              backgroundColor: "rgba(255, 255, 255, 0.06)",
              border: `1.5px solid ${activeColor}`,
              boxShadow: `0 0 16px ${activeColor}40`,
            }}
          >
            <div
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                backgroundColor: secondaryColor,
                boxShadow: `0 0 10px ${secondaryColor}`,
                transform: `scale(${pulse})`,
              }}
            />
            <span
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 14,
                fontWeight: 900,
                letterSpacing: "0.14em",
                color: "#ffffff",
                textTransform: "uppercase",
              }}
            >
              {badgeText}
            </span>
          </div>

          <div
            style={{
              fontFamily: "ui-monospace, monospace",
              fontSize: 13,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.65)",
              letterSpacing: "0.06em",
              textTransform: "uppercase",
            }}
          >
            {citationBadge || "VERIFIED DOSSIER"}
          </div>
        </div>

        {/* Central Kinetic Typography */}
        <div
          style={{
            transform: `scale(${textScale})`,
            opacity: textOpacity,
            width: "100%",
          }}
        >
          <h1
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 64,
              fontWeight: 900,
              color: "#ffffff",
              letterSpacing: "0.02em",
              lineHeight: 1.18,
              margin: 0,
              textTransform: "uppercase",
              textShadow: "0 6px 30px rgba(0,0,0,0.95), 0 0 40px rgba(0,0,0,0.85)",
            }}
          >
            {words.map((w, idx) => {
              const isAccent = idx === words.length - 1 || idx === 1;
              return (
                <span
                  key={idx}
                  style={{
                    color: isAccent ? activeColor : "#ffffff",
                    textShadow: isAccent ? `0 0 30px ${activeColor}88` : undefined,
                    display: "inline-block",
                    margin: "0 8px",
                  }}
                >
                  {w}
                </span>
              );
            })}
          </h1>

          {/* Glowing Animated Accent Underline */}
          <div
            style={{
              width: `${lineWidth}%`,
              height: 6,
              backgroundColor: activeColor,
              borderRadius: 3,
              margin: "26px auto 0 auto",
              boxShadow: `0 0 20px ${activeColor}`,
            }}
          />

          {/* Subtitle Explanatory Sentence */}
          {subHeadline && (
            <p
              style={{
                fontFamily: "system-ui, -apple-system, sans-serif",
                fontSize: 26,
                fontWeight: 600,
                color: "rgba(255, 255, 255, 0.92)",
                marginTop: 26,
                lineHeight: 1.38,
                letterSpacing: "0.02em",
                textShadow: "0 2px 14px rgba(0,0,0,0.9)",
                maxWidth: 840,
                marginLeft: "auto",
                marginRight: "auto",
              }}
            >
              "{subHeadline}"
            </p>
          )}

          {/* Key Metric Callout Strip */}
          {(metricNumber || metricLabel) && (
            <div
              style={{
                marginTop: 30,
                padding: "16px 28px",
                borderRadius: 18,
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: `1px solid ${activeColor}40`,
                display: "inline-flex",
                alignItems: "center",
                gap: 16,
              }}
            >
              {metricNumber && (
                <span
                  style={{
                    fontFamily: "system-ui, -apple-system, sans-serif",
                    fontSize: 32,
                    fontWeight: 900,
                    color: activeColor,
                    textShadow: `0 0 20px ${activeColor}60`,
                  }}
                >
                  {metricNumber}
                </span>
              )}
              {metricLabel && (
                <span
                  style={{
                    fontFamily: "system-ui, -apple-system, sans-serif",
                    fontSize: 18,
                    fontWeight: 700,
                    color: "#ffffff",
                    letterSpacing: "0.04em",
                    textTransform: "uppercase",
                  }}
                >
                  {metricLabel}
                </span>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 5. Bottom Credit Pill */}
      {creditText && (
        <div
          style={{
            position: "absolute",
            bottom: 430,
            zIndex: 9,
          }}
        >
          <span
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.72)",
              backgroundColor: "rgba(3, 7, 18, 0.75)",
              padding: "6px 14px",
              borderRadius: 8,
              border: "1px solid rgba(255, 255, 255, 0.12)",
            }}
          >
            {/^(source|credit|archive)\s*:/i.test(creditText) ? creditText : `Source: ${creditText}`}
          </span>
        </div>
      )}
    </div>
  );
};
