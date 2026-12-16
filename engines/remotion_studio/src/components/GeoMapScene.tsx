import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface GeoMapSceneProps {
  headline?: string;
  subHeadline?: string;
  locationName?: string;
  coordinatesText?: string;
  badgeText?: string;
  primaryColor?: string;
  secondaryColor?: string;
  startZoom?: number;
  endZoom?: number;
  regionLabel?: string;
}

export const GeoMapScene: React.FC<GeoMapSceneProps> = ({
  headline = "STRATEGIC GEOGRAPHIC CHOKEPOINT",
  subHeadline = "Malacca Strait Naval & Trade Telemetry",
  locationName = "STRAIT OF MALACCA",
  coordinatesText = "1.43° N, 102.89° E — INDO-PACIFIC",
  badgeText = "GEOPOLITICAL SATELLITE INTEL",
  primaryColor = "#06b6d4",
  secondaryColor = "#3b82f6",
  startZoom = 1.0,
  endZoom = 1.6,
  regionLabel = "PRIMARY MARITIME CORRIDOR",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Smooth camera flyTo zoom-in interpolation
  const cameraProgress = interpolate(frame, [0, 90], [0, 1], {
    extrapolateRight: "clamp",
  });
  const zoomScale = interpolate(cameraProgress, [0, 1], [startZoom, endZoom]);
  const panX = interpolate(cameraProgress, [0, 1], [0, -60]);
  const panY = interpolate(cameraProgress, [0, 1], [0, 40]);

  // Route animation stroke dashoffset (draws line from frame 20 to 60)
  const routeDash = interpolate(frame, [20, 65], [600, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Radar ping pulse
  const pingScale = ((frame % 30) / 30) * 2.5 + 1.0;
  const pingOpacity = 1.0 - (frame % 30) / 30;

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "flex-start",
        paddingTop: 180,
        boxSizing: "border-box",
        position: "relative",
      }}
    >
      {/* Top Header */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          marginBottom: 35,
          zIndex: 10,
        }}
      >
        <div
          style={{
            padding: "8px 24px",
            borderRadius: 20,
            background: "rgba(15, 23, 42, 0.85)",
            border: `2px solid ${primaryColor}`,
            color: "#ffffff",
            fontSize: 22,
            fontWeight: 800,
            letterSpacing: "1.5px",
            marginBottom: 12,
            boxShadow: `0 0 25px ${primaryColor}44`,
          }}
        >
          • {badgeText} •
        </div>
        <div
          style={{
            color: "#ffffff",
            fontSize: 44,
            fontWeight: 900,
            textAlign: "center",
            textTransform: "uppercase",
            letterSpacing: "1px",
            maxWidth: 920,
            textShadow: "0 4px 20px rgba(0,0,0,0.8)",
          }}
        >
          {headline}
        </div>
        <div
          style={{
            color: "#94a3b8",
            fontSize: 26,
            fontWeight: 600,
            marginTop: 6,
          }}
        >
          {subHeadline}
        </div>
      </div>

      {/* Satellite Map Vector Viewport Container */}
      <div
        style={{
          width: 940,
          height: 1080,
          borderRadius: 36,
          background: "#030712",
          border: `2px solid ${primaryColor}88`,
          boxShadow: `0 35px 90px rgba(0,0,0,0.95), 0 0 50px ${primaryColor}22`,
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Dynamic Zooming Map Canvas Layer */}
        <div
          style={{
            position: "absolute",
            left: -200,
            top: -200,
            width: 1340,
            height: 1480,
            transform: `translate(${panX}px, ${panY}px) scale(${zoomScale})`,
            transformOrigin: "600px 700px",
            transition: "transform 0.05s linear",
          }}
        >
          {/* High-Contrast Stylized Vector Satellite Projection */}
          <svg
            width="1340"
            height="1480"
            viewBox="0 0 1340 1480"
            style={{ width: "100%", height: "100%" }}
          >
            <defs>
              {/* Ocean Gradient */}
              <radialGradient id="oceanGrad" cx="50%" cy="50%" r="60%">
                <stop offset="0%" stopColor="#081e3a" />
                <stop offset="100%" stopColor="#020814" />
              </radialGradient>
              {/* Region Border Glow */}
              <filter id="borderGlow">
                <feGaussianBlur stdDeviation="6" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* Ocean Basin */}
            <rect width="1340" height="1480" fill="url(#oceanGrad)" />

            {/* Geographic Grid Lines */}
            {[200, 400, 600, 800, 1000, 1200].map((coord) => (
              <line
                key={`h-${coord}`}
                x1="0"
                y1={coord}
                x2="1340"
                y2={coord}
                stroke="#1e293b"
                strokeWidth="1"
                strokeDasharray="4 6"
                opacity="0.4"
              />
            ))}
            {[200, 400, 600, 800, 1000, 1200].map((coord) => (
              <line
                key={`v-${coord}`}
                x1={coord}
                y1="0"
                x2={coord}
                y2="1480"
                stroke="#1e293b"
                strokeWidth="1"
                strokeDasharray="4 6"
                opacity="0.4"
              />
            ))}

            {/* Continental Landmass Polygons */}
            <path
              d="M 120 180 Q 250 220 380 340 T 480 620 Q 420 850 340 1100 L 100 1200 L 80 300 Z"
              fill="#0f172a"
              stroke="#334155"
              strokeWidth="2"
            />
            <path
              d="M 680 240 Q 850 200 1120 280 T 1250 680 Q 1100 950 940 1200 L 650 1150 Q 640 850 680 240 Z"
              fill="#0f172a"
              stroke="#334155"
              strokeWidth="2"
            />

            {/* Glowing Strategic Chokepoint Border Polygon */}
            <path
              d="M 440 500 Q 550 560 620 740 Q 560 840 450 780 Z"
              fill="rgba(6, 182, 212, 0.12)"
              stroke={primaryColor}
              strokeWidth="3.5"
              filter="url(#borderGlow)"
            />

            {/* Animated Shipping Route / Flight Path Line */}
            <path
              d="M 280 920 C 420 820, 520 720, 560 620 S 740 420, 920 320"
              fill="none"
              stroke="#eab308"
              strokeWidth="4"
              strokeDasharray="600"
              strokeDashoffset={routeDash}
            />

            {/* Pulsing Pin Center (Target Chokepoint) */}
            <circle
              cx="540"
              cy="680"
              r={12 * pingScale}
              fill="none"
              stroke={primaryColor}
              strokeWidth="2"
              opacity={pingOpacity}
            />
            <circle cx="540" cy="680" r="14" fill="#06b6d4" />
            <circle cx="540" cy="680" r="7" fill="#ffffff" />
          </svg>
        </div>

        {/* Floating Real-Time Geographic Telemetry Card */}
        <div
          style={{
            position: "absolute",
            bottom: 30,
            left: 30,
            right: 30,
            padding: "24px 28px",
            borderRadius: 24,
            background: "rgba(10, 15, 29, 0.92)",
            border: `1.5px solid ${primaryColor}66`,
            boxShadow: "0 20px 50px rgba(0,0,0,0.8)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <div>
            <div
              style={{
                color: primaryColor,
                fontSize: 15,
                fontWeight: 800,
                letterSpacing: 1.5,
                marginBottom: 4,
              }}
            >
              • {regionLabel} •
            </div>
            <div
              style={{
                color: "#ffffff",
                fontSize: 28,
                fontWeight: 900,
                letterSpacing: 0.5,
              }}
            >
              {locationName}
            </div>
            <div
              style={{
                color: "#94a3b8",
                fontSize: 16,
                fontWeight: 600,
                marginTop: 4,
                fontFamily: "monospace",
              }}
            >
              {coordinatesText}
            </div>
          </div>

          {/* Compass / Elevation Badge */}
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: "50%",
              background: "#1e293b",
              border: `2px solid ${secondaryColor}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              color: "#ffffff",
              fontWeight: 900,
              fontSize: 18,
            }}
          >
            🧭 N
          </div>
        </div>
      </div>
    </div>
  );
};
