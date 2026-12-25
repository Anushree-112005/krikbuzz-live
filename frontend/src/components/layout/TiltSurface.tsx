import { useState, type MouseEvent, type ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";

interface TiltSurfaceProps {
  children: ReactNode;
  className?: string;
  maxTilt?: number;
}

/**
 * Noticeable yet smooth 3D hover tilt & vibrant specular sheen wrapper.
 * Reacts directly to cursor position so hero and analytics cards feel alive in 3D space.
 */
export function TiltSurface({ children, className = "", maxTilt = 4.2 }: TiltSurfaceProps) {
  const prefersReducedMotion = useReducedMotion();
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 50, gy: 50, active: false });

  const handleMove = (event: MouseEvent<HTMLDivElement>) => {
    if (prefersReducedMotion) return;
    const rect = event.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - py) * 2 * maxTilt,
      ry: (px - 0.5) * 2 * maxTilt,
      gx: px * 100,
      gy: py * 100,
      active: true,
    });
  };

  const handleLeave = () => {
    setTilt((prev) => ({ ...prev, rx: 0, ry: 0, active: false }));
  };

  return (
    <div
      style={{ perspective: "1100px" }}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
    >
      <motion.div
        animate={{
          rotateX: tilt.rx,
          rotateY: tilt.ry,
          scale: tilt.active ? 1.008 : 1,
        }}
        transition={{ type: "spring", stiffness: 260, damping: 20, mass: 0.5 }}
        style={{ transformStyle: "preserve-3d" }}
        className={`relative ${className}`}
      >
        {!prefersReducedMotion && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 z-20 rounded-[inherit] transition-opacity duration-200"
            style={{
              opacity: tilt.active ? 1 : 0,
              background: `radial-gradient(480px circle at ${tilt.gx}% ${tilt.gy}%, rgba(180, 255, 57, 0.16), rgba(0, 238, 255, 0.11) 36%, transparent 72%)`,
            }}
          />
        )}
        {children}
      </motion.div>
    </div>
  );
}
