import React, { useEffect, useLayoutEffect, useMemo } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";

const CLAMP = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const FONT = "'Montserrat', 'Inter', system-ui, sans-serif";

export interface V24ThreeDSceneProps {
  mode: "three_d_globe" | "three_d_explainer";
  headline?: string;
  eyebrow?: string;
  metricValue?: string;
  metricLabel?: string;
  locationName?: string;
  regionLabel?: string;
  points?: { label: string; value: number }[];
  accent?: string;
  secondary?: string;
  durationFrames?: number;
}

const CameraRig: React.FC<{ progress: number; mode: "three_d_globe" | "three_d_explainer" }> = ({ progress, mode }) => {
  const { camera } = useThree();
  useLayoutEffect(() => {
    if (mode === "three_d_globe") {
      const ang = (progress - 0.5) * 0.42;
      camera.position.set(Math.sin(ang) * 0.85, 0.55 - progress * 0.2, 6.2 - progress * 0.85);
      camera.lookAt(0, 0.08, 0);
    } else {
      const ang = (progress - 0.5) * 0.65;
      camera.position.set(Math.sin(ang) * 2.2, 1.85 - progress * 0.25, 6.0 - progress * 0.6);
      camera.lookAt(0, 0.35, 0);
    }
    camera.updateProjectionMatrix();
  }, [camera, progress, mode]);
  return null;
};

const StarDust: React.FC<{ progress: number; accent: string }> = ({ progress, accent }) => {
  const geo = useMemo(() => {
    const count = 220;
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const s1 = Math.sin(i * 12.9898 + 1.1) * 43758.5453;
      const s2 = Math.sin(i * 78.233 + 2.7) * 28471.1327;
      const s3 = Math.sin(i * 39.425 + 4.3) * 19532.8741;
      pos[i * 3] = (s1 - Math.floor(s1) - 0.5) * 11;
      pos[i * 3 + 1] = (s2 - Math.floor(s2) - 0.5) * 14;
      pos[i * 3 + 2] = (s3 - Math.floor(s3) - 0.5) * 6 - 2;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return g;
  }, []);

  useEffect(() => () => geo.dispose(), [geo]);

  return (
    <points geometry={geo} rotation={[0, progress * 0.16, 0]}>
      <pointsMaterial size={0.055} color={accent} transparent opacity={0.68} sizeAttenuation />
    </points>
  );
};

function latLonToVec3(latDeg: number, lonDeg: number, r: number): THREE.Vector3 {
  const phi = ((90 - latDeg) * Math.PI) / 180;
  const theta = ((lonDeg + 180) * Math.PI) / 180;
  return new THREE.Vector3(
    -r * Math.sin(phi) * Math.cos(theta),
    r * Math.cos(phi),
    r * Math.sin(phi) * Math.sin(theta)
  );
}

const Globe3DMesh: React.FC<{ frame: number; fps: number; progress: number; accent: string; secondary: string }> = ({
  frame,
  fps,
  progress,
  accent,
  secondary,
}) => {
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 110 } });
  const scale = interpolate(enter, [0, 1], [0.72, 1.0], CLAMP);
  const rotY = -1.65 + progress * 0.95; // Starts facing India / Asia-Pacific!
  const pulse = 1 + 0.25 * Math.sin(frame * 0.22);

  // 3D Glowing Energy Arc connecting India (New Delhi) -> Indo-Pacific (Tokyo) -> Global Hub
  const { arcGeo1, arcGeo2, pins } = useMemo(() => {
    const pIndia = latLonToVec3(28.6, 77.2, 1.62);
    const pTokyo = latLonToVec3(35.6, 139.7, 1.62);
    const pSing = latLonToVec3(1.3, 103.8, 1.62);
    const mid1 = pIndia.clone().add(pTokyo).multiplyScalar(0.5).normalize().multiplyScalar(2.25);
    const mid2 = pIndia.clone().add(pSing).multiplyScalar(0.5).normalize().multiplyScalar(2.08);
    const c1 = new THREE.QuadraticBezierCurve3(pIndia, mid1, pTokyo);
    const c2 = new THREE.QuadraticBezierCurve3(pIndia, mid2, pSing);
    return {
      arcGeo1: new THREE.TubeGeometry(c1, 44, 0.028, 8, false),
      arcGeo2: new THREE.TubeGeometry(c2, 36, 0.022, 8, false),
      pins: [
        { pos: pIndia, color: "#FACC15", size: 0.11 },
        { pos: pTokyo, color: "#38BDF8", size: 0.085 },
        { pos: pSing, color: "#22C55E", size: 0.075 },
      ],
    };
  }, []);

  useEffect(() => {
    return () => {
      arcGeo1.dispose();
      arcGeo2.dispose();
    };
  }, [arcGeo1, arcGeo2]);

  return (
    <group position={[0, 0.12, 0]} scale={[scale, scale, scale]}>
      <group rotation={[0.26, rotY, -0.08]}>
        {/* Deep Illuminated Earth Core */}
        <mesh>
          <sphereGeometry args={[1.56, 48, 48]} />
          <meshStandardMaterial color="#0A284F" emissive="#0B3B6B" emissiveIntensity={0.75} roughness={0.42} metalness={0.38} />
        </mesh>

        {/* Glowing Cyan Lat/Lon 3D Wireframe Cage */}
        <mesh>
          <sphereGeometry args={[1.59, 28, 20]} />
          <meshBasicMaterial color="#38BDF8" wireframe transparent opacity={0.42} />
        </mesh>

        {/* Atmospheric Fresnel Halo */}
        <mesh>
          <sphereGeometry args={[1.74, 36, 36]} />
          <meshBasicMaterial color="#0EA5E9" transparent opacity={0.13} side={THREE.BackSide} />
        </mesh>

        {/* 3D Glowing Energy Arcs */}
        <mesh geometry={arcGeo1}>
          <meshBasicMaterial color={accent} />
        </mesh>
        <mesh geometry={arcGeo2}>
          <meshBasicMaterial color={secondary} />
        </mesh>

        {/* 3D Pulsing City/Nation Beacons */}
        {pins.map((pin, idx) => (
          <group key={idx} position={[pin.pos.x, pin.pos.y, pin.pos.z]}>
            <mesh scale={[pulse, pulse, pulse]}>
              <sphereGeometry args={[pin.size, 18, 18]} />
              <meshBasicMaterial color={pin.color} />
            </mesh>
            <mesh scale={[pulse * 1.65, pulse * 1.65, pulse * 1.65]}>
              <sphereGeometry args={[pin.size, 16, 16]} />
              <meshBasicMaterial color={pin.color} transparent opacity={0.28} />
            </mesh>
          </group>
        ))}
      </group>

      {/* Tilted Rotating 3D Orbital Rings */}
      <mesh rotation={[Math.PI * 0.42, progress * 0.9, 0.35]}>
        <torusGeometry args={[2.18, 0.026, 16, 110]} />
        <meshBasicMaterial color={accent} transparent opacity={0.85} />
      </mesh>
      <mesh rotation={[Math.PI * 0.56, -progress * 0.7, -0.42]}>
        <torusGeometry args={[2.46, 0.018, 16, 110]} />
        <meshBasicMaterial color="#38BDF8" transparent opacity={0.55} />
      </mesh>
    </group>
  );
};

const Explainer3DPillars: React.FC<{
  frame: number;
  fps: number;
  progress: number;
  accent: string;
  secondary: string;
  points?: { label: string; value: number }[];
}> = ({ frame, fps, progress, accent, secondary, points }) => {
  const safePts =
    Array.isArray(points) && points.length >= 2
      ? points.slice(0, 4)
      : [
          { label: "TIER 1", value: 45 },
          { label: "TIER 2", value: 78 },
          { label: "PEAK", value: 100 },
        ];
  const maxVal = Math.max(...safePts.map((p) => Math.abs(Number(p.value) || 1)), 1);
  const colors = ["#38BDF8", accent, secondary, "#22C55E"];

  return (
    <group position={[0, -0.45, 0]} rotation={[0, (progress - 0.5) * 0.38, 0]}>
      {/* 3D Tactical Floor Grid */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[9, 9, 18, 18]} />
        <meshBasicMaterial color="#38BDF8" wireframe transparent opacity={0.22} />
      </mesh>

      {/* Orbiting Holographic Ring */}
      <mesh rotation={[Math.PI / 2, 0, progress * 1.4]} position={[0, 1.3, 0]}>
        <torusGeometry args={[2.35, 0.022, 16, 96]} />
        <meshBasicMaterial color={accent} transparent opacity={0.68} />
      </mesh>

      {/* 3D Extruded Rising Monolith Bars */}
      {safePts.map((pt, i) => {
        const rise = spring({ frame: Math.max(0, frame - i * 6), fps, config: { damping: 14, stiffness: 115 } });
        const targetH = Math.max(0.55, (Math.abs(Number(pt.value) || 1) / maxVal) * 2.75);
        const h = Math.max(0.08, targetH * rise);
        const x = (i - (safePts.length - 1) / 2) * 1.12;
        const col = colors[i % colors.length];
        return (
          <group key={i} position={[x, h / 2, 0]}>
            <mesh>
              <boxGeometry args={[0.68, h, 0.68]} />
              <meshStandardMaterial color={col} emissive={col} emissiveIntensity={0.42} metalness={0.5} roughness={0.28} />
            </mesh>
            <mesh position={[0, h / 2 + 0.04, 0]}>
              <boxGeometry args={[0.74, 0.07, 0.74]} />
              <meshBasicMaterial color="#FFFFFF" />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

export const V24ThreeDScene: React.FC<V24ThreeDSceneProps> = ({
  mode = "three_d_globe",
  headline = "GLOBAL POWER DYNAMICS",
  eyebrow = "3D STRATEGIC MODEL",
  metricValue = "",
  metricLabel = "",
  locationName = "NEW DELHI",
  regionLabel = "INDO-PACIFIC",
  points,
  accent = "#FACC15",
  secondary = "#38BDF8",
  durationFrames = 120,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress = Math.min(1, frame / Math.max(1, durationFrames - 1));
  const hudEnter = spring({ frame, fps, config: { damping: 16, stiffness: 130 } });

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 42%, #0F2544 0%, #071326 54%, #030712 100%)",
        fontFamily: FONT,
        overflow: "hidden",
      }}
    >
      {/* Real Three.js WebGL 3D Canvas */}
      <ThreeCanvas width={1080} height={1920} style={{ position: "absolute", inset: 0 }} camera={{ fov: 40, position: [0, 0.4, 6.2] }}>
        <CameraRig progress={progress} mode={mode} />
        <ambientLight intensity={0.85} color="#DBEAFE" />
        <directionalLight position={[4, 6, 5]} intensity={1.6} color="#FFFFFF" />
        <pointLight position={[-4, 2, 3]} intensity={1.4} color={accent} />
        <pointLight position={[3, -2, 4]} intensity={1.2} color={secondary} />
        <StarDust progress={progress} accent={accent} />
        {mode === "three_d_globe" ? (
          <Globe3DMesh frame={frame} fps={fps} progress={progress} accent={accent} secondary={secondary} />
        ) : (
          <Explainer3DPillars frame={frame} fps={fps} progress={progress} accent={accent} secondary={secondary} points={points} />
        )}
      </ThreeCanvas>

      {/* Top Broadcast HUD */}
      <div
        style={{
          position: "absolute",
          top: 175,
          left: 56,
          right: 56,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
          zIndex: 10,
          transform: `translateY(${interpolate(hudEnter, [0, 1], [-24, 0], CLAMP)}px)`,
          opacity: hudEnter,
        }}
      >
        <div
          style={{
            padding: "8px 22px",
            borderRadius: 999,
            background: "rgba(56, 189, 248, 0.16)",
            border: `1.5px solid ${secondary}`,
            color: "#BAE6FD",
            fontSize: 20,
            fontWeight: 900,
            letterSpacing: "0.14em",
            textTransform: "uppercase",
          }}
        >
          {eyebrow || (mode === "three_d_globe" ? "3D GLOBAL TELEMETRY" : "3D POWER MODEL")}
        </div>
        <div
          style={{
            fontSize: 48,
            fontWeight: 900,
            color: "#FFFFFF",
            textAlign: "center",
            lineHeight: 1.12,
            textTransform: "uppercase",
            textShadow: "0 8px 30px rgba(0,0,0,0.8)",
          }}
        >
          {headline}
        </div>
      </div>

      {/* Lower-Mid Telemetry Strip (Safely above captions!) */}
      <div
        style={{
          position: "absolute",
          bottom: 490,
          left: 58,
          right: 58,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "20px 28px",
          borderRadius: 22,
          background: "rgba(6, 14, 28, 0.84)",
          border: `2px solid ${accent}88`,
          boxShadow: "0 18px 48px rgba(0,0,0,0.65)",
          zIndex: 10,
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <div style={{ fontSize: 18, fontWeight: 800, color: "#94A3B8", letterSpacing: "0.1em", textTransform: "uppercase" }}>
            {mode === "three_d_globe" ? "ACTIVE 3D CORRIDOR" : (metricLabel || "KEY METRIC").toUpperCase()}
          </div>
          <div style={{ fontSize: 30, fontWeight: 900, color: "#FFFFFF", textTransform: "uppercase" }}>
            {mode === "three_d_globe" ? `${locationName} → ${regionLabel}` : (metricLabel || headline).slice(0, 26)}
          </div>
        </div>
        {metricValue ? (
          <div
            style={{
              padding: "12px 24px",
              borderRadius: 14,
              background: accent,
              color: "#09090B",
              fontSize: 34,
              fontWeight: 900,
              whiteSpace: "nowrap",
            }}
          >
            {metricValue}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
