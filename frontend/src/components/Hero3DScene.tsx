import React, { useMemo, useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { Float, Line, OrbitControls, Sparkles } from '@react-three/drei';
import * as THREE from 'three';
import { ShieldCheck } from 'lucide-react';
import { useTheme } from '../contexts/ThemeContext';

function hasWebGLSupport(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
  } catch {
    return false;
  }
}

const RecoveryConstellation: React.FC<{ reducedMotion: boolean }> = ({ reducedMotion }) => {
  const groupRef = useRef<THREE.Group>(null);
  useFrame((_, delta) => {
    if (!reducedMotion && groupRef.current) {
      groupRef.current.rotation.y += delta * 0.18;
    }
  });

  const nodes = useMemo(
    () => [
      { pos: [-1.5, 0.5, 0] as [number, number, number], color: '#22D3EE', label: 'Lost' },
      { pos: [1.5, -0.3, 0.4] as [number, number, number], color: '#8B5CF6', label: 'Found' },
      { pos: [0, 1.35, -0.4] as [number, number, number], color: '#22C55E', label: 'Vault' },
    ],
    []
  );

  return (
    <group ref={groupRef}>
      <Float speed={reducedMotion ? 0 : 1.5} rotationIntensity={0.25} floatIntensity={0.4}>
        {/* Central Privacy Shield Core */}
        <mesh position={[0, 0.2, 0]}>
          <octahedronGeometry args={[0.72, 1]} />
          <meshStandardMaterial
            color="#22D3EE"
            emissive="#0891B2"
            emissiveIntensity={0.65}
            wireframe
          />
        </mesh>
        <mesh position={[0, 0.2, 0]}>
          <icosahedronGeometry args={[0.42, 1]} />
          <meshStandardMaterial color="#8B5CF6" emissive="#6D28D9" emissiveIntensity={0.5} roughness={0.2} metalness={0.8} />
        </mesh>

        {nodes.map((n, idx) => (
          <mesh key={idx} position={n.pos}>
            <sphereGeometry args={[0.24, 24, 24]} />
            <meshStandardMaterial color={n.color} emissive={n.color} emissiveIntensity={0.55} roughness={0.25} metalness={0.7} />
          </mesh>
        ))}

        <Line
          points={[
            [-1.5, 0.5, 0],
            [0, 0.2, 0],
            [1.5, -0.3, 0.4],
            [0, 1.35, -0.4],
            [-1.5, 0.5, 0],
          ]}
          color="#22D3EE"
          lineWidth={1.6}
          transparent
          opacity={0.75}
        />
      </Float>
      {!reducedMotion && <Sparkles count={36} scale={4.2} size={1.8} speed={0.35} color="#22D3EE" />}
    </group>
  );
};

export const Hero3DScene: React.FC = () => {
  const { reducedMotion } = useTheme();
  const webglOk = useMemo(() => hasWebGLSupport(), []);

  if (!webglOk) {
    return (
      <div className="liquid-glass-elevated rounded-3xl h-72 sm:h-80 flex flex-col items-center justify-center p-6 text-center">
        <div className="h-16 w-16 rounded-2xl bg-gradient-to-br from-cyan-400/30 to-violet-500/30 border border-cyan-300/40 flex items-center justify-center mb-4">
          <ShieldCheck className="h-8 w-8 text-cyan-300" />
        </div>
        <p className="font-semibold text-white">Dual-Stage Privacy Vault</p>
        <p className="text-xs text-slate-300 mt-1 max-w-xs">
          Stage 1 AI Discovery + Stage 2 Blind Proof Vault & Single-Use Handover
        </p>
      </div>
    );
  }

  return (
    <div
      className="liquid-glass-elevated rounded-3xl h-72 sm:h-80 relative overflow-hidden"
      aria-label="Interactive 3D visualization of lost item, found item, and privacy shield nodes"
    >
      <Canvas camera={{ position: [0, 0.5, 4.3], fov: 45 }} dpr={[1, 1.75]}>
        <ambientLight intensity={0.75} />
        <pointLight position={[4, 4, 4]} intensity={1.4} color="#22D3EE" />
        <pointLight position={[-4, -3, 2]} intensity={1.1} color="#8B5CF6" />
        <RecoveryConstellation reducedMotion={reducedMotion} />
        <OrbitControls enableZoom={false} enablePan={false} autoRotate={!reducedMotion} autoRotateSpeed={0.5} />
      </Canvas>
      <div className="pointer-events-none absolute bottom-3 left-4 right-4 flex items-center justify-between text-[11px] text-slate-300">
        <span className="px-2.5 py-1 rounded-full bg-slate-900/75 border border-cyan-400/30">
          Stage 1: AI Match Lens
        </span>
        <span className="px-2.5 py-1 rounded-full bg-slate-900/75 border border-violet-400/30">
          Stage 2: Blind Proof Vault
        </span>
      </div>
    </div>
  );
};

export default Hero3DScene;
