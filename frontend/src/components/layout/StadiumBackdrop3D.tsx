import { useEffect } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from "framer-motion";

/**
 * Interactive multi-plane 3D night-stadium depth stage.
 * Moves noticeably with cursor / trackpad across 4 depth planes (background 3D stadium,
 * sweeping floodlight beams, vibrant cursor spotlight halo, and floating depth orbs).
 * Respects prefers-reduced-motion automatically.
 */
export function StadiumBackdrop3D() {
  const prefersReducedMotion = useReducedMotion();
  const pointerX = useMotionValue(0);
  const pointerY = useMotionValue(0);
  const cursorPctX = useMotionValue(50);
  const cursorPctY = useMotionValue(42);

  const smoothX = useSpring(pointerX, { stiffness: 70, damping: 16, mass: 0.6 });
  const smoothY = useSpring(pointerY, { stiffness: 70, damping: 16, mass: 0.6 });
  const smoothPctX = useSpring(cursorPctX, { stiffness: 85, damping: 18, mass: 0.5 });
  const smoothPctY = useSpring(cursorPctY, { stiffness: 85, damping: 18, mass: 0.5 });

  // Plane 1: 3D stadium render — unmistakable camera pan + perspective tilt
  const bgX = useTransform(smoothX, [-1, 1], [44, -44]);
  const bgY = useTransform(smoothY, [-1, 1], [28, -28]);
  const bgRotateY = useTransform(smoothX, [-1, 1], [-3.4, 3.4]);
  const bgRotateX = useTransform(smoothY, [-1, 1], [2.4, -2.4]);

  // Plane 2: Volumetric floodlight shafts (mid-depth faster counter-shift)
  const raysX = useTransform(smoothX, [-1, 1], [78, -78]);
  const raysY = useTransform(smoothY, [-1, 1], [44, -44]);

  // Plane 3: Foreground glowing parallax orbs & pitch-arc wire (fastest depth plane)
  const orbX = useTransform(smoothX, [-1, 1], [-96, 96]);
  const orbY = useTransform(smoothY, [-1, 1], [-58, 58]);

  // Live cursor-following vibrant floodlight glow
  const spotBg = useTransform(
    [smoothPctX, smoothPctY],
    ([x, y]) =>
      `radial-gradient(560px circle at ${x}% ${y}%, rgba(180, 255, 57, 0.22), rgba(0, 240, 255, 0.16) 36%, rgba(16, 185, 129, 0.06) 58%, transparent 78%)`,
  );

  useEffect(() => {
    if (prefersReducedMotion) return;

    const handleMove = (event: PointerEvent | MouseEvent) => {
      const vw = Math.max(1, window.innerWidth);
      const vh = Math.max(1, window.innerHeight);
      const nx = (event.clientX / vw) * 2 - 1;
      const ny = (event.clientY / vh) * 2 - 1;
      pointerX.set(Math.max(-1, Math.min(1, nx)));
      pointerY.set(Math.max(-1, Math.min(1, ny)));
      cursorPctX.set((event.clientX / vw) * 100);
      cursorPctY.set((event.clientY / vh) * 100);
    };

    const handleLeave = () => {
      pointerX.set(0);
      pointerY.set(0);
      cursorPctX.set(50);
      cursorPctY.set(42);
    };

    window.addEventListener("pointermove", handleMove, { passive: true });
    window.addEventListener("mousemove", handleMove, { passive: true });
    window.addEventListener("mouseleave", handleLeave);
    return () => {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseleave", handleLeave);
    };
  }, [pointerX, pointerY, cursorPctX, cursorPctY, prefersReducedMotion]);

  return (
    <div
      aria-hidden="true"
      className="stadium-stage-3d pointer-events-none fixed inset-0 -z-10 overflow-hidden"
    >
      {/* Plane 1: 3D futuristic night cricket stadium image with clear tilt & pan */}
      <motion.div
        className="stadium-photo-layer absolute -inset-16"
        style={
          prefersReducedMotion
            ? undefined
            : {
                x: bgX,
                y: bgY,
                rotateX: bgRotateX,
                rotateY: bgRotateY,
                scale: 1.12,
              }
        }
      />

      {/* Plane 2: Sweeping vibrant cyan & lime floodlight beams */}
      <motion.div
        className="stadium-beams-layer absolute -inset-24"
        style={prefersReducedMotion ? undefined : { x: raysX, y: raysY }}
      />

      {/* Plane 3: Balanced contrast scrim so stadium stays vivid & text pops */}
      <div className="stadium-scrim-layer absolute inset-0" />

      {/* Plane 4: Dynamic cursor-following neon stadium floodlight halo */}
      {!prefersReducedMotion && (
        <motion.div
          className="absolute inset-0 mix-blend-screen"
          style={{ background: spotBg }}
        />
      )}

      {/* Plane 5: Foreground 3D floating luminous orbs shifting opposite to stadium */}
      {!prefersReducedMotion && (
        <motion.div
          className="absolute inset-0"
          style={{ x: orbX, y: orbY }}
        >
          <span className="stadium-orb stadium-orb-lime" />
          <span className="stadium-orb stadium-orb-cyan" />
          <span className="stadium-orb stadium-orb-gold" />
          <span className="stadium-mote stadium-mote-1" />
          <span className="stadium-mote stadium-mote-2" />
          <span className="stadium-mote stadium-mote-3" />
          <span className="stadium-mote stadium-mote-4" />
        </motion.div>
      )}
    </div>
  );
}
