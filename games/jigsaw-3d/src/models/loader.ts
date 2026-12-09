import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { attachAnimeOutlines } from '../scene';
import type { PuzzleModelDefinition } from './catalog';

export interface LoadedPieceAsset {
  name: string;
  node: THREE.Object3D;
  targetPosition: THREE.Vector3;
  targetQuaternion: THREE.Quaternion;
}

export interface LoadedPuzzleModel {
  definition: PuzzleModelDefinition;
  completeModel: THREE.Object3D;
  ghostGuide: THREE.Object3D;
  referenceModel: THREE.Object3D;
  pieces: LoadedPieceAsset[];
  bounds: THREE.Box3;
  center: THREE.Vector3;
}

/**
 * Generic 3D Puzzle Model Loader.
 * Loads any `PuzzleModelDefinition` (complete figure + Voronoi-sliced pieces)
 * and produces standardized scene objects for the model-agnostic PuzzleManager.
 */
export class PuzzleModelLoader {
  private readonly loader = new GLTFLoader();

  public async load(definition: PuzzleModelDefinition): Promise<LoadedPuzzleModel> {
    const [completeGltf, piecesGltf] = await Promise.all([
      this.loader.loadAsync(definition.completeUrl),
      this.loader.loadAsync(definition.piecesUrl),
    ]);

    // 1. Prepare seamless complete figure
    const completeModel = completeGltf.scene;
    this.prepareMaterialsAndShadows(completeModel, definition);
    if (definition.outlineThickness > 0) {
      attachAnimeOutlines(completeModel, definition.outlineThickness);
    }

    const bounds = new THREE.Box3().setFromObject(completeModel);
    const center = new THREE.Vector3();
    bounds.getCenter(center);

    // 2. Build translucent ghost assembly guide
    const ghostGuide = completeGltf.scene.clone(true);
    const ghostMat = new THREE.MeshStandardMaterial({
      color: definition.ghostColor,
      emissive: definition.ghostColor,
      emissiveIntensity: 0.14,
      roughness: 0.78,
      transparent: true,
      opacity: 0.16,
      depthWrite: false,
    });
    ghostGuide.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        if (obj.userData.isOutline) {
          obj.visible = false;
        } else {
          obj.material = ghostMat;
          obj.castShadow = false;
          obj.receiveShadow = false;
          obj.raycast = () => {};
        }
      }
    });
    ghostGuide.visible = false;

    // 3. Build clean reference preview clone
    const referenceModel = completeModel.clone(true);

    // 4. Extract Voronoi-sliced pieces
    const rawNodes: THREE.Object3D[] = [];
    for (const child of piecesGltf.scene.children) {
      if (child.name.startsWith(definition.pieceNamePrefix)) {
        rawNodes.push(child);
      }
    }
    rawNodes.sort((a, b) => a.name.localeCompare(b.name));

    const pieces: LoadedPieceAsset[] = rawNodes.map((node) => {
      const targetPosition = node.position.clone();
      const targetQuaternion = node.quaternion.clone();
      node.position.set(0, 0, 0);
      node.quaternion.identity();
      this.prepareMaterialsAndShadows(node, definition);
      if (definition.outlineThickness > 0) {
        attachAnimeOutlines(node, definition.outlineThickness * 0.8);
      }
      return {
        name: node.name,
        node,
        targetPosition,
        targetQuaternion,
      };
    });

    return {
      definition,
      completeModel,
      ghostGuide,
      referenceModel,
      pieces,
      bounds,
      center,
    };
  }

  private prepareMaterialsAndShadows(root: THREE.Object3D, definition: PuzzleModelDefinition): void {
    const preserveSet = new Set(definition.preserveEmissiveMaterials);
    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh && !obj.userData.isOutline) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m) => this.cloneMatteMaterial(m, preserveSet));
        } else if (obj.material) {
          obj.material = this.cloneMatteMaterial(obj.material, preserveSet);
        }
      }
    });
  }

  private static readonly GLOSSY_CANDY_MATERIALS = new Set([
    'Chocolate',
    'MilkChocolate',
    'StrawberryIcing',
    'RoofRed',
    'WhiteIcing',
    'GoldCandy',
    'CandyPink',
    'CandyMint',
    'CandyBlue',
    'CandyOrange',
    'CandyPurple',
  ]);

  private cloneMatteMaterial(mat: THREE.Material, preserveSet: Set<string>): THREE.Material {
    const cloned = mat.clone();
    if (cloned instanceof THREE.MeshStandardMaterial) {
      if (cloned.name === 'MatteInterior') {
        cloned.color.setHex(0xe8d0ae);
        cloned.roughness = 0.88;
        cloned.metalness = 0.0;
      } else if (PuzzleModelLoader.GLOSSY_CANDY_MATERIALS.has(cloned.name)) {
        cloned.roughness = Math.max(cloned.roughness, 0.34);
        cloned.metalness = 0.0;
      } else if (!preserveSet.has(cloned.name) && cloned.name !== 'EyePupil') {
        cloned.roughness = Math.max(cloned.roughness, 0.74);
        cloned.metalness = 0.0;
      }
    }
    return cloned;
  }
}
