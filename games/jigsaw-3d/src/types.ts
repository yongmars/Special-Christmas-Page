import * as THREE from 'three';

export type GameScreen = 'title' | 'playing' | 'gameover';
export type GameMode = 'title' | 'playing' | 'showcase';
export type ManipMode = 'move' | 'rotate';
export type ProximityHint = 'none' | 'near_pos' | 'near_rot' | 'ready';

export interface PuzzlePiece {
  id: number;
  name: string;
  group: THREE.Group;
  hitMeshes: THREE.Mesh[];
  targetPosition: THREE.Vector3;
  targetQuaternion: THREE.Quaternion;
  placed: boolean;
  snapping: boolean;
  snapProgress: number;
  snapStartPos: THREE.Vector3;
  snapStartQuat: THREE.Quaternion;
  rotAnimActive: boolean;
  rotAnimProgress: number;
  rotStartQuat: THREE.Quaternion;
  rotEndQuat: THREE.Quaternion;
  homeScatterPos: THREE.Vector3;
}

export interface GameStateSnapshot {
  screen: GameScreen;
  mode: GameMode;
  modelId: string;
  score: number;
  lives: number;
  placedCount: number;
  totalPieces: number;
  selectedPieceId: number | null;
  manipMode: ManipMode;
  refVisible: boolean;
  guideVisible: boolean;
  muted: boolean;
  audio?: {
    ctxState: string;
    bgmLoaded: boolean;
    bgmPlaying: boolean;
    sfxLoadedCount: number;
    userInteracted: boolean;
  };
  autoSpin: boolean;
  elapsedSeconds: number;
  player: {
    x: number;
    y: number;
    z: number;
  };
}

export interface GameHandle {
  state: GameStateSnapshot;
  sim(seconds: number): void;
  pause(): void;
  resume(): void;
  startGame(): void;
  snapNextPiece(): boolean;
  completeAll(): void;
  toggleReference(force?: boolean): void;
  resetPuzzle(): void;
}

declare global {
  interface Window {
    game?: GameHandle;
  }
}
