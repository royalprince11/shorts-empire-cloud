import React, { useMemo } from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { geoMercator, geoPath, geoGraticule10, geoInterpolate } from "d3-geo";
import { feature } from "topojson-client";
import worldAtlas from "world-atlas/countries-110m.json";

export interface HighlightCountry {
  id: string; // ISO 3166-1 numeric string (e.g. "356" India, "064" Bhutan, "840" USA)
  color?: string;
  label?: string;
}

export interface GeoVectorMapProps {
  headline?: string;
  subHeadline?: string;
  locationName?: string;
  regionLabel?: string;
  coordinatesText?: string;
  targetRegion?: string;
  badgeText?: string;
  originCity?: string;
  destCity?: string;
  originCoords?: [number, number]; // [lon, lat]
  destCoords?: [number, number];   // [lon, lat]
  highlightCountries?: HighlightCountry[];
  startScale?: number;
  endScale?: number;
  primaryColor?: string;
  secondaryColor?: string;
  creditText?: string;
}

interface RegionPreset {
  center: [number, number];
  startScale: number;
  endScale: number;
  countries: HighlightCountry[];
  coordsLabel: string;
}

const REGION_PRESETS: Array<{ match: RegExp; preset: RegionPreset }> = [
  {
    match: /bhutan|thimphu|kokrajhar|banarhat|samtse|gelephu/i,
    preset: {
      center: [86.0, 25.5],
      startScale: 920,
      endScale: 1650,
      countries: [
        { id: "356", color: "#fbbf24", label: "INDIA" },
        { id: "064", color: "#ef4444", label: "BHUTAN" },
      ],
      coordsLabel: "27.47° N, 89.64° E • HIMALAYAN CORRIDOR",
    },
  },
  {
    match: /india|delhi|mumbai|gujarat|chennai|bengaluru|kolkata|kashmir/i,
    preset: {
      center: [79.0, 22.5],
      startScale: 780,
      endScale: 1380,
      countries: [{ id: "356", color: "#fbbf24", label: "INDIA" }],
      coordsLabel: "28.61° N, 77.21° E • SOUTH ASIA",
    },
  },
  {
    match: /china|beijing|shanghai|shenzhen/i,
    preset: {
      center: [104.0, 34.5],
      startScale: 520,
      endScale: 920,
      countries: [{ id: "156", color: "#ef4444", label: "CHINA" }],
      coordsLabel: "39.90° N, 116.41° E • EAST ASIA",
    },
  },
  {
    match: /japan|tokyo|osaka|kyoto|shinkansen/i,
    preset: {
      center: [137.5, 36.2],
      startScale: 1100,
      endScale: 1850,
      countries: [{ id: "392", color: "#3b82f6", label: "JAPAN" }],
      coordsLabel: "35.68° N, 139.65° E • PACIFIC CORRIDOR",
    },
  },
  {
    match: /usa|america|united states|washington|new york|california/i,
    preset: {
      center: [-96.0, 38.5],
      startScale: 480,
      endScale: 840,
      countries: [{ id: "840", color: "#3b82f6", label: "USA" }],
      coordsLabel: "38.91° N, 77.04° W • NORTH AMERICA",
    },
  },
  {
    match: /pakistan|islamabad|lahore|karachi/i,
    preset: {
      center: [70.0, 29.5],
      startScale: 880,
      endScale: 1460,
      countries: [{ id: "586", color: "#ef4444", label: "PAKISTAN" }],
      coordsLabel: "33.68° N, 73.05° E • SOUTH ASIA",
    },
  },
  {
    match: /russia|moscow|eurasia/i,
    preset: {
      center: [72.0, 58.0],
      startScale: 340,
      endScale: 560,
      countries: [{ id: "643", color: "#ef4444", label: "RUSSIA" }],
      coordsLabel: "55.76° N, 37.62° E • EURASIA",
    },
  },
  {
    match: /uk|london|britain|england|europe|france|germany/i,
    preset: {
      center: [6.0, 49.5],
      startScale: 780,
      endScale: 1320,
      countries: [
        { id: "826", color: "#3b82f6", label: "UK" },
        { id: "250", color: "#fbbf24", label: "FRANCE" },
        { id: "276", color: "#ef4444", label: "GERMANY" },
      ],
      coordsLabel: "51.51° N, 0.13° W • WESTERN EUROPE",
    },
  },
  {
    match: /middle east|dubai|uae|saudi|qatar|iran|israel/i,
    preset: {
      center: [50.0, 25.5],
      startScale: 840,
      endScale: 1420,
      countries: [
        { id: "784", color: "#fbbf24", label: "UAE" },
        { id: "682", color: "#3b82f6", label: "SAUDI ARABIA" },
      ],
      coordsLabel: "25.20° N, 55.27° E • MIDDLE EAST",
    },
  },
];

export const GeoVectorMap: React.FC<GeoVectorMapProps> = ({
  headline = "STRATEGIC INFRASTRUCTURE CORRIDOR",
  subHeadline = "Geopolitical transit and cross-border alignment vector projection",
  locationName = "GLOBAL CORRIDOR",
  regionLabel = "VECTOR TELEMETRY",
  coordinatesText,
  targetRegion = "",
  badgeText = "GEOPOLITICAL VECTOR MAP",
  originCity,
  destCity,
  originCoords,
  destCoords,
  highlightCountries,
  startScale,
  endScale,
  primaryColor = "#fbbf24",
  secondaryColor = "#3b82f6",
  creditText = "",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const regionText = `${targetRegion} ${locationName} ${headline} ${subHeadline}`;
  const matchedPreset = useMemo(() => {
    for (const item of REGION_PRESETS) {
      if (item.match.test(regionText)) {
        return item.preset;
      }
    }
    return {
      center: [45.0, 26.0] as [number, number],
      startScale: 340,
      endScale: 580,
      countries: [] as HighlightCountry[],
      coordsLabel: "GLOBAL VECTOR PROJECTION",
    };
  }, [regionText]);

  const activeCountries = useMemo(() => {
    if (highlightCountries && highlightCountries.length > 0) return highlightCountries;
    return matchedPreset.countries;
  }, [highlightCountries, matchedPreset]);

  const highlightMap = useMemo(() => {
    const m = new Map<string, HighlightCountry>();
    for (const c of activeCountries) {
      m.set(String(c.id).padStart(3, "0"), c);
    }
    return m;
  }, [activeCountries]);

  // Compute map center & animated zoom scale
  const mapCenter: [number, number] = useMemo(() => {
    if (originCoords && destCoords) {
      return [
        (originCoords[0] + destCoords[0]) / 2,
        (originCoords[1] + destCoords[1]) / 2,
      ];
    }
    if (originCoords) return originCoords;
    return matchedPreset.center;
  }, [originCoords, destCoords, matchedPreset]);

  const zoomStart = startScale ?? matchedPreset.startScale;
  const zoomEnd = endScale ?? matchedPreset.endScale;

  const zoomSpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 55, mass: 1.0 },
  });
  const currentScale = interpolate(zoomSpring, [0, 1], [zoomStart, zoomEnd]);

  const enterSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  // Decode Natural Earth 110m countries GeoJSON once
  const countriesGeo = useMemo(() => {
    const topo = worldAtlas as any;
    const fc = feature(topo, topo.objects.countries) as any;
    return (fc?.features || []) as Array<any>;
  }, []);

  const graticuleGeo = useMemo(() => geoGraticule10(), []);

  // Build D3 Mercator projection for vertical 1080x1920 viewport (map centered around y=1020)
  const projection = useMemo(() => {
    return geoMercator()
      .rotate([-mapCenter[0], 0])
      .center([0, mapCenter[1]])
      .scale(currentScale)
      .translate([540, 1020])
      .clipExtent([[0, 0], [1080, 1920]]);
  }, [mapCenter, currentScale]);

  const pathGen = useMemo(() => geoPath(projection), [projection]);

  // Animated route LineString (if originCoords & destCoords provided)
  const routeSvgPath = useMemo(() => {
    if (!originCoords || !destCoords) return null;
    const interp = geoInterpolate(originCoords, destCoords);
    const arcCoords = Array.from({ length: 25 }, (_, i) => interp(i / 24));
    const lineGeo: any = {
      type: "LineString",
      coordinates: arcCoords,
    };
    return pathGen(lineGeo);
  }, [originCoords, destCoords, pathGen]);

  const projectedOrigin = useMemo(
    () => (originCoords ? projection(originCoords) : null),
    [originCoords, projection]
  );
  const projectedDest = useMemo(
    () => (destCoords ? projection(destCoords) : null),
    [destCoords, projection]
  );

  // Route drawing and radar pulse animation
  const routeProgress = interpolate(frame, [10, 52], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const pulseRadius = 10 + ((frame % 36) / 36) * 28;
  const pulseOpacity = 1 - (frame % 36) / 36;

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        overflow: "hidden",
        backgroundColor: "#060d1b",
      }}
    >
      {/* 1. Deep Ocean Gradient Backdrop */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "radial-gradient(circle at 50% 54%, #0f1f3d 0%, #060d1b 75%, #020617 100%)",
        }}
      />

      {/* 2. Real D3-Geo + World-Atlas Vector Map */}
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0 }}
      >
        <defs>
          <filter id="countryGlow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="8" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Lat/Lon Graticule */}
        <path
          d={pathGen(graticuleGeo) || ""}
          fill="none"
          stroke="rgba(56, 189, 248, 0.10)"
          strokeWidth={1}
        />

        {/* World Countries Polygons */}
        <g>
          {countriesGeo.map((feat: any, idx: number) => {
            const fid = String(feat.id ?? "").padStart(3, "0");
            const hl = highlightMap.get(fid);
            const dStr = pathGen(feat) || "";
            if (!dStr) return null;

            return (
              <path
                key={fid + "_" + idx}
                d={dStr}
                fill={hl ? `${hl.color || primaryColor}cc` : "#152238"}
                stroke={hl ? hl.color || primaryColor : "#263959"}
                strokeWidth={hl ? 3.2 : 1.0}
                filter={hl ? "url(#countryGlow)" : undefined}
              />
            );
          })}
        </g>

        {/* Country Code Labels at Centroids for Highlighted Countries */}
        <g>
          {countriesGeo.map((feat: any, idx: number) => {
            const fid = String(feat.id ?? "").padStart(3, "0");
            const hl = highlightMap.get(fid);
            if (!hl || !hl.label) return null;
            const centroid = pathGen.centroid(feat);
            if (!centroid || Number.isNaN(centroid[0]) || Number.isNaN(centroid[1])) return null;
            return (
              <g key={"lbl_" + fid + "_" + idx} transform={`translate(${centroid[0]}, ${centroid[1]})`}>
                <rect
                  x={-54}
                  y={-16}
                  width={108}
                  height={28}
                  rx={6}
                  fill="rgba(2, 6, 23, 0.86)"
                  stroke={hl.color || primaryColor}
                  strokeWidth={1.6}
                />
                <text
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill="#ffffff"
                  fontSize={14}
                  fontWeight={900}
                  fontFamily="system-ui, -apple-system, sans-serif"
                  letterSpacing="0.08em"
                >
                  {hl.label}
                </text>
              </g>
            );
          })}
        </g>

        {/* Animated Dashed Transit / Geopolitical Route Arc */}
        {routeSvgPath && (
          <>
            <path
              d={routeSvgPath}
              fill="none"
              stroke="rgba(239, 68, 68, 0.35)"
              strokeWidth={10}
              strokeLinecap="round"
            />
            <path
              d={routeSvgPath}
              fill="none"
              stroke="#fef08a"
              strokeWidth={5}
              strokeDasharray="16 12"
              strokeLinecap="round"
              pathLength={100}
              strokeDashoffset={100 * (1 - routeProgress)}
            />
          </>
        )}

        {/* Origin & Destination City Pins (opposite vertical/horizontal offsets prevent label overlap) */}
        {projectedOrigin && (
          <g transform={`translate(${projectedOrigin[0]}, ${projectedOrigin[1]})`}>
            <circle r={pulseRadius} fill="none" stroke={primaryColor} strokeWidth={3} opacity={pulseOpacity} />
            <circle r={9} fill={primaryColor} stroke="#ffffff" strokeWidth={3} />
            {originCity && (
              <g transform="translate(-16, 32)">
                <rect x={-90} y={-14} width={180} height={26} rx={6} fill="rgba(2, 6, 23, 0.85)" stroke={primaryColor} strokeWidth={1.2} />
                <text
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill="#ffffff"
                  fontSize={14}
                  fontWeight={900}
                  fontFamily="system-ui, sans-serif"
                  letterSpacing="0.06em"
                >
                  {originCity.toUpperCase()}
                </text>
              </g>
            )}
          </g>
        )}

        {projectedDest && (
          <g transform={`translate(${projectedDest[0]}, ${projectedDest[1]})`}>
            <circle r={pulseRadius} fill="none" stroke="#ef4444" strokeWidth={3} opacity={pulseOpacity} />
            <circle r={9} fill="#ef4444" stroke="#ffffff" strokeWidth={3} />
            {destCity && (
              <g transform="translate(26, -32)">
                <rect x={-90} y={-14} width={180} height={26} rx={6} fill="rgba(2, 6, 23, 0.88)" stroke="#ef4444" strokeWidth={1.2} />
                <text
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill="#fef08a"
                  fontSize={14}
                  fontWeight={900}
                  fontFamily="system-ui, sans-serif"
                  letterSpacing="0.06em"
                >
                  {destCity.toUpperCase()}
                </text>
              </g>
            )}
          </g>
        )}
      </svg>

      {/* 3. Top & Bottom Gradient Scrims */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 540,
          background: "linear-gradient(180deg, rgba(2, 6, 23, 0.94) 0%, rgba(2, 6, 23, 0.7) 58%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 5,
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 520,
          background: "linear-gradient(0deg, rgba(2, 6, 23, 0.95) 0%, rgba(2, 6, 23, 0.45) 60%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 5,
        }}
      />

      {/* 4. Editorial Top Header Card (Respecting top=200px safe zone) */}
      <div
        style={{
          position: "absolute",
          top: 205,
          left: 60,
          right: 60,
          zIndex: 10,
          opacity: enterSpring,
          transform: `translateY(${(1 - enterSpring) * -20}px)`,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 18px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.9)",
            border: `1.5px solid ${primaryColor}`,
            marginBottom: 14,
          }}
        >
          <div
            style={{
              width: 9,
              height: 9,
              borderRadius: "50%",
              backgroundColor: "#ef4444",
              boxShadow: "0 0 10px #ef4444",
            }}
          />
          <span
            style={{
              fontFamily: "'Courier New', monospace",
              fontSize: 16,
              fontWeight: 900,
              color: "#ffffff",
              letterSpacing: "0.14em",
              textTransform: "uppercase",
            }}
          >
            {badgeText} • {regionLabel || locationName}
          </span>
        </div>

        <h1
          style={{
            fontFamily: "system-ui, -apple-system, sans-serif",
            fontSize: 50,
            fontWeight: 900,
            color: "#ffffff",
            margin: 0,
            lineHeight: 1.12,
            textTransform: "uppercase",
            textShadow: "0 4px 20px rgba(0, 0, 0, 0.9)",
          }}
        >
          {headline}
        </h1>

        {subHeadline && (
          <p
            style={{
              fontFamily: "system-ui, -apple-system, sans-serif",
              fontSize: 23,
              fontWeight: 600,
              color: "rgba(226, 232, 240, 0.94)",
              margin: "10px 0 0 0",
              lineHeight: 1.35,
              textShadow: "0 2px 12px rgba(0, 0, 0, 0.9)",
            }}
          >
            {subHeadline}
          </p>
        )}
      </div>

      {/* 5. Coordinates Telemetry & Source Strip (Safe above subtitles at bottom=435) */}
      <div
        style={{
          position: "absolute",
          bottom: 435,
          left: 60,
          right: 60,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          zIndex: 10,
          opacity: enterSpring,
        }}
      >
        <div
          style={{
            backgroundColor: "rgba(15, 23, 42, 0.88)",
            border: `1px solid ${secondaryColor}88`,
            borderRadius: 10,
            padding: "8px 14px",
            fontFamily: "'Courier New', monospace",
            fontSize: 14,
            fontWeight: 700,
            color: "#38bdf8",
          }}
        >
          {coordinatesText && coordinatesText !== "GEO INTEL RADAR" ? coordinatesText : matchedPreset.coordsLabel}
        </div>
        {creditText && (
          <div
            style={{
              backgroundColor: "rgba(2, 6, 23, 0.78)",
              border: "1px solid rgba(255, 255, 255, 0.14)",
              borderRadius: 8,
              padding: "6px 12px",
              fontFamily: "system-ui, sans-serif",
              fontSize: 12,
              fontWeight: 600,
              color: "rgba(255, 255, 255, 0.76)",
            }}
          >
            {creditText}
          </div>
        )}
      </div>
    </div>
  );
};
