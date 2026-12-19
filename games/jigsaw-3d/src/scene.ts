import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

interface SparkleParticle {
  mesh: THREE.Mesh;
  vel: THREE.Vector3;
  life: number;
  maxLife: number;
  baseScale: number;
}

interface SnowParticle {
  mesh: THREE.Mesh;
  speedY: number;
  swayAmp: number;
  swayFreq: number;
  phase: number;
  baseX: number;
  baseZ: number;
}

interface CelebrationStar {
  mesh: THREE.Mesh;
  angle: number;
  radius: number;
  baseY: number;
  speed: number;
  phase: number;
  baseScale: number;
}

export function createAnimeOutlineMaterial(thickness = 0.0085, color = 0x261f24): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      uThickness: { value: thickness },
      uColor: { value: new THREE.Color(color) },
    },
    vertexShader: `
      uniform float uThickness;
      void main() {
        vec3 displaced = position + normalize(normal) * uThickness;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(displaced, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      void main() {
        gl_FragColor = vec4(uColor, 1.0);
      }
    `,
    side: THREE.BackSide,
    depthWrite: true,
  });
}

export function attachAnimeOutlines(root: THREE.Object3D, thickness = 0.008): void {
  const outlineMat = createAnimeOutlineMaterial(thickness);
  const targets: THREE.Mesh[] = [];
  root.traverse((obj) => {
    if (obj instanceof THREE.Mesh && obj.geometry && !obj.userData.isOutline) {
      targets.push(obj);
    }
  });
  for (const mesh of targets) {
    const outline = new THREE.Mesh(mesh.geometry, outlineMat);
    outline.userData.isOutline = true;
    outline.castShadow = false;
    outline.receiveShadow = false;
    outline.raycast = () => {};
    mesh.add(outline);
  }
}

export class StudioScene {
  public readonly scene: THREE.Scene;
  public readonly camera: THREE.PerspectiveCamera;
  public readonly renderer: THREE.WebGLRenderer;
  public readonly controls: OrbitControls;
  public readonly pedestalGroup: THREE.Group;
  public readonly selectionGizmo: THREE.Group;

  private readonly particles: SparkleParticle[] = [];
  private readonly particleGroup = new THREE.Group();
  private readonly particleGeo: THREE.OctahedronGeometry;
  private readonly particleColors = [0xffd24c, 0xffffff, 0xe03e3e, 0x2ea062, 0xfff3b0];
  private gizmoTime = 0;
  private focusY = 0.72;

  // Christmas celebration elements
  private celebrationActive = false;
  private readonly snowGroup = new THREE.Group();
  private readonly snowParticles: SnowParticle[] = [];
  private readonly starGroup = new THREE.Group();
  private readonly celebrationStars: CelebrationStar[] = [];

  // Reference preview mini-renderer
  private refRenderer: THREE.WebGLRenderer | null = null;
  private refScene: THREE.Scene | null = null;
  private refCamera: THREE.PerspectiveCamera | null = null;
  private refModelPivot: THREE.Group | null = null;
  private refYaw = 0.35;
  private refPitch = 0.14;
  private refAutoSpin = true;

  public readonly defaultCamPos = new THREE.Vector3(0.45, 2.25, 5.70);
  public readonly defaultCamTarget = new THREE.Vector3(0, 0.72, 0);

  constructor(private readonly canvas: HTMLCanvasElement) {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xd8eef9);
    this.scene.fog = new THREE.Fog(0xd8eef9, 11.5, 27);

    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 60);
    this.camera.position.copy(this.defaultCamPos);

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.06;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;

    canvas.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
    });

    const isCoarsePointer = window.matchMedia?.('(pointer: coarse)').matches ?? false;
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.09;
    this.controls.enablePan = true;
    this.controls.screenSpacePanning = true;
    this.controls.panSpeed = 0.85;
    this.controls.rotateSpeed = isCoarsePointer ? 1.15 : 0.95;
    this.controls.enableZoom = true;
    this.controls.zoomSpeed = 1.15;
    this.controls.touches = {
      ONE: THREE.TOUCH.ROTATE,
      TWO: THREE.TOUCH.DOLLY_PAN,
    };
    this.controls.minDistance = 1.9;
    this.controls.maxDistance = 10.2;
    this.controls.minPolarAngle = 0.14;
    this.controls.maxPolarAngle = Math.PI * 0.49;
    this.controls.target.copy(this.defaultCamTarget);
    this.controls.update();

    this.setupLighting();
    this.setupBackdrop();
    this.pedestalGroup = this.setupWinterStageAndPedestal();
    this.scene.add(this.pedestalGroup);

    this.selectionGizmo = this.createSelectionGizmo();
    this.selectionGizmo.visible = false;
    this.scene.add(this.selectionGizmo);

    this.particleGeo = new THREE.OctahedronGeometry(0.045, 0);
    this.scene.add(this.particleGroup);

    this.setupCelebrationSystems();
    this.scene.add(this.snowGroup);
    this.scene.add(this.starGroup);

    this.resize();
  }

  public setFocusY(y: number): void {
    this.focusY = y;
    this.defaultCamTarget.set(0, y, 0);
  }

  public setCelebrationActive(active: boolean): void {
    this.celebrationActive = active;
    this.snowGroup.visible = active;
    this.starGroup.visible = active;
  }

  /** Smoothly zoom camera in (factor < 1) or out (factor > 1) within min/max distance. */
  public zoomBy(factor: number): void {
    const offset = this.camera.position.clone().sub(this.controls.target);
    const nextLen = THREE.MathUtils.clamp(
      offset.length() * factor,
      this.controls.minDistance,
      this.controls.maxDistance
    );
    offset.setLength(nextLen);
    this.camera.position.copy(this.controls.target).add(offset);
    this.controls.update();
  }

  private setupLighting(): void {
    // Bright, soft winter lighting prioritizing puzzle piece readability on all faces
    const hemi = new THREE.HemisphereLight(0xf6fbff, 0xc9d9e8, 1.88);
    this.scene.add(hemi);

    const key = new THREE.DirectionalLight(0xfff6e8, 2.15);
    key.position.set(3.8, 6.2, 4.6);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.near = 1.0;
    key.shadow.camera.far = 18.0;
    const d = 5.0;
    key.shadow.camera.left = -d;
    key.shadow.camera.right = d;
    key.shadow.camera.top = d;
    key.shadow.camera.bottom = -d;
    key.shadow.bias = -0.0005;
    key.shadow.normalBias = 0.02;
    this.scene.add(key);

    // Gentle cool winter sky rim light from back-left
    const rim = new THREE.DirectionalLight(0xc4e8ff, 1.05);
    rim.position.set(-4.2, 3.8, -3.8);
    this.scene.add(rim);

    // Warm bounce fill from front-left so rotated pieces never fall into harsh dark shadow
    const fill = new THREE.DirectionalLight(0xffe9d4, 0.90);
    fill.position.set(-3.0, 2.2, 4.0);
    this.scene.add(fill);
  }

  private setupBackdrop(): void {
    const skyGeo = new THREE.SphereGeometry(24, 32, 20);
    const skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTop: { value: new THREE.Color(0x9ed3ef) },
        uMid: { value: new THREE.Color(0xd8eef9) },
        uBot: { value: new THREE.Color(0xedf7fc) },
      },
      vertexShader: `
        varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uTop;
        uniform vec3 uMid;
        uniform vec3 uBot;
        varying vec3 vWorldPos;
        void main() {
          float h = normalize(vWorldPos).y;
          vec3 col = h >= 0.0
            ? mix(uMid, uTop, smoothstep(0.0, 0.68, h))
            : mix(uMid, uBot, smoothstep(0.0, 0.40, -h));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    const sky = new THREE.Mesh(skyGeo, skyMat);
    sky.raycast = () => {};
    this.scene.add(sky);
  }

  private setupWinterStageAndPedestal(): THREE.Group {
    const group = new THREE.Group();

    // Soft winter snow ground plane (tinted slightly cool-blue so white icing pieces pop clearly!)
    const snowGroundGeo = new THREE.CylinderGeometry(18.0, 18.0, 0.24, 64);
    const snowGroundMat = new THREE.MeshStandardMaterial({
      color: 0xe2eff8,
      roughness: 0.92,
      metalness: 0.0,
    });
    const snowGround = new THREE.Mesh(snowGroundGeo, snowGroundMat);
    snowGround.position.y = -0.22;
    snowGround.receiveShadow = true;
    snowGround.raycast = () => {};
    group.add(snowGround);

    // Gentle distant rolling snow hills around the horizon
    const hillMatFar = new THREE.MeshStandardMaterial({
      color: 0xcfe5f4,
      roughness: 0.94,
      metalness: 0.0,
    });
    const hillMatMid = new THREE.MeshStandardMaterial({
      color: 0xdbeefa,
      roughness: 0.92,
      metalness: 0.0,
    });
    const hillSpecs: [number, number, number, number, number, boolean][] = [
      [-6.8, -9.2, 4.4, 1.65, 3.6, false],
      [0.4, -11.0, 5.8, 2.05, 4.2, true],
      [7.4, -8.8, 4.6, 1.55, 3.8, false],
      [-10.2, -2.5, 4.5, 1.45, 4.2, true],
      [10.4, -2.0, 4.4, 1.40, 4.0, true],
      [-8.5, 6.8, 5.2, 1.50, 4.4, true],
      [8.2, 7.2, 5.0, 1.45, 4.2, true],
      [0.0, 11.2, 6.2, 1.75, 4.5, true],
    ];
    for (const [hx, hz, rx, ry, rz, isFar] of hillSpecs) {
      const hill = new THREE.Mesh(
        new THREE.SphereGeometry(1, 24, 16),
        isFar ? hillMatFar : hillMatMid
      );
      hill.scale.set(rx, ry, rz);
      hill.position.set(hx, -0.35, hz);
      hill.receiveShadow = true;
      hill.raycast = () => {};
      group.add(hill);
    }

    // Central circular warm cookie/wooden display pedestal (top surface at y = 0.0)
    // Gives warm contrast under the integrated Christmas diorama base
    const pedGeo = new THREE.CylinderGeometry(1.18, 1.26, 0.10, 48);
    const pedMat = new THREE.MeshStandardMaterial({
      color: 0xf1dcc2,
      roughness: 0.68,
      metalness: 0.02,
    });
    const ped = new THREE.Mesh(pedGeo, pedMat);
    ped.position.y = -0.05;
    ped.receiveShadow = true;
    ped.castShadow = true;
    ped.raycast = () => {};
    group.add(ped);

    // Festive deep-green & gold inlay rings on pedestal top
    const greenRing = new THREE.Mesh(
      new THREE.RingGeometry(1.01, 1.08, 48),
      new THREE.MeshStandardMaterial({
        color: 0x1b5e3c,
        roughness: 0.55,
        metalness: 0.06,
        side: THREE.DoubleSide,
      })
    );
    greenRing.rotation.x = -Math.PI / 2;
    greenRing.position.y = 0.002;
    greenRing.receiveShadow = true;
    greenRing.raycast = () => {};
    group.add(greenRing);

    const goldRing = new THREE.Mesh(
      new THREE.RingGeometry(1.09, 1.12, 48),
      new THREE.MeshStandardMaterial({
        color: 0xd4a017,
        roughness: 0.38,
        metalness: 0.28,
        side: THREE.DoubleSide,
      })
    );
    goldRing.rotation.x = -Math.PI / 2;
    goldRing.position.y = 0.003;
    goldRing.receiveShadow = true;
    goldRing.raycast = () => {};
    group.add(goldRing);

    // Soft icy-blue contrast mat ring under scattered pieces so white icing pieces stand out cleanly
    const trayGeo = new THREE.RingGeometry(1.68, 3.05, 64);
    const trayMat = new THREE.MeshStandardMaterial({
      color: 0xb7d4e6,
      roughness: 0.9,
      metalness: 0.0,
      transparent: true,
      opacity: 0.44,
      side: THREE.DoubleSide,
    });
    const tray = new THREE.Mesh(trayGeo, trayMat);
    tray.rotation.x = -Math.PI / 2;
    tray.position.y = -0.098;
    tray.receiveShadow = true;
    tray.raycast = () => {};
    group.add(tray);

    return group;
  }

  private setupCelebrationSystems(): void {
    // 1. Gentle falling snow particles (visible on completion)
    const snowGeo = new THREE.SphereGeometry(0.028, 8, 6);
    const snowMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.88,
    });
    for (let i = 0; i < 105; i++) {
      const mesh = new THREE.Mesh(snowGeo, snowMat);
      const baseX = (Math.random() - 0.5) * 9.5;
      const baseZ = (Math.random() - 0.5) * 9.5;
      const y = 0.1 + Math.random() * 4.6;
      mesh.position.set(baseX, y, baseZ);
      mesh.scale.setScalar(0.55 + Math.random() * 0.85);
      mesh.raycast = () => {};
      this.snowGroup.add(mesh);
      this.snowParticles.push({
        mesh,
        speedY: 0.34 + Math.random() * 0.36,
        swayAmp: 0.14 + Math.random() * 0.22,
        swayFreq: 0.7 + Math.random() * 0.9,
        phase: Math.random() * Math.PI * 2,
        baseX,
        baseZ,
      });
    }
    this.snowGroup.visible = false;

    // 2. Twinkling golden & white stars around the house (visible on completion)
    const starGeo = new THREE.OctahedronGeometry(0.055, 0);
    for (let i = 0; i < 28; i++) {
      const isGold = i % 3 !== 0;
      const mat = new THREE.MeshBasicMaterial({
        color: isGold ? 0xffd54f : 0xffffff,
        transparent: true,
        opacity: 0.9,
      });
      const mesh = new THREE.Mesh(starGeo, mat);
      mesh.raycast = () => {};
      const angle = (i / 28) * Math.PI * 2 + Math.random() * 0.3;
      const radius = 0.95 + Math.random() * 1.45;
      const baseY = 0.35 + Math.random() * 1.65;
      const baseScale = 0.55 + Math.random() * 0.75;
      mesh.position.set(Math.cos(angle) * radius, baseY, Math.sin(angle) * radius);
      this.starGroup.add(mesh);
      this.celebrationStars.push({
        mesh,
        angle,
        radius,
        baseY,
        speed: 0.22 + Math.random() * 0.25,
        phase: Math.random() * Math.PI * 2,
        baseScale,
      });
    }
    this.starGroup.visible = false;
  }

  private createSelectionGizmo(): THREE.Group {
    const g = new THREE.Group();
    const ring1 = new THREE.Mesh(
      new THREE.TorusGeometry(0.44, 0.015, 12, 48),
      new THREE.MeshBasicMaterial({ color: 0xd4a017, transparent: true, opacity: 0.90 })
    );
    ring1.rotation.x = Math.PI / 2;
    ring1.raycast = () => {};
    g.add(ring1);

    const ring2 = new THREE.Mesh(
      new THREE.TorusGeometry(0.48, 0.010, 10, 48),
      new THREE.MeshBasicMaterial({ color: 0xc92a2a, transparent: true, opacity: 0.65 })
    );
    ring2.raycast = () => {};
    g.add(ring2);
    return g;
  }

  public initReferencePreview(refCanvas: HTMLCanvasElement, modelClone: THREE.Object3D): void {
    this.refScene = new THREE.Scene();
    this.refScene.background = new THREE.Color(0xe4f3fb);

    this.refCamera = new THREE.PerspectiveCamera(36, 1, 0.1, 20);
    this.refCamera.position.set(0, this.focusY + 0.42, 4.75);
    this.refCamera.lookAt(0, this.focusY + 0.04, 0);

    this.refRenderer = new THREE.WebGLRenderer({
      canvas: refCanvas,
      antialias: true,
      alpha: false,
    });
    this.refRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.refRenderer.outputColorSpace = THREE.SRGBColorSpace;
    this.refRenderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.refRenderer.toneMappingExposure = 1.06;

    const hemi = new THREE.HemisphereLight(0xf8fcff, 0xc9d9e8, 1.9);
    this.refScene.add(hemi);
    const key = new THREE.DirectionalLight(0xfff5e4, 2.2);
    key.position.set(2.5, 4.0, 3.5);
    this.refScene.add(key);
    const rim = new THREE.DirectionalLight(0xc4e8ff, 1.1);
    rim.position.set(-2.5, 2.0, -2.5);
    this.refScene.add(rim);

    this.refModelPivot = new THREE.Group();
    this.refModelPivot.add(modelClone);
    this.refScene.add(this.refModelPivot);

    // Interactive drag to spin the reference preview 360°
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    refCanvas.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      dragging = true;
      this.refAutoSpin = false;
      lastX = e.clientX;
      lastY = e.clientY;
      refCanvas.setPointerCapture(e.pointerId);
    });
    refCanvas.addEventListener('pointermove', (e) => {
      if (!dragging) return;
      e.stopPropagation();
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      this.refYaw += dx * 0.015;
      this.refPitch = THREE.MathUtils.clamp(this.refPitch + dy * 0.012, -0.55, 0.75);
    });
    const endDrag = (e: PointerEvent) => {
      if (!dragging) return;
      e.stopPropagation();
      dragging = false;
    };
    refCanvas.addEventListener('pointerup', endDrag);
    refCanvas.addEventListener('pointercancel', endDrag);

    this.resizeReferencePreview(refCanvas);
  }

  public resizeReferencePreview(refCanvas: HTMLCanvasElement): void {
    if (!this.refRenderer || !this.refCamera) return;
    const w = Math.max(120, refCanvas.clientWidth || 180);
    const h = Math.max(120, refCanvas.clientHeight || 180);
    this.refRenderer.setSize(w, h, false);
    this.refCamera.aspect = w / h;
    this.refCamera.updateProjectionMatrix();
  }

  public renderReferencePreview(dt: number, visible: boolean): void {
    if (!visible || !this.refRenderer || !this.refScene || !this.refCamera || !this.refModelPivot) {
      return;
    }
    if (this.refAutoSpin) {
      this.refYaw += dt * 0.65;
    }
    this.refModelPivot.rotation.set(this.refPitch, this.refYaw, 0);
    this.refRenderer.render(this.refScene, this.refCamera);
  }

  public emitSparkles(origin: THREE.Vector3, count = 18, spread = 1.6): void {
    for (let i = 0; i < count; i++) {
      const color = this.particleColors[i % this.particleColors.length];
      const mat = new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 1,
      });
      const mesh = new THREE.Mesh(this.particleGeo, mat);
      mesh.position.copy(origin);
      mesh.raycast = () => {};
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.random() * Math.PI * 0.7;
      const speed = (0.45 + Math.random() * 0.85) * spread;
      const vel = new THREE.Vector3(
        Math.sin(phi) * Math.cos(theta) * speed,
        Math.cos(phi) * speed + 0.55,
        Math.sin(phi) * Math.sin(theta) * speed
      );
      const baseScale = 0.65 + Math.random() * 0.85;
      mesh.scale.setScalar(baseScale);
      this.particleGroup.add(mesh);
      this.particles.push({
        mesh,
        vel,
        life: 0,
        maxLife: 0.55 + Math.random() * 0.45,
        baseScale,
      });
    }
  }

  public updateEffects(dt: number, selectedPos: THREE.Vector3 | null, isRotateMode: boolean): void {
    this.gizmoTime += dt;
    if (selectedPos) {
      this.selectionGizmo.visible = true;
      this.selectionGizmo.position.copy(selectedPos);
      this.selectionGizmo.rotation.y = this.gizmoTime * (isRotateMode ? 2.1 : 0.7);
      this.selectionGizmo.rotation.x = isRotateMode ? Math.sin(this.gizmoTime * 1.4) * 0.25 : 0;
      const baseScale = isRotateMode ? 1.12 : 1.0;
      const pulse = baseScale + Math.sin(this.gizmoTime * 5.0) * 0.045;
      this.selectionGizmo.scale.setScalar(pulse);
    } else {
      this.selectionGizmo.visible = false;
    }

    // Burst sparkles
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.life += dt;
      if (p.life >= p.maxLife) {
        this.particleGroup.remove(p.mesh);
        (p.mesh.material as THREE.Material).dispose();
        this.particles.splice(i, 1);
        continue;
      }
      p.vel.y -= 2.4 * dt;
      p.mesh.position.addScaledVector(p.vel, dt);
      p.mesh.rotation.x += 5.2 * dt;
      p.mesh.rotation.y += 4.1 * dt;
      const t = p.life / p.maxLife;
      p.mesh.scale.setScalar(p.baseScale * (1 - t * 0.85));
      (p.mesh.material as THREE.MeshBasicMaterial).opacity = 1 - t;
    }

    // Completion celebration: falling snow, twinkling gold/white stars, lit tree & warm house glow
    if (this.celebrationActive) {
      for (const s of this.snowParticles) {
        s.mesh.position.y -= s.speedY * dt;
        if (s.mesh.position.y < -0.05) {
          s.mesh.position.y = 4.5 + Math.random() * 0.4;
        }
        s.mesh.position.x = s.baseX + Math.sin(this.gizmoTime * s.swayFreq + s.phase) * s.swayAmp;
        s.mesh.position.z = s.baseZ + Math.cos(this.gizmoTime * s.swayFreq * 0.8 + s.phase) * s.swayAmp * 0.7;
      }

      for (const st of this.celebrationStars) {
        st.angle += st.speed * dt;
        const twinkle = 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(this.gizmoTime * 3.8 + st.phase));
        st.mesh.position.set(
          Math.cos(st.angle) * st.radius,
          st.baseY + Math.sin(this.gizmoTime * 1.4 + st.phase) * 0.14,
          Math.sin(st.angle) * st.radius
        );
        st.mesh.rotation.y += 2.2 * dt;
        st.mesh.rotation.x += 1.4 * dt;
        st.mesh.scale.setScalar(st.baseScale * twinkle);
        (st.mesh.material as THREE.MeshBasicMaterial).opacity = 0.35 + 0.65 * twinkle;
      }
    }
  }

  public resetCamera(preset: 'title' | 'playing' | 'showcase' = 'playing'): void {
    const fy = this.focusY;
    const isPortrait = this.camera.aspect < 0.85;
    if (preset === 'title') {
      this.controls.maxPolarAngle = Math.PI * 0.49;
      this.camera.position.set(0.32, fy + 0.96, isPortrait ? 5.65 : 4.95);
      this.controls.target.set(0, fy + 0.06, 0);
    } else if (preset === 'showcase') {
      // Frame the completed Christmas diorama figure (house, tree, presents, candy canes)
      this.controls.maxPolarAngle = Math.PI * 0.52;
      this.camera.position.set(0.24, fy + 0.90, isPortrait ? 5.35 : 4.65);
      this.controls.target.set(0, fy + 0.05, 0);
    } else {
      this.controls.maxPolarAngle = Math.PI * 0.49;
      if (isPortrait) {
        this.camera.position.set(0.35, 3.15, 8.20);
      } else {
        this.camera.position.copy(this.defaultCamPos);
      }
      this.controls.target.set(0, fy, 0);
    }
    this.controls.update();
  }

  public resize(): void {
    const parent = this.canvas.parentElement;
    const width = Math.max(1, parent?.clientWidth || window.innerWidth);
    const height = Math.max(1, parent?.clientHeight || window.innerHeight);
    this.camera.aspect = width / height;
    this.camera.fov = width < height ? 52 : 40;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  public render(): void {
    this.controls.update();
    // Keep two-finger pan target safely anchored near the diorama
    const t = this.controls.target;
    const cx = THREE.MathUtils.clamp(t.x, -2.5, 2.5);
    const cy = THREE.MathUtils.clamp(t.y, 0.2, 1.7);
    const cz = THREE.MathUtils.clamp(t.z, -2.5, 2.5);
    if (cx !== t.x || cy !== t.y || cz !== t.z) {
      const dx = cx - t.x;
      const dy = cy - t.y;
      const dz = cz - t.z;
      t.set(cx, cy, cz);
      this.camera.position.x += dx;
      this.camera.position.y += dy;
      this.camera.position.z += dz;
    }
    this.renderer.render(this.scene, this.camera);
  }
}
