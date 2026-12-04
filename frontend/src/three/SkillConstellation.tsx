import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

type Skill = {
  name: string;
  status: string;
  level: number;
};

function getSkillColorToken(status: string) {
  if (status === "Verified") return "--secondary-accent";
  if (status === "Evidence-linked") return "--accent";
  if (status === "Claimed") return "--warning";
  return "--muted";
}

function getSkillColor(status: string) {
  return `var(${getSkillColorToken(status)})`;
}

export default function SkillConstellation({ skills }: { skills: Skill[] }) {
  const mountRef = useRef<HTMLDivElement>(null);
  const nodesRef = useRef<THREE.Mesh[]>([]);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const [renderUnavailable, setRenderUnavailable] = useState(false);
  const selectedSkill = selectedIndex === null ? null : skills[selectedIndex];

  useEffect(() => {
    const host = mountRef.current;
    if (!host || skills.length === 0) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    } catch (error) {
      console.error("Unable to initialize the skill constellation renderer.", error);
      setRenderUnavailable(true);
      return;
    }

    setRenderUnavailable(false);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.setAttribute("aria-hidden", "true");
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 30);
    camera.position.set(0, 0, 5.8);
    scene.add(new THREE.AmbientLight(0xffffff, 1.8));

    const keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
    keyLight.position.set(3, 4, 5);
    scene.add(keyLight);

    const network = new THREE.Group();
    scene.add(network);

    const positions = skills.map((_, index) => {
      const vertical = skills.length === 1 ? 0 : 1 - (index / (skills.length - 1)) * 2;
      const ringRadius = Math.sqrt(1 - vertical * vertical);
      const angle = index * Math.PI * (3 - Math.sqrt(5));
      return new THREE.Vector3(
        Math.cos(angle) * ringRadius * 1.8,
        vertical * 1.8,
        Math.sin(angle) * ringRadius * 1.8,
      );
    });

    const connections = new Set<string>();
    positions.forEach((position, index) => {
      positions
        .map((other, otherIndex) => ({
          otherIndex,
          distance: position.distanceToSquared(other),
        }))
        .filter(({ otherIndex }) => otherIndex !== index)
        .sort((left, right) => left.distance - right.distance)
        .slice(0, Math.min(2, positions.length - 1))
        .forEach(({ otherIndex }) => {
          connections.add(`${Math.min(index, otherIndex)}:${Math.max(index, otherIndex)}`);
        });
    });

    const linePositions: number[] = [];
    connections.forEach((connection) => {
      const [from, to] = connection.split(":").map(Number);
      linePositions.push(...positions[from].toArray(), ...positions[to].toArray());
    });

    if (linePositions.length) {
      const lineGeometry = new THREE.BufferGeometry();
      lineGeometry.setAttribute("position", new THREE.Float32BufferAttribute(linePositions, 3));
      const lineMaterial = new THREE.LineBasicMaterial({
        color: 0x526783,
        transparent: true,
        opacity: 0.42,
      });
      network.add(new THREE.LineSegments(lineGeometry, lineMaterial));
    }

    const nodeGeometry = new THREE.SphereGeometry(0.13, 20, 16);
    const nodes = skills.map((skill, index) => {
      const tokenValue = getComputedStyle(document.documentElement)
        .getPropertyValue(getSkillColorToken(skill.status))
        .trim();
      const color = tokenValue || "#94A3B8";
      const material = new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: 0.16,
        roughness: 0.42,
      });
      const mesh = new THREE.Mesh(nodeGeometry, material);
      const baseScale = 0.78 + Math.min(Math.max(skill.level || 1, 1), 5) * 0.1;
      mesh.position.copy(positions[index]);
      mesh.scale.setScalar(baseScale);
      mesh.userData.skillIndex = index;
      mesh.userData.baseScale = baseScale;
      network.add(mesh);
      return mesh;
    });
    nodesRef.current = nodes;

    const resize = () => {
      const width = host.clientWidth;
      const height = host.clientHeight;
      if (!width || !height) return;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    };

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const onPointerMove = (event: PointerEvent) => {
      const bounds = renderer.domElement.getBoundingClientRect();
      pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1;
      pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const intersection = raycaster.intersectObjects(nodes)[0];
      renderer.domElement.style.cursor = intersection ? "pointer" : "default";
      const nextIndex = intersection?.object.userData.skillIndex ?? null;
      setSelectedIndex((current) => current === nextIndex ? current : nextIndex);
    };
    const onPointerLeave = () => {
      renderer.domElement.style.cursor = "default";
      setSelectedIndex(null);
    };

    renderer.domElement.addEventListener("pointermove", onPointerMove);
    renderer.domElement.addEventListener("pointerleave", onPointerLeave);
    window.addEventListener("resize", resize);
    resize();

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frameId: number | null = null;
    const renderFrame = () => {
      frameId = requestAnimationFrame(renderFrame);
      network.rotation.y += 0.0012;
      network.rotation.x = Math.sin(performance.now() * 0.00025) * 0.025;
      renderer.render(scene, camera);
    };
    const startRendering = () => {
      if (frameId !== null || document.hidden) return;
      if (reducedMotion) {
        renderer.render(scene, camera);
        return;
      }
      frameId = requestAnimationFrame(renderFrame);
    };
    const stopRendering = () => {
      if (frameId !== null) cancelAnimationFrame(frameId);
      frameId = null;
    };
    const onVisibilityChange = () => {
      if (document.hidden) stopRendering();
      else startRendering();
    };

    document.addEventListener("visibilitychange", onVisibilityChange);
    startRendering();

    return () => {
      stopRendering();
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("resize", resize);
      renderer.domElement.removeEventListener("pointermove", onPointerMove);
      renderer.domElement.removeEventListener("pointerleave", onPointerLeave);
      nodes.forEach((node) => (node.material as THREE.Material).dispose());
      network.traverse((object) => {
        if (object instanceof THREE.LineSegments) {
          object.geometry.dispose();
          (object.material as THREE.Material).dispose();
        }
      });
      nodeGeometry.dispose();
      nodesRef.current = [];
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [skills]);

  useEffect(() => {
    nodesRef.current.forEach((node, index) => {
      const baseScale = node.userData.baseScale as number;
      node.scale.setScalar(index === selectedIndex ? baseScale * 1.3 : baseScale);
    });
  }, [selectedIndex]);

  return (
    <div className="skill-constellation">
      <div
        className="skill-constellation-scene"
        ref={mountRef}
        role="img"
        aria-label={`Interactive 3D network showing ${skills.length} skills`}
      />
      <div className="skill-constellation-info">
        {renderUnavailable && <p className="skill-scene-notice" role="status">3D preview unavailable in this browser. You can still select a skill below.</p>}
        <p className="skill-constellation-detail" aria-live="polite">
          {selectedSkill
            ? <><strong>{selectedSkill.name}</strong><span>Level {selectedSkill.level} · {selectedSkill.status}</span></>
            : skills.length
              ? "Select or hover over a skill to see its evidence status."
              : "Add skills to build your network."}
        </p>
        {skills.length > 0 && (
          <div className="skill-constellation-legend" role="group" aria-label="Select a skill">
            {skills.map((skill, index) => (
              <button
                type="button"
                key={skill.name}
                className={selectedIndex === index ? "selected" : ""}
                aria-pressed={selectedIndex === index}
                onClick={() => setSelectedIndex(selectedIndex === index ? null : index)}
              >
                <span className="skill-constellation-dot" style={{ backgroundColor: getSkillColor(skill.status) }} />
                {skill.name}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
