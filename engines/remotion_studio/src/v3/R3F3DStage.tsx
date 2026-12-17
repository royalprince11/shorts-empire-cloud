import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

export type R3FSceneKind =
  | "space_telescope_3d"
  | "cosmos_deepfield_3d"
  | "hardware_cutaway_3d"
  | "bio_helix_3d"
  | "economy_towers_3d"
  | "orbital_globe_3d";

const VALID_KINDS: R3FSceneKind[] = [
  "space_telescope_3d",
  "cosmos_deepfield_3d",
  "hardware_cutaway_3d",
  "bio_helix_3d",
  "economy_towers_3d",
  "orbital_globe_3d",
];

export function pickR3FSceneKind(hintText: string, templateHint?: string, variantIndex: number = 0): R3FSceneKind {
  const explicit = (templateHint || "").trim() as R3FSceneKind;
  if (VALID_KINDS.includes(explicit)) {
    return explicit;
  }
  const blob = `${templateHint || ""} ${hintText || ""}`.toLowerCase();
  if (/(telescope|roman|hubble|jwst|webb|sensor|optics|mirror|mosaic|array|lens)/.test(blob)) {
    return variantIndex % 2 === 0 ? "space_telescope_3d" : "cosmos_deepfield_3d";
  }
  if (/(star|supernova|meteor|galaxy|space|planet|cosmos|black hole|nebula|universe|milky)/.test(blob)) {
    return variantIndex % 2 === 0 ? "cosmos_deepfield_3d" : "space_telescope_3d";
  }
  if (/(chip|silicon|cpu|gpu|firmware|code|display|tv|apple|iphone|android|processor|circuit|hardware|ai|robot|battery)/.test(blob)) {
    return variantIndex % 2 === 0 ? "hardware_cutaway_3d" : "orbital_globe_3d";
  }
  if (/(dna|cell|body|brain|heart|virus|health|biology|medicine|human|gene|ocean|marine)/.test(blob)) {
    return "bio_helix_3d";
  }
  if (/(market|stock|billion|million|economy|oil|price|inflation|bank|revenue|profit|gdp|trade|money)/.test(blob)) {
    return "economy_towers_3d";
  }
  return VALID_KINDS[Math.abs(variantIndex) % VALID_KINDS.length];
}

const GLTF_SCENE_CACHE = new Map<string, THREE.Group>();

interface ExplodePart {
  obj: THREE.Object3D;
  basePos: THREE.Vector3;
  dir: THREE.Vector3;
}

const CameraRig: React.FC<{ t: number; hasGlb: boolean; sceneKind: R3FSceneKind }> = ({ t, hasGlb, sceneKind }) => {
  const { camera } = useThree();
  useLayoutEffect(() => {
    if (sceneKind === "cosmos_deepfield_3d" && !hasGlb) {
      const z = Math.max(2.6, 9.2 - t * 1.1);
      const x = Math.sin(t * 0.42) * 1.8;
      const y = 1.6 + Math.cos(t * 0.35) * 0.65;
      camera.position.set(x, y, z);
      camera.lookAt(0, 0, -1.5);
      return;
    }
    const angle = 0.32 + t * 0.28;
    const radius = hasGlb
      ? Math.max(4.8, 6.8 - t * 0.26)
      : sceneKind === "economy_towers_3d"
        ? Math.max(6.2, 8.6 - t * 0.3)
        : Math.max(5.4, 7.6 - t * 0.28);
    const camY =
      sceneKind === "economy_towers_3d"
        ? 3.1 + Math.sin(t * 0.45) * 0.35
        : sceneKind === "space_telescope_3d"
          ? 1.55 + Math.sin(t * 0.5) * 0.45
          : 1.2 + Math.sin(t * 0.55) * 0.4;
    camera.position.set(Math.sin(angle) * radius, camY, Math.cos(angle) * radius);
    camera.lookAt(0, 0.05, 0);
  }, [camera, t, hasGlb, sceneKind]);
  return null;
};

const AmbientParticles: React.FC<{ t: number; accent: string; secondary: string; count?: number }> = ({
  t,
  accent,
  secondary,
  count = 260,
}) => {
  const geo = useMemo(() => {
    const pos = new Float32Array(count * 3);
    const col = new Float32Array(count * 3);
    const c1 = new THREE.Color(accent);
    const c2 = new THREE.Color(secondary);
    const cw = new THREE.Color("#F8FAFC");
    for (let i = 0; i < count; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / count);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const r = 7.2 + (i % 9) * 1.15;
      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.cos(phi);
      pos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
      const pick = i % 3 === 0 ? c1 : i % 3 === 1 ? c2 : cw;
      col[i * 3] = pick.r;
      col[i * 3 + 1] = pick.g;
      col[i * 3 + 2] = pick.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.BufferAttribute(col, 3));
    return g;
  }, [count, accent, secondary]);

  return (
    <points geometry={geo} rotation={[t * 0.025, t * 0.06, 0]}>
      <pointsMaterial size={0.095} vertexColors transparent opacity={0.9} sizeAttenuation />
    </points>
  );
};

// 1. MULTI-PART 3D SPACE TELESCOPE CUTAWAY (Gold Sunshield + Mirror Dish + Solar Wings + Sliding 18-Sensor Focal Array!)
const SpaceTelescopeWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  const explode = Math.max(0, Math.sin(Math.min(1, t / 3.8) * Math.PI)) * 1.15;
  const scanZ = Math.sin(t * 2.4) * 1.8;
  return (
    <group rotation={[0.18, -0.4 + t * 0.22, 0.06]}>
      {/* Main Thermal Barrel (Gold Foil + Dark Titanium Ribs) */}
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, 0, 0.35]}>
        <cylinderGeometry args={[0.92, 0.96, 2.3, 28, 1, true]} />
        <meshStandardMaterial color="#1E293B" metalness={0.85} roughness={0.28} side={THREE.DoubleSide} />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, 0, -0.95 - explode * 0.35]}>
        <cylinderGeometry args={[1.04, 0.94, 0.7, 24]} />
        <meshStandardMaterial color={accent} metalness={0.9} roughness={0.22} />
      </mesh>
      {/* Primary Reflective Mirror Dish */}
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, 0, -0.45]}>
        <cylinderGeometry args={[0.84, 0.72, 0.14, 32]} />
        <meshStandardMaterial color="#E2E8F0" emissive={accent} emissiveIntensity={0.35} metalness={0.95} roughness={0.1} />
      </mesh>
      {/* Secondary Mirror Tripod + Focal Receiver */}
      {[0, 1, 2].map((i) => {
        const a = (i * Math.PI * 2) / 3;
        return (
          <mesh key={i} position={[Math.cos(a) * 0.46, Math.sin(a) * 0.46, 1.55]} rotation={[0.35 * Math.sin(a), -0.35 * Math.cos(a), 0]}>
            <cylinderGeometry args={[0.03, 0.03, 1.25, 8]} />
            <meshStandardMaterial color="#94A3B8" metalness={0.9} roughness={0.25} />
          </mesh>
        );
      })}
      <mesh position={[0, 0, 2.05 + explode * 0.4]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.28, 0.34, 0.18, 24]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={1.2} metalness={0.8} roughness={0.2} />
      </mesh>
      {/* Dual Articulated Solar Panel Wings */}
      {[-1, 1].map((side) => (
        <group key={side} position={[side * (2.1 + explode * 0.25), 0.15, -0.1]} rotation={[0.35, 0, 0]}>
          <mesh>
            <boxGeometry args={[2.1, 0.06, 0.95]} />
            <meshStandardMaterial color="#0F2544" emissive={accent} emissiveIntensity={0.25} metalness={0.85} roughness={0.2} />
          </mesh>
          <mesh>
            <boxGeometry args={[2.14, 0.08, 0.99]} />
            <meshStandardMaterial color={accent} wireframe />
          </mesh>
        </group>
      ))}
      {/* Professor-of-How Exploded 18-Sensor Focal Plane Array Sliding Out Rear */}
      <group position={[0, 0, -1.75 - explode * 0.95]}>
        <mesh>
          <boxGeometry args={[1.65, 1.15, 0.12]} />
          <meshStandardMaterial color="#0A1224" metalness={0.8} roughness={0.3} />
        </mesh>
        {[-0.55, -0.27, 0, 0.27, 0.55].map((x, ix) =>
          [-0.32, 0, 0.32].map((y, iy) => {
            const lit = Math.sin(t * 5 + ix * 0.9 + iy * 1.4) > -0.1;
            return (
              <mesh key={`${ix}-${iy}`} position={[x, y, 0.09]}>
                <boxGeometry args={[0.22, 0.24, 0.05]} />
                <meshStandardMaterial
                  color={lit ? accent : secondary}
                  emissive={lit ? accent : secondary}
                  emissiveIntensity={lit ? 1.7 : 0.7}
                  metalness={0.5}
                  roughness={0.2}
                />
              </mesh>
            );
          })
        )}
      </group>
      {/* Incoming Light Rays + Laser Scan Ring */}
      <mesh position={[0, 0, scanZ]}>
        <torusGeometry args={[1.38, 0.025, 12, 64]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={2.0} transparent opacity={0.75} />
      </mesh>
    </group>
  );
};

// 2. VOLUMETRIC 3D DEEP-FIELD SPIRAL GALAXY & EXOPLANET FLY-THROUGH
const CosmosDeepFieldWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  const galaxyGeo = useMemo(() => {
    const count = 1800;
    const pos = new Float32Array(count * 3);
    const col = new Float32Array(count * 3);
    const cCore = new THREE.Color("#FFFBEB");
    const cAcc = new THREE.Color(accent);
    const cSec = new THREE.Color(secondary);
    for (let i = 0; i < count; i++) {
      const arm = i % 4;
      const frac = i / count;
      const radius = 0.25 + Math.pow(frac, 0.72) * 5.6;
      const spin = radius * 1.15 + (arm * Math.PI) / 2;
      const scatter = ((i * 73) % 100 - 50) * 0.011 * (0.4 + frac);
      pos[i * 3] = Math.cos(spin) * radius + scatter;
      pos[i * 3 + 1] = (((i * 37) % 100 - 50) * 0.008) * (1.2 - frac * 0.7);
      pos[i * 3 + 2] = Math.sin(spin) * radius - scatter;
      const mixed = frac < 0.22 ? cCore : frac < 0.65 ? cAcc : cSec;
      col[i * 3] = mixed.r;
      col[i * 3 + 1] = mixed.g;
      col[i * 3 + 2] = mixed.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.BufferAttribute(col, 3));
    return g;
  }, [accent, secondary]);

  const planetAng = t * 0.65;
  return (
    <group rotation={[0.42, t * 0.16, 0.12]}>
      <points geometry={galaxyGeo}>
        <pointsMaterial size={0.085} vertexColors transparent opacity={0.95} sizeAttenuation />
      </points>
      {/* Glowing Galactic Core */}
      <mesh scale={1 + Math.sin(t * 3.0) * 0.08}>
        <sphereGeometry args={[0.58, 28, 28]} />
        <meshStandardMaterial color="#FFFBEB" emissive={accent} emissiveIntensity={2.2} roughness={0.2} />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[1.45, 0.04, 16, 80]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={1.6} transparent opacity={0.7} />
      </mesh>
      {/* Orbiting Exoplanet + Ring */}
      <group position={[Math.cos(planetAng) * 3.1, 0.35, Math.sin(planetAng) * 3.1]}>
        <mesh rotation={[0.2, t * 1.1, 0]}>
          <sphereGeometry args={[0.38, 24, 24]} />
          <meshStandardMaterial color={secondary} emissive={accent} emissiveIntensity={0.45} metalness={0.35} roughness={0.4} />
        </mesh>
        <mesh rotation={[Math.PI / 2.4, 0.3, 0]}>
          <torusGeometry args={[0.66, 0.03, 12, 48]} />
          <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.3} />
        </mesh>
      </group>
    </group>
  );
};

// 3. EXPLODED 3D SILICON CHIP / HARDWARE CUTAWAY
const HardwareCutawayWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  const lift = Math.max(0, Math.sin(Math.min(1, t / 3.8) * Math.PI)) * 0.85;
  return (
    <group rotation={[0.28, t * 0.25, 0]}>
      {/* Base PCB Substrate */}
      <mesh position={[0, -0.9 - lift * 0.4, 0]}>
        <boxGeometry args={[4.4, 0.24, 4.4]} />
        <meshStandardMaterial color="#0B1324" metalness={0.85} roughness={0.3} />
      </mesh>
      {/* Glowing Silicon Core Die */}
      <mesh position={[0, -0.15, 0]}>
        <boxGeometry args={[2.3, 0.38, 2.3]} />
        <meshStandardMaterial color="#111C33" emissive={accent} emissiveIntensity={0.9} metalness={0.9} roughness={0.18} />
      </mesh>
      {/* Exploded Floating Circuit Layer */}
      <mesh position={[0, 0.65 + lift * 0.6, 0]}>
        <boxGeometry args={[2.8, 0.1, 2.8]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={0.85} wireframe />
      </mesh>
      {/* Floating Heatsink Fins */}
      {[-1.2, -0.6, 0, 0.6, 1.2].map((x, idx) => (
        <mesh key={idx} position={[x, 1.35 + lift * 1.1, 0]}>
          <boxGeometry args={[0.14, 0.55, 2.5]} />
          <meshStandardMaterial color="#CBD5E1" emissive={accent} emissiveIntensity={0.25} metalness={0.92} roughness={0.2} />
        </mesh>
      ))}
      {/* Pulsing Metallic Interconnect Pins */}
      {[-1.7, -0.6, 0.6, 1.7].map((x, ix) =>
        [-1.7, 1.7].map((z, iz) => {
          const on = Math.sin(t * 5.2 + ix * 1.3 + iz * 2.1) > 0.1;
          return (
            <mesh key={`${ix}-${iz}`} position={[x, -0.58 - lift * 0.15, z]}>
              <boxGeometry args={[0.26, 0.36, 0.26]} />
              <meshStandardMaterial color={on ? secondary : accent} emissive={on ? secondary : accent} emissiveIntensity={on ? 1.8 : 0.4} metalness={0.85} roughness={0.2} />
            </mesh>
          );
        })
      )}
    </group>
  );
};

// 4. 3D ROTATING DNA DOUBLE HELIX / BIO ASSEMBLY
const BioHelixWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  const rungs = 16;
  return (
    <group rotation={[0.12, t * 0.55, 0.15]}>
      {Array.from({ length: rungs }).map((_, i) => {
        const y = (i - rungs / 2) * 0.36;
        const a = i * 0.45;
        const x1 = Math.cos(a) * 1.15;
        const z1 = Math.sin(a) * 1.15;
        return (
          <group key={i} position={[0, y, 0]}>
            <mesh position={[x1, 0, z1]}>
              <sphereGeometry args={[0.17, 16, 16]} />
              <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.2} roughness={0.25} />
            </mesh>
            <mesh position={[-x1, 0, -z1]}>
              <sphereGeometry args={[0.17, 16, 16]} />
              <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={1.2} roughness={0.25} />
            </mesh>
            <mesh rotation={[0, -a, Math.PI / 2]}>
              <cylinderGeometry args={[0.04, 0.04, 2.25, 8]} />
              <meshStandardMaterial color="#E2E8F0" emissive={i % 2 === 0 ? accent : secondary} emissiveIntensity={0.65} metalness={0.6} roughness={0.3} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

// 5. 3D FINANCIAL / DATA SKYLINE TOWERS
const EconomyTowersWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  const heights = [1.2, 1.9, 2.7, 3.6, 2.1, 2.9, 3.8, 4.5, 1.6, 2.4, 3.2, 4.1];
  const grow = Math.min(1, t / 1.4);
  return (
    <group position={[0, -1.7, 0]}>
      <gridHelper args={[10, 16, accent, "#1E293B"]} />
      {heights.map((maxH, idx) => {
        const col = idx % 4;
        const row = Math.floor(idx / 4);
        const h = Math.max(0.25, maxH * grow * (0.94 + Math.sin(t * 2.4 + idx) * 0.06));
        const isPeak = idx === 7 || idx === 11;
        const c = isPeak ? secondary : accent;
        return (
          <group key={idx} position={[(col - 1.5) * 1.25, 0, (row - 1) * 1.35]}>
            <mesh position={[0, h / 2, 0]}>
              <boxGeometry args={[0.78, h, 0.78]} />
              <meshStandardMaterial color={c} emissive={c} emissiveIntensity={isPeak ? 1.25 : 0.6} metalness={0.7} roughness={0.22} />
            </mesh>
            <mesh position={[0, h + 0.06, 0]}>
              <boxGeometry args={[0.84, 0.08, 0.84]} />
              <meshStandardMaterial color="#F8FAFC" emissive={c} emissiveIntensity={1.6} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

// 6. 3D TACTICAL PLANET & ORBITAL SATELLITE NETWORK
const OrbitalGlobeWorld: React.FC<{ t: number; accent: string; secondary: string }> = ({ t, accent, secondary }) => {
  return (
    <group>
      <mesh rotation={[0.15, t * 0.25, 0]}>
        <sphereGeometry args={[1.65, 32, 32]} />
        <meshStandardMaterial color="#0B192E" emissive={accent} emissiveIntensity={0.35} metalness={0.6} roughness={0.35} />
      </mesh>
      <mesh rotation={[0.15, t * 0.25, 0]} scale={1.03}>
        <sphereGeometry args={[1.65, 20, 16]} />
        <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={0.85} wireframe transparent opacity={0.45} />
      </mesh>
      {[0, 1, 2].map((i) => {
        const rad = 2.35 + i * 0.45;
        const ang = t * (0.85 - i * 0.18) + i * 2.1;
        return (
          <group key={i} rotation={[0.55 + i * 0.42, i * 0.7, 0.25]}>
            <mesh rotation={[Math.PI / 2, 0, 0]}>
              <torusGeometry args={[rad, 0.022, 12, 72]} />
              <meshStandardMaterial color={i === 1 ? secondary : accent} emissive={i === 1 ? secondary : accent} emissiveIntensity={1.1} />
            </mesh>
            <mesh position={[Math.cos(ang) * rad, 0, Math.sin(ang) * rad]}>
              <boxGeometry args={[0.24, 0.14, 0.36]} />
              <meshStandardMaterial color="#F8FAFC" emissive={secondary} emissiveIntensity={1.5} metalness={0.8} roughness={0.2} />
            </mesh>
          </group>
        );
      })}
    </group>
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
      <mesh position={[0, -2.15, 0]} rotation={[Math.PI / 2, 0, t * 0.4]}>
        <torusGeometry args={[2.35, 0.025, 12, 72]} />
        <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={1.4} transparent opacity={0.65} />
      </mesh>
      <mesh position={[0, scanY, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[2.15, 0.018, 12, 72]} />
        <meshStandardMaterial color={secondary} emissive={secondary} emissiveIntensity={2.0} transparent opacity={0.55} />
      </mesh>
      <gridHelper args={[12, 18, accent, "#11223B"]} position={[0, -2.2, 0]} />
      <group scale={entryScale} position={[0, Math.sin(t * 1.7) * 0.12, 0]} rotation={[0.08, t * 0.36, 0]}>
        <primitive object={bundle.root} />
      </group>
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
}> = ({ glbUrl, sceneKind, accent, secondary = "#A855F7", bgDeep, eyebrow, title, isHook = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [glbFailed, setGlbFailed] = useState(false);
  const t = frame / Math.max(1, fps);
  const useGlb = Boolean(glbUrl && glbUrl.trim() && !glbFailed);

  const cutFlash = interpolate(frame, [0, 2, 5], [0.18, 0.05, 0], { extrapolateRight: "clamp" });
  const titleOp = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: bgDeep || "#07050E", overflow: "hidden" }}>
      <ThreeCanvas
        width={1080}
        height={1920}
        camera={{ fov: 45, position: [0, 1.3, 7.6], near: 0.1, far: 140 }}
        gl={{ antialias: true, alpha: false }}
      >
        <color attach="background" args={[bgDeep || "#07050E"]} />
        <hemisphereLight args={["#F8FAFC", "#0B0D18", 1.1]} />
        <directionalLight position={[6, 9, 7]} intensity={2.4} color="#FFFFFF" />
        <directionalLight position={[-6, 4, -5]} intensity={1.6} color={accent} />
        <pointLight position={[4, -2, 5]} intensity={1.9} color={secondary} />

        <CameraRig t={t} hasGlb={useGlb} sceneKind={sceneKind} />
        <AmbientParticles t={t} accent={accent} secondary={secondary} count={260} />

        {useGlb && glbUrl ? (
          <RealGLBAsset glbUrl={glbUrl} t={t} accent={accent} secondary={secondary} onFailed={() => setGlbFailed(true)} />
        ) : sceneKind === "space_telescope_3d" ? (
          <SpaceTelescopeWorld t={t} accent={accent} secondary={secondary} />
        ) : sceneKind === "cosmos_deepfield_3d" ? (
          <CosmosDeepFieldWorld t={t} accent={accent} secondary={secondary} />
        ) : sceneKind === "hardware_cutaway_3d" ? (
          <HardwareCutawayWorld t={t} accent={accent} secondary={secondary} />
        ) : sceneKind === "bio_helix_3d" ? (
          <BioHelixWorld t={t} accent={accent} secondary={secondary} />
        ) : sceneKind === "economy_towers_3d" ? (
          <EconomyTowersWorld t={t} accent={accent} secondary={secondary} />
        ) : (
          <OrbitalGlobeWorld t={t} accent={accent} secondary={secondary} />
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
                background: "rgba(8, 10, 18, 0.88)",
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