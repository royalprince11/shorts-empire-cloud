import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

export type R3FSceneKind =
  | "space_cosmos"
  | "silicon_chip"
  | "cyber_network"
  | "data_towers"
  | "maritime_radar"
  | "atomic_core";

export function pickR3FSceneKind(hintText: string, templateHint?: string): R3FSceneKind {
  const blob = `${templateHint || ""} ${hintText || ""}`.toLowerCase();
  if (/(star|supernova|meteor|galaxy|jwst|hubble|space|planet|orbit|cosmos|black hole|asteroid|moon|mars|sun|universe|nebula|solar)/.test(blob)) {
    return "space_cosmos";
  }
  if (/(chip|silicon|cpu|gpu|firmware|code|display|tv|apple|iphone|android|processor|circuit|hardware|ai|algorithm|kernel|webkit|battery)/.test(blob)) {
    return "silicon_chip";
  }
  if (/(ship|tanker|ocean|sea|strait|hormuz|naval|mine|submarine|maritime|radar|port|canal|water|wave)/.test(blob)) {
    return "maritime_radar";
  }
  if (/(market|stock|billion|million|economy|oil|price|inflation|bank|revenue|profit|gdp|drop|growth|sales|chart|trade|tariff)/.test(blob)) {
    return "data_towers";
  }
  if (/(server|cloud|network|datacenter|internet|cyber|hack|satellite|global|link|protocol|node|virus)/.test(blob)) {
    return "cyber_network";
  }
  return "atomic_core";
}

// Module-level cache prevents re-downloading/re-parsing the same GLB across frames!
const GLTF_SCENE_CACHE = new Map<string, THREE.Group>();

interface ExplodePart {
  obj: THREE.Object3D;
  basePos: THREE.Vector3;
  dir: THREE.Vector3;
}

const CameraRig: React.FC<{ t: number; hasGlb: boolean; sceneKind: R3FSceneKind }> = ({ t, hasGlb, sceneKind }) => {
  const { camera } = useThree();
  useLayoutEffect(() => {
    const angle = 0.28 + t * 0.30;
    const radius = hasGlb ? Math.max(4.8, 6.9 - t * 0.28) : Math.max(5.6, 8.2 - t * 0.32);
    const camY = hasGlb
      ? 0.95 + Math.sin(t * 0.65) * 0.38
      : sceneKind === "data_towers"
        ? 2.8 + Math.sin(t * 0.45) * 0.35
        : 1.15 + Math.sin(t * 0.55) * 0.45;
    camera.position.set(Math.sin(angle) * radius, camY, Math.cos(angle) * radius);
    camera.lookAt(0, 0.05, 0);
  }, [camera, t, hasGlb, sceneKind]);
  return null;
};

const Starfield: React.FC<{ t: number; color: string; count?: number }> = ({ t, color, count = 140 }) => {
  const starGeo = useMemo(() => {
    const arr = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / count);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const r = 7.8 + (i % 7) * 1.1;
      arr[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      arr[i * 3 + 1] = r * Math.cos(phi);
      arr[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(arr, 3));
    return g;
  }, [count]);

  return (
    <points geometry={starGeo} rotation={[t * 0.03, t * 0.07, 0]}>
      <pointsMaterial size={0.09} color={color} transparent opacity={0.85} sizeAttenuation />
    </points>
  );
};

const RealGLBAsset: React.FC<{
  glbUrl: string;
  t: number;
  accent: string;
  secondary: string;
  onFailed: () => void;
}> = ({ glbUrl, t, accent, secondary, onFailed }) => {
  const onFailedRef = useRef(onFailed);
  onFailedRef.current = onFailed;

  const [bundle, setBundle] = useState<{ root: THREE.Group; parts: ExplodePart[] } | null>(() => {
    const cached = GLTF_SCENE_CACHE.get(glbUrl);
    if (!cached) return null;
    const cloned = cached.clone(true);
    const parts: ExplodePart[] = [];
    cloned.traverse((child) => {
      if ((child as THREE.Mesh).isMesh && child.parent) {
        const bp = child.position.clone();
        const dir = bp.length() > 0.01 ? bp.clone().normalize() : new THREE.Vector3(0, 1, 0);
        parts.push({ obj: child, basePos: bp, dir });
      }
    });
    return { root: cloned, parts };
  });

  useEffect(() => {
    if (bundle) return;
    let active = true;
    const handle = delayRender(`Loading 3D GLB: ${glbUrl}`, { timeoutInMilliseconds: 25000 });
    const loader = new GLTFLoader();
    loader.load(
      staticFile(glbUrl),
      (gltf) => {
        if (!active) {
          continueRender(handle);
          return;
        }
        try {
          const base = gltf.scene.clone(true);
          const box = new THREE.Box3().setFromObject(base);
          const size = new THREE.Vector3();
          const center = new THREE.Vector3();
          box.getSize(size);
          box.getCenter(center);
          const maxDim = Math.max(size.x, size.y, size.z, 0.001);
          const normScale = 3.85 / maxDim;
          base.scale.setScalar(normScale);
          base.position.set(-center.x * normScale, -center.y * normScale, -center.z * normScale);
          GLTF_SCENE_CACHE.set(glbUrl, base);

          const cloned = base.clone(true);
          const parts: ExplodePart[] = [];
          cloned.traverse((child) => {
            if ((child as THREE.Mesh).isMesh && child.parent) {
              const bp = child.position.clone();
              const dir = bp.length() > 0.01 ? bp.clone().normalize() : new THREE.Vector3(0, 1, 0);
              parts.push({ obj: child, basePos: bp, dir });
            }
          });
          setBundle({ root: cloned, parts });
        } catch {
          onFailedRef.current();
        }
        continueRender(handle);
      },
      undefined,
      () => {
        if (active) onFailedRef.current();
        continueRender(handle);
      }
    );
    return () => {
      active = false;
    };
  }, [glbUrl, bundle]);

  // Professor-of-How Signature Exploded-Cutaway Animation (smoothly separates sub-meshes mid-beat!)
  useLayoutEffect(() => {
    if (!bundle || bundle.parts.length < 2) return;
    const explodeFactor = Math.max(0, Math.sin(Math.min(1, t / 3.8) * Math.PI)) * 0.22;
    for (const p of bundle.parts) {
      p.obj.position.set(
        p.basePos.x + p.dir.x * explodeFactor,
        p.basePos.y + p.dir.y * explodeFactor,
        p.basePos.z + p.dir.z * explodeFactor
      );
    }
  }, [bundle, t]);

  if (!bundle) return null;
  const entryScale = Math.min(1, 0.86 + t * 0.35);
  const scanY = Math.sin(t * 2.1) * 1.65;

  return (
    <group>
      {/* Holographic Pedestal & Laser Cutaway Scan Ring */}
      <mesh position={[0, -2.15, 0]} rotation={[Math.PI / 2, 0, t * 0.4]}>
        <torusGeometry args={[2.35, 0.025, 12, 72]} />
        <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.4} transparent opacity={0.65} />
      </mesh>
      <mesh position={[0, scanY, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[2.15, 0.018, 12, 72]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={2.0} transparent opacity={0.55} />
      </mesh>
      <gridHelper args={[12, 18, accent, "#11223B"]} position={[0, -2.2, 0]} />
      <group
        scale={entryScale}
        position={[0, Math.sin(t * 1.7) * 0.12, 0]}
        rotation={[0.08, t * 0.36, 0]}
      >
        <primitive object={bundle.root} />
      </group>
    </group>
  );
};

const ProceduralFallbackWorld: React.FC<{ sceneKind: R3FSceneKind; t: number; accent: string; secondary: string }> = ({
  sceneKind,
  t,
  accent,
  secondary,
}) => {
  if (sceneKind === "space_cosmos") {
    const shockScale = 1 + (t % 3.5) * 0.85;
    return (
      <group>
        <mesh rotation={[t * 0.2, t * 0.45, 0]} scale={1 + Math.sin(t * 3.2) * 0.06}>
          <icosahedronGeometry args={[1.35, 3]} />
          <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.45} roughness={0.25} metalness={0.35} />
        </mesh>
        <mesh rotation={[Math.PI / 2.2, 0.25, t * 0.35]} scale={[shockScale, shockScale, 1]}>
          <torusGeometry args={[1.9, 0.045, 16, 72]} />
          <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={1.5} transparent opacity={Math.max(0.08, 0.85 - (t % 3.5) * 0.24)} />
        </mesh>
        {[2.4, 3.3, 4.1].map((rad, idx) => {
          const ang = t * (0.75 - idx * 0.16) + idx * 2.1;
          return (
            <group key={idx} rotation={[0.45 + idx * 0.22, idx * 0.4, 0]}>
              <mesh rotation={[Math.PI / 2, 0, 0]}>
                <torusGeometry args={[rad, 0.018, 12, 80]} />
                <meshStandardMaterial color={idx === 1 ? secondary : accent} emissive={idx === 1 ? secondary : accent} emissiveIntensity={0.7} transparent opacity={0.55} />
              </mesh>
              <mesh position={[Math.cos(ang) * rad, 0, Math.sin(ang) * rad]}>
                <sphereGeometry args={[0.18 + idx * 0.06, 20, 20]} />
                <meshStandardMaterial color="#F8FAFC" emissive={idx === 1 ? secondary : accent} emissiveIntensity={1.1} metalness={0.6} roughness={0.2} />
              </mesh>
            </group>
          );
        })}
      </group>
    );
  }
  return (
    <group>
      <mesh scale={1 + Math.sin(t * 3.2) * 0.07} rotation={[t * 0.25, t * 0.4, 0]}>
        <dodecahedronGeometry args={[1.15, 1]} />
        <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.25} metalness={0.65} roughness={0.2} />
      </mesh>
      {[0, 1, 2].map((i) => (
        <group key={i} rotation={[i * 1.05 + t * (0.55 + i * 0.18), i * 0.8 + t * 0.4, i * 0.45]}>
          <mesh>
            <torusGeometry args={[2.1 + i * 0.55, 0.04, 16, 72]} />
            <meshStandardMaterial color={i === 1 ? secondary : accent} emissive={i === 1 ? secondary : accent} emissiveIntensity={1.15} />
          </mesh>
          <mesh position={[2.1 + i * 0.55, 0, 0]}>
            <sphereGeometry args={[0.17, 16, 16]} />
            <meshStandardMaterial color="#FFFFFF" emissive={secondary} emissiveIntensity={1.7} />
          </mesh>
        </group>
      ))}
    </group>
  );
};

export const R3F3DStage: React.FC<{
  glbUrl?: string;
  sceneKind: R3FSceneKind;
  accent: string;
  secondary?: string;
  bgDeep: string;
  eyebrow?: string;
  title?: string;
  isHook?: boolean;
  durationFrames: number;
}> = ({ glbUrl, sceneKind, accent, secondary = "#FACC15", bgDeep, eyebrow, title, isHook = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [glbFailed, setGlbFailed] = useState(false);
  const t = frame / Math.max(1, fps);
  const useGlb = Boolean(glbUrl && glbUrl.trim() && !glbFailed);

  const cutFlash = interpolate(frame, [0, 2, 5], [0.2, 0.06, 0], { extrapolateRight: "clamp" });
  const titleOp = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: bgDeep || "#050A14", overflow: "hidden" }}>
      <ThreeCanvas
        width={1080}
        height={1920}
        camera={{ fov: 45, position: [0, 1.1, 7.2], near: 0.1, far: 120 }}
        gl={{ antialias: true, alpha: false }}
      >
        <color attach="background" args={[bgDeep || "#050A14"]} />
        <hemisphereLight args={["#DCEEFF", "#0B1324", 1.15]} />
        <directionalLight position={[6, 9, 7]} intensity={2.4} color="#FFFFFF" />
        <directionalLight position={[-6, 4, -5]} intensity={1.35} color={accent} />
        <pointLight position={[4, -2, 5]} intensity={1.8} color={secondary} />

        <CameraRig t={t} hasGlb={useGlb} sceneKind={sceneKind} />
        <Starfield t={t} color={accent} count={140} />

        {useGlb && glbUrl ? (
          <RealGLBAsset glbUrl={glbUrl} t={t} accent={accent} secondary={secondary} onFailed={() => setGlbFailed(true)} />
        ) : (
          <ProceduralFallbackWorld sceneKind={sceneKind} t={t} accent={accent} secondary={secondary} />
        )}
      </ThreeCanvas>

      {(eyebrow || title) ? (
        <div
          style={{
            position: "absolute",
            top: isHook ? 236 : 102,
            left: 56,
            right: 56,
            opacity: titleOp,
            pointerEvents: "none",
          }}
        >
          {eyebrow ? (
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 10,
                padding: "7px 16px",
                borderRadius: 999,
                background: "rgba(5, 10, 20, 0.88)",
                border: `1.5px solid ${accent}`,
                color: accent,
                fontSize: 19,
                fontWeight: 800,
                letterSpacing: 2,
                textTransform: "uppercase",
                marginBottom: 12,
              }}
            >
              {eyebrow}
            </div>
          ) : null}
          {title ? (
            <div
              style={{
                color: "#F8FAFC",
                fontSize: 48,
                fontWeight: 900,
                lineHeight: 1.08,
                textTransform: "uppercase",
                textShadow: "0 6px 24px rgba(0,0,0,0.88)",
              }}
            >
              {title}
            </div>
          ) : null}
        </div>
      ) : null}

      {cutFlash > 0.01 ? (
        <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: cutFlash, pointerEvents: "none" }} />
      ) : null}
    </AbsoluteFill>
  );
};