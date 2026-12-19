import * as THREE from 'three';
import type { PuzzleModelDefinition } from './models/catalog';
import { PuzzleModelLoader } from './models/loader';
import type { ProximityHint, PuzzlePiece } from './types';

export interface PuzzleCallbacks {
  onPieceSnapped: (placedCount: number, total: number, pos: THREE.Vector3) => void;
  onAllCompleted: () => void;
  onSelectionChanged: (pieceId: number | null) => void;
}

export interface LoadedModelResult {
  referenceModel: THREE.Object3D;
  definition: PuzzleModelDefinition;
}

/**
 * Model-agnostic 3D Voronoi Puzzle Engine.
 * Works with any `PuzzleModelDefinition` loaded via `PuzzleModelLoader`.
 */
export class PuzzleManager {
  public readonly puzzleRoot = new THREE.Group();
  public readonly showcaseRoot = new THREE.Group();
  public pieces: PuzzlePiece[] = [];
  public completeModel: THREE.Object3D | null = null;
  public ghostGuide: THREE.Object3D | null = null;
  public selectedPiece: PuzzlePiece | null = null;
  public activeModel: PuzzleModelDefinition | null = null;

  private readonly modelLoader = new PuzzleModelLoader();
  private readonly callbacks: PuzzleCallbacks;
  private preserveEmissiveSet = new Set<string>();
  private windowGlowMats: THREE.MeshStandardMaterial[] = [];
  private treeStarMats: THREE.MeshStandardMaterial[] = [];
  private treeBulbMats: { mat: THREE.MeshStandardMaterial; phase: number }[] = [];
  private showcaseGlowLights: THREE.PointLight[] = [];
  private completionTriggered = false;
  private guideVisible = true;
  private highlightTime = 0;

  // Snap thresholds (generous & tactile while requiring real 3D alignment)
  private readonly snapPosRelease = 0.44;
  private readonly snapAngleRelease = 0.62; // ~35.5 deg
  private readonly snapPosLive = 0.24;
  private readonly snapAngleLive = 0.40; // ~23 deg

  constructor(scene: THREE.Scene, callbacks: PuzzleCallbacks) {
    this.callbacks = callbacks;
    scene.add(this.puzzleRoot);
    scene.add(this.showcaseRoot);

    // Warm festive lights parented to showcaseRoot so they rotate with the completed figure
    const houseGlow = new THREE.PointLight(0xffb84d, 0, 5.2, 1.5);
    houseGlow.position.set(0.22, 0.68, 0.62);
    const treeGlow = new THREE.PointLight(0xffd074, 0, 4.4, 1.6);
    treeGlow.position.set(-0.64, 0.72, 0.42);
    this.showcaseRoot.add(houseGlow, treeGlow);
    this.showcaseGlowLights = [houseGlow, treeGlow];
  }

  public async loadModel(definition: PuzzleModelDefinition): Promise<LoadedModelResult> {
    this.clearCurrentModel();

    const loaded = await this.modelLoader.load(definition);
    this.activeModel = definition;
    this.preserveEmissiveSet = new Set(definition.preserveEmissiveMaterials);

    // 1. Seamless complete figure (for Title & Showcase Mode)
    this.completeModel = loaded.completeModel;
    this.showcaseRoot.add(this.completeModel);
    this.collectCelebrationMaterials(this.completeModel);

    // 2. Translucent ghost assembly guide
    this.ghostGuide = loaded.ghostGuide;
    this.puzzleRoot.add(this.ghostGuide);

    // 3. Wrap each Voronoi piece into a manipulable group
    this.pieces = loaded.pieces.map((asset, index) => {
      const group = new THREE.Group();
      group.name = asset.name;
      group.add(asset.node);

      const hitMeshes: THREE.Mesh[] = [];
      asset.node.traverse((obj) => {
        if (obj instanceof THREE.Mesh && !obj.userData.isOutline) {
          obj.userData.pieceId = index;
          hitMeshes.push(obj);
        }
      });

      group.position.copy(asset.targetPosition);
      group.quaternion.copy(asset.targetQuaternion);
      this.puzzleRoot.add(group);

      return {
        id: index,
        name: asset.name,
        group,
        hitMeshes,
        targetPosition: asset.targetPosition,
        targetQuaternion: asset.targetQuaternion,
        placed: false,
        snapping: false,
        snapProgress: 0,
        snapStartPos: new THREE.Vector3(),
        snapStartQuat: new THREE.Quaternion(),
        rotAnimActive: false,
        rotAnimProgress: 0,
        rotStartQuat: new THREE.Quaternion(),
        rotEndQuat: new THREE.Quaternion(),
        homeScatterPos: new THREE.Vector3(),
      };
    });

    this.puzzleRoot.visible = false;
    this.showcaseRoot.visible = true;

    return {
      referenceModel: loaded.referenceModel,
      definition,
    };
  }

  private collectCelebrationMaterials(root: THREE.Object3D): void {
    this.windowGlowMats = [];
    this.treeStarMats = [];
    this.treeBulbMats = [];
    const seen = new Set<THREE.Material>();
    let bulbIdx = 0;

    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh && !obj.userData.isOutline) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (!(m instanceof THREE.MeshStandardMaterial) || seen.has(m)) continue;
          seen.add(m);
          if (m.name === 'WindowGlow') {
            m.emissive.setHex(0xff9a1f);
            m.emissiveIntensity = 0.28;
            this.windowGlowMats.push(m);
          } else if (m.name === 'TreeStarGlow') {
            m.emissive.setHex(0xffc324);
            m.emissiveIntensity = 0.18;
            this.treeStarMats.push(m);
          } else if (m.name.startsWith('TreeBulb')) {
            m.emissive.copy(m.color);
            m.emissiveIntensity = 0.08;
            this.treeBulbMats.push({ mat: m, phase: bulbIdx * 1.15 });
            bulbIdx++;
          }
        }
      }
    });
  }

  private clearCurrentModel(): void {
    this.selectPiece(null);
    while (this.puzzleRoot.children.length > 0) {
      this.puzzleRoot.remove(this.puzzleRoot.children[0]);
    }
    if (this.completeModel) {
      this.showcaseRoot.remove(this.completeModel);
    }
    this.pieces = [];
    this.completeModel = null;
    this.ghostGuide = null;
    this.windowGlowMats = [];
    this.treeStarMats = [];
    this.treeBulbMats = [];
    this.completionTriggered = false;
  }

  public setGuideVisible(visible: boolean): void {
    this.guideVisible = visible;
    if (this.ghostGuide && this.puzzleRoot.visible) {
      this.ghostGuide.visible = visible;
    }
  }

  public showTitleShowcase(): void {
    this.puzzleRoot.visible = false;
    this.showcaseRoot.visible = true;
    this.selectPiece(null);
  }

  public startPuzzle(): void {
    this.completionTriggered = false;
    this.showcaseRoot.visible = false;
    this.puzzleRoot.visible = true;
    if (this.ghostGuide) {
      this.ghostGuide.visible = this.guideVisible;
    }
    this.selectPiece(null);
    this.scatterPieces();
  }

  public showSeamlessShowcase(): void {
    this.selectPiece(null);
    this.puzzleRoot.visible = false;
    this.showcaseRoot.visible = true;
    if (this.ghostGuide) {
      this.ghostGuide.visible = false;
    }
  }

  public setWindowGlowActive(active: boolean): void {
    for (const m of this.windowGlowMats) {
      m.emissive.setHex(0xff9a1f);
      m.emissiveIntensity = active ? 2.15 : 0.28;
    }
    if (!active) {
      for (const m of this.treeStarMats) {
        m.emissiveIntensity = 0.18;
      }
      for (const item of this.treeBulbMats) {
        item.mat.emissiveIntensity = 0.08;
      }
      for (const light of this.showcaseGlowLights) {
        light.intensity = 0;
      }
    }
  }

  public updateCelebrationGlow(time: number, active: boolean, dt: number): void {
    if (!active) return;
    for (const m of this.treeStarMats) {
      m.emissiveIntensity = 1.35 + 0.4 * Math.sin(time * 3.6);
    }
    for (const item of this.treeBulbMats) {
      const tw = 0.9 + 0.95 * (0.5 + 0.5 * Math.sin(time * 3.2 + item.phase));
      item.mat.emissiveIntensity = tw;
    }
    const targetIntensities = [2.4, 2.1];
    this.showcaseGlowLights.forEach((light, i) => {
      light.intensity = THREE.MathUtils.lerp(light.intensity, targetIntensities[i] ?? 2.0, Math.min(1, dt * 3));
    });
  }

  private scatterPieces(): void {
    const count = this.pieces.length;
    if (count === 0) return;

    const innerR = this.activeModel?.scatterInnerRadius ?? 1.75;
    const outerR = this.activeModel?.scatterOuterRadius ?? 2.32;
    const innerH = this.activeModel?.scatterInnerHeight ?? 0.34;
    const outerH = this.activeModel?.scatterOuterHeight ?? 0.72;

    const euler = new THREE.Euler();
    const rotChoices = [
      [0, Math.PI * 0.5, 0],
      [0, -Math.PI * 0.5, 0],
      [0, Math.PI, 0],
      [Math.PI * 0.5, 0, 0],
      [-Math.PI * 0.5, Math.PI * 0.5, 0],
      [0, Math.PI * 0.5, Math.PI * 0.5],
      [Math.PI * 0.5, -Math.PI * 0.5, 0],
      [0, -Math.PI * 0.5, -Math.PI * 0.5],
      [0, Math.PI, Math.PI * 0.5],
      [-Math.PI * 0.5, 0, 0],
      [0, Math.PI * 0.5, -Math.PI * 0.5],
      [Math.PI * 0.5, Math.PI, 0],
    ];

    for (let i = 0; i < count; i++) {
      const piece = this.pieces[i];
      piece.placed = false;
      piece.snapping = false;
      piece.snapProgress = 0;
      piece.rotAnimActive = false;

      // Distribute cleanly into left & right semicircular wings around the central pedestal
      // so the central assembly space & ghost guide stay completely unobstructed
      const half = Math.ceil(count / 2);
      const isLeft = i < half;
      const sideIdx = isLeft ? i : i - half;
      const sideCount = isLeft ? half : count - half;
      const u = sideCount > 1 ? sideIdx / (sideCount - 1) : 0.5;
      const angle = isLeft
        ? THREE.MathUtils.lerp(Math.PI * 0.72, Math.PI * 1.28, u)
        : THREE.MathUtils.lerp(-Math.PI * 0.28, Math.PI * 0.28, u);
      const radius = sideIdx % 2 === 0 ? innerR : outerR;
      const height = sideIdx % 2 === 0 ? innerH : outerH;
      const pos = new THREE.Vector3(Math.cos(angle) * radius, height, Math.sin(angle) * radius);

      piece.homeScatterPos.copy(pos);
      piece.group.position.copy(pos);

      const rc = rotChoices[i % rotChoices.length];
      euler.set(rc[0], rc[1], rc[2]);
      piece.group.quaternion.setFromEuler(euler);
      this.setPieceEmissive(piece, 0x000000, 0);
    }
  }

  public getPlacedCount(): number {
    let n = 0;
    for (const p of this.pieces) {
      if (p.placed) n++;
    }
    return n;
  }

  public getRaycastTargets(): THREE.Mesh[] {
    const meshes: THREE.Mesh[] = [];
    for (const p of this.pieces) {
      if (!p.placed && !p.snapping) {
        meshes.push(...p.hitMeshes);
      }
    }
    return meshes;
  }

  public getPieceById(id: number): PuzzlePiece | null {
    return this.pieces[id] ?? null;
  }

  public selectPiece(piece: PuzzlePiece | null): void {
    if (this.selectedPiece === piece) return;
    if (this.selectedPiece && !this.selectedPiece.placed) {
      this.setPieceEmissive(this.selectedPiece, 0x000000, 0);
    }
    this.selectedPiece = piece && !piece.placed && !piece.snapping ? piece : null;
    if (this.selectedPiece) {
      this.setPieceEmissive(this.selectedPiece, 0xf2762b, 0.14);
    }
    this.callbacks.onSelectionChanged(this.selectedPiece ? this.selectedPiece.id : null);
  }

  private setPieceEmissive(piece: PuzzlePiece, hex: number, intensity: number): void {
    for (const mesh of piece.hitMeshes) {
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const m of mats) {
        if (m instanceof THREE.MeshStandardMaterial) {
          if (this.preserveEmissiveSet.has(m.name)) continue;
          m.emissive.setHex(hex);
          m.emissiveIntensity = intensity;
        }
      }
    }
  }

  public rotateSelectedStep(axis: 'x' | 'y' | 'z', angleRad: number): boolean {
    const p = this.selectedPiece;
    if (!p || p.placed || p.snapping) return false;
    const baseQuat = p.rotAnimActive ? p.rotEndQuat.clone() : p.group.quaternion.clone();
    const axisVec =
      axis === 'x'
        ? new THREE.Vector3(1, 0, 0)
        : axis === 'y'
        ? new THREE.Vector3(0, 1, 0)
        : new THREE.Vector3(0, 0, 1);
    const delta = new THREE.Quaternion().setFromAxisAngle(axisVec, angleRad);
    p.rotStartQuat.copy(p.group.quaternion);
    p.rotEndQuat.copy(delta).multiply(baseQuat).normalize();
    p.rotAnimProgress = 0;
    p.rotAnimActive = true;
    return true;
  }

  /**
   * Rotate the selected piece by 90° relative to the current camera view,
   * snapped to the nearest cardinal world axis so pieces remain aligned to the 90° grid.
   */
  public rotateSelectedCameraStep(
    dir: 'yaw_left' | 'yaw_right' | 'pitch' | 'roll',
    camera: THREE.Camera
  ): boolean {
    const p = this.selectedPiece;
    if (!p || p.placed || p.snapping) return false;

    const snapHorizontal = (v: THREE.Vector3): THREE.Vector3 => {
      if (Math.abs(v.x) >= Math.abs(v.z)) {
        return new THREE.Vector3(v.x >= 0 ? 1 : -1, 0, 0);
      }
      return new THREE.Vector3(0, 0, v.z >= 0 ? 1 : -1);
    };

    let axisVec: THREE.Vector3;
    let angleRad: number;

    if (dir === 'yaw_left') {
      axisVec = new THREE.Vector3(0, 1, 0);
      angleRad = -Math.PI / 2;
    } else if (dir === 'yaw_right') {
      axisVec = new THREE.Vector3(0, 1, 0);
      angleRad = Math.PI / 2;
    } else if (dir === 'pitch') {
      const camRight = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion);
      axisVec = snapHorizontal(camRight);
      angleRad = Math.PI / 2;
    } else {
      const camForward = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
      axisVec = snapHorizontal(camForward);
      angleRad = Math.PI / 2;
    }

    const baseQuat = p.rotAnimActive ? p.rotEndQuat.clone() : p.group.quaternion.clone();
    const delta = new THREE.Quaternion().setFromAxisAngle(axisVec, angleRad);
    p.rotStartQuat.copy(p.group.quaternion);
    p.rotEndQuat.copy(delta).multiply(baseQuat).normalize();
    p.rotAnimProgress = 0;
    p.rotAnimActive = true;
    return true;
  }

  public rotateSelectedFree(
    dx: number,
    dy: number,
    camera: THREE.Camera,
    sensitivity = 0.011
  ): void {
    const p = this.selectedPiece;
    if (!p || p.placed || p.snapping) return;
    p.rotAnimActive = false;

    const camRight = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion);
    const camUp = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion);
    const qYaw = new THREE.Quaternion().setFromAxisAngle(camUp, dx * sensitivity);
    const qPitch = new THREE.Quaternion().setFromAxisAngle(camRight, dy * sensitivity);
    p.group.quaternion.premultiply(qYaw).premultiply(qPitch).normalize();
  }

  public getProximityHint(piece: PuzzlePiece | null): ProximityHint {
    if (!piece || piece.placed || piece.snapping) return 'none';
    const posDist = piece.group.position.distanceTo(piece.targetPosition);
    const angleDist = piece.group.quaternion.angleTo(piece.targetQuaternion);
    if (posDist < this.snapPosRelease && angleDist < this.snapAngleRelease) {
      return 'ready';
    }
    if (posDist < 0.62 && angleDist >= this.snapAngleRelease) {
      return 'near_pos';
    }
    if (posDist < 1.1 && angleDist < this.snapAngleRelease) {
      return 'near_rot';
    }
    return 'none';
  }

  public trySnapPiece(piece: PuzzlePiece, liveDragging = false): boolean {
    if (piece.placed || piece.snapping) return false;
    const posDist = piece.group.position.distanceTo(piece.targetPosition);
    const angleDist = piece.group.quaternion.angleTo(piece.targetQuaternion);

    const posLimit = liveDragging ? this.snapPosLive : this.snapPosRelease;
    const angleLimit = liveDragging ? this.snapAngleLive : this.snapAngleRelease;

    if (posDist <= posLimit && angleDist <= angleLimit) {
      this.beginSnap(piece);
      return true;
    }
    return false;
  }

  public beginSnap(piece: PuzzlePiece): void {
    if (piece.placed || piece.snapping) return;
    piece.snapping = true;
    piece.snapProgress = 0;
    piece.rotAnimActive = false;
    piece.snapStartPos.copy(piece.group.position);
    piece.snapStartQuat.copy(piece.group.quaternion);
    if (this.selectedPiece === piece) {
      this.selectPiece(null);
    }
    this.setPieceEmissive(piece, 0x1d8a89, 0.35);
  }

  public snapNextPiece(): boolean {
    const next = this.pieces.find((p) => !p.placed && !p.snapping);
    if (!next) return false;
    this.beginSnap(next);
    return true;
  }

  public completeAllImmediately(): void {
    for (const p of this.pieces) {
      if (!p.placed) {
        p.placed = true;
        p.snapping = false;
        p.rotAnimActive = false;
        p.group.position.copy(p.targetPosition);
        p.group.quaternion.copy(p.targetQuaternion);
        this.setPieceEmissive(p, 0x000000, 0);
      }
    }
    this.selectPiece(null);
    if (!this.completionTriggered) {
      this.completionTriggered = true;
      this.callbacks.onAllCompleted();
    }
  }

  public update(dt: number): void {
    this.highlightTime += dt;

    for (const p of this.pieces) {
      if (p.rotAnimActive && !p.snapping && !p.placed) {
        p.rotAnimProgress = Math.min(1, p.rotAnimProgress + dt / 0.16);
        const ease = 1 - Math.pow(1 - p.rotAnimProgress, 3);
        p.group.quaternion.copy(p.rotStartQuat).slerp(p.rotEndQuat, ease);
        if (p.rotAnimProgress >= 1) {
          p.group.quaternion.copy(p.rotEndQuat);
          p.rotAnimActive = false;
          this.trySnapPiece(p, false);
        }
      }

      if (p.snapping) {
        p.snapProgress = Math.min(1, p.snapProgress + dt / 0.24);
        const ease = 1 - Math.pow(1 - p.snapProgress, 3);
        p.group.position.lerpVectors(p.snapStartPos, p.targetPosition, ease);
        p.group.quaternion.copy(p.snapStartQuat).slerp(p.targetQuaternion, ease);

        if (p.snapProgress >= 1) {
          p.group.position.copy(p.targetPosition);
          p.group.quaternion.copy(p.targetQuaternion);
          p.snapping = false;
          p.placed = true;
          this.setPieceEmissive(p, 0x000000, 0);

          const placed = this.getPlacedCount();
          this.callbacks.onPieceSnapped(placed, this.pieces.length, p.targetPosition);

          if (placed === this.pieces.length && !this.completionTriggered) {
            this.completionTriggered = true;
            this.callbacks.onAllCompleted();
          }
        }
      }
    }

    // Gentle pulse on selected piece highlight
    if (this.selectedPiece && !this.selectedPiece.snapping && !this.selectedPiece.placed) {
      const hint = this.getProximityHint(this.selectedPiece);
      const pulse = 0.12 + Math.sin(this.highlightTime * 5.0) * 0.05;
      if (hint === 'ready') {
        this.setPieceEmissive(this.selectedPiece, 0x1e8a52, 0.28 + pulse * 0.5);
      } else {
        this.setPieceEmissive(this.selectedPiece, 0xf0b429, pulse);
      }
    }
  }
}
