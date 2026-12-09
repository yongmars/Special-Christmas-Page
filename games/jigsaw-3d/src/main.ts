import * as THREE from 'three';
import { AudioManager } from './audio';
import { getDefaultPuzzleModel } from './models/catalog';
import { loadPrefs, savePrefs } from './platform';
import { PuzzleManager } from './puzzle';
import { StudioScene } from './scene';
import type { GameMode, GameStateSnapshot, ManipMode, PuzzlePiece } from './types';

class TailCatPuzzleApp {
  private readonly canvas = document.getElementById('game-canvas') as HTMLCanvasElement;
  private readonly refCanvas = document.getElementById('ref-canvas') as HTMLCanvasElement;
  private readonly titleOverlay = document.getElementById('title-overlay') as HTMLDivElement;
  private readonly hudOverlay = document.getElementById('hud-overlay') as HTMLDivElement;
  private readonly progressCard = document.getElementById('progress-card') as HTMLDivElement;
  private readonly hudCount = document.getElementById('hud-count') as HTMLSpanElement;
  private readonly progressFill = document.getElementById('progress-fill') as HTMLDivElement;
  private readonly showcaseBanner = document.getElementById('showcase-banner') as HTMLDivElement;
  private readonly statusToast = document.getElementById('status-toast') as HTMLDivElement;
  private readonly refPanel = document.getElementById('ref-panel') as HTMLDivElement;
  private readonly pieceControls = document.getElementById('piece-controls') as HTMLDivElement;
  private readonly showcaseControls = document.getElementById('showcase-controls') as HTMLDivElement;
  private readonly controlsHint = document.getElementById('controls-hint') as HTMLDivElement;

  private readonly btnStart = document.getElementById('btn-start') as HTMLButtonElement;
  private readonly btnRef = document.getElementById('btn-ref') as HTMLButtonElement;
  private readonly btnRefClose = document.getElementById('btn-ref-close') as HTMLButtonElement;
  private readonly btnGuide = document.getElementById('btn-guide') as HTMLButtonElement;
  private readonly btnReset = document.getElementById('btn-reset') as HTMLButtonElement;
  private readonly btnCamReset = document.getElementById('btn-cam-reset') as HTMLButtonElement;
  private readonly btnMute = document.getElementById('btn-mute') as HTMLButtonElement;
  private readonly btnModeMove = document.getElementById('btn-mode-move') as HTMLButtonElement;
  private readonly btnModeRotate = document.getElementById('btn-mode-rotate') as HTMLButtonElement;
  private readonly btnRotY = document.getElementById('btn-rot-y') as HTMLButtonElement;
  private readonly btnRotX = document.getElementById('btn-rot-x') as HTMLButtonElement;
  private readonly btnRotZ = document.getElementById('btn-rot-z') as HTMLButtonElement;
  private readonly btnAutoSpin = document.getElementById('btn-auto-spin') as HTMLButtonElement;
  private readonly btnHideUi = document.getElementById('btn-hide-ui') as HTMLButtonElement;
  private readonly btnShowUi = document.getElementById('btn-show-ui') as HTMLButtonElement;
  private readonly btnReplay = document.getElementById('btn-replay') as HTMLButtonElement;

  private readonly studio: StudioScene;
  private readonly audio = new AudioManager();
  private readonly puzzle: PuzzleManager;
  private readonly timer = new THREE.Timer();
  private readonly raycaster = new THREE.Raycaster();
  private readonly pointerNdc = new THREE.Vector2();

  private mode: GameMode = 'title';
  private manipMode: ManipMode = 'move';
  private refVisible = false;
  private guideVisible = true;
  private autoSpin = true;
  private uiHiddenInShowcase = false;
  private paused = false;
  private elapsedSeconds = 0;
  private celebrationTime = 0;
  private bestTimeSeconds: number | null = null;
  private ready = false;
  private toastTimeoutId: number | null = null;

  // Pointer drag state
  private activePointerId: number | null = null;
  private dragAction: 'none' | 'move_piece' | 'rotate_piece' = 'none';
  private dragPlane = new THREE.Plane();
  private dragOffset = new THREE.Vector3();
  private dragIntersect = new THREE.Vector3();
  private lastPointerX = 0;
  private lastPointerY = 0;

  // Showcase transition timer (brief celebration before seamless swap)
  private pendingShowcaseSwap = false;
  private showcaseSwapTimer = 0;

  constructor() {
    this.studio = new StudioScene(this.canvas);
    this.puzzle = new PuzzleManager(this.studio.scene, {
      onPieceSnapped: (placed, total, pos) => this.handlePieceSnapped(placed, total, pos),
      onAllCompleted: () => this.handleAllCompleted(),
      onSelectionChanged: (id) => this.handleSelectionChanged(id),
    });

    this.bindUI();
    this.bindInput();
    this.registerGameHandle();
    const prefs = loadPrefs();
    this.bestTimeSeconds = prefs.bestTimeSeconds;
    this.audio.setMuted(prefs.muted);
    this.updateMuteButton();
    void this.boot().catch(() => showStartupError(
      'ゲームを読み込めませんでした。ページを再読み込みしてください。',
    ));
  }

  private async boot(): Promise<void> {
    const modelDef = getDefaultPuzzleModel();
    const { referenceModel, definition } = await this.puzzle.loadModel(modelDef);
    this.studio.setFocusY(definition.cameraFocusY);
    this.studio.initReferencePreview(this.refCanvas, referenceModel);
    this.puzzle.showTitleShowcase();
    this.studio.resetCamera('title');
    this.ready = true;
    this.btnStart.disabled = false;
    this.updateHud();
    this.animate(0);
  }

  private bindUI(): void {
    const unlock = () => this.audio.unlock();
    const gestureEvents: Array<keyof WindowEventMap> = [
      'pointerdown',
      'pointerup',
      'click',
      'touchstart',
      'touchend',
      'keydown',
    ];
    for (const ev of gestureEvents) {
      window.addEventListener(ev, unlock, { passive: true, capture: true });
    }

    this.btnStart.addEventListener('click', () => {
      this.audio.unlock();
      this.audio.play('ui');
      this.startGame();
    });

    this.btnRef.addEventListener('click', () => {
      this.audio.play('ui');
      this.toggleReference();
    });

    this.btnRefClose.addEventListener('click', () => {
      this.audio.play('ui');
      this.toggleReference(false);
    });

    this.btnGuide.addEventListener('click', () => {
      this.audio.play('ui');
      this.guideVisible = !this.guideVisible;
      this.puzzle.setGuideVisible(this.guideVisible);
      this.btnGuide.classList.toggle('active', this.guideVisible);
      this.syncStateHandle();
    });

    this.btnReset.addEventListener('click', () => {
      this.audio.play('ui');
      this.startGame();
      this.showToast('パズルをリセットしました', false, 1200);
    });

    this.btnCamReset.addEventListener('click', () => {
      this.audio.play('ui');
      this.studio.resetCamera(this.mode === 'showcase' ? 'showcase' : 'playing');
    });

    this.btnMute.addEventListener('click', () => {
      this.audio.unlock();
      const nextMuted = !this.audio.isMuted();
      this.audio.setMuted(nextMuted);
      if (!nextMuted) this.audio.play('ui');
      this.updateMuteButton();
      savePrefs({ muted: nextMuted, bestTimeSeconds: this.bestTimeSeconds });
      this.syncStateHandle();
    });

    this.btnModeMove.addEventListener('click', () => {
      this.audio.play('ui');
      this.setManipMode('move');
    });

    this.btnModeRotate.addEventListener('click', () => {
      this.audio.play('ui');
      this.setManipMode('rotate');
    });

    this.btnRotY.addEventListener('click', () => this.stepRotate('y', Math.PI / 2));
    this.btnRotX.addEventListener('click', () => this.stepRotate('x', Math.PI / 2));
    this.btnRotZ.addEventListener('click', () => this.stepRotate('z', Math.PI / 2));

    this.btnAutoSpin.addEventListener('click', () => {
      this.audio.play('ui');
      this.autoSpin = !this.autoSpin;
      this.btnAutoSpin.classList.toggle('active', this.autoSpin);
      this.btnAutoSpin.textContent = this.autoSpin ? '自動回転 ON' : '自動回転 OFF';
      this.syncStateHandle();
    });

    this.btnHideUi.addEventListener('click', () => {
      this.audio.play('ui');
      this.uiHiddenInShowcase = true;
      this.hudOverlay.classList.add('hidden');
      this.btnShowUi.classList.remove('hidden');
    });

    this.btnShowUi.addEventListener('click', () => {
      this.audio.play('ui');
      this.uiHiddenInShowcase = false;
      this.hudOverlay.classList.remove('hidden');
      this.btnShowUi.classList.add('hidden');
    });

    this.btnReplay.addEventListener('click', () => {
      this.audio.play('ui');
      this.startGame();
    });

    window.addEventListener('resize', () => {
      this.studio.resize();
      if (this.refVisible) {
        this.studio.resizeReferencePreview(this.refCanvas);
      }
    });
  }

  private bindInput(): void {
    this.canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    this.canvas.addEventListener('pointerdown', (e) => {
      if (this.mode !== 'playing' || this.paused) return;
      if (this.activePointerId !== null) return;

      const hitPiece = this.pickPiece(e.clientX, e.clientY);

      // Right-click drag anywhere while a piece is selected (or right-clicking a piece) rotates it
      if (e.button === 2) {
        const target = hitPiece ?? this.puzzle.selectedPiece;
        if (target && !target.placed && !target.snapping) {
          this.puzzle.selectPiece(target);
          this.beginRotateDrag(e);
        }
        return;
      }

      // Left-click / touch
      if (hitPiece) {
        this.puzzle.selectPiece(hitPiece);
        this.audio.play('pickup');
        if (this.manipMode === 'rotate') {
          this.beginRotateDrag(e);
        } else {
          this.beginMoveDrag(e, hitPiece);
        }
      } else if (this.manipMode === 'rotate' && this.puzzle.selectedPiece) {
        // Keep 360° camera orbit & pinch-zoom always accessible on background drags
        this.studio.controls.enabled = true;
      }
    });

    this.canvas.addEventListener('pointermove', (e) => {
      if (this.mode !== 'playing' || this.paused) return;
      if (e.pointerId !== this.activePointerId) return;

      if (this.dragAction === 'move_piece' && this.puzzle.selectedPiece) {
        this.updateMoveDrag(e, this.puzzle.selectedPiece);
      } else if (this.dragAction === 'rotate_piece' && this.puzzle.selectedPiece) {
        const dx = e.clientX - this.lastPointerX;
        const dy = e.clientY - this.lastPointerY;
        this.lastPointerX = e.clientX;
        this.lastPointerY = e.clientY;
        this.puzzle.rotateSelectedFree(dx, dy, this.studio.camera);
        this.updateProximityFeedback();
      }
    });

    const endPointer = (e: PointerEvent) => {
      if (e.pointerId !== this.activePointerId) return;
      const piece = this.puzzle.selectedPiece;
      const wasDragging = this.dragAction !== 'none';
      this.activePointerId = null;
      this.dragAction = 'none';
      this.studio.controls.enabled = true;
      if (this.canvas.hasPointerCapture(e.pointerId)) {
        this.canvas.releasePointerCapture(e.pointerId);
      }
      if (wasDragging && piece) {
        const snapped = this.puzzle.trySnapPiece(piece, false);
        if (!snapped) {
          this.updateProximityFeedback();
        }
      }
    };

    this.canvas.addEventListener('pointerup', endPointer);
    this.canvas.addEventListener('pointercancel', endPointer);

    // Mouse wheel while dragging a piece adjusts depth along camera forward;
    // otherwise OrbitControls handles camera zoom in/out smoothly
    this.canvas.addEventListener(
      'wheel',
      (e) => {
        if (this.mode === 'playing' && this.dragAction === 'move_piece' && this.puzzle.selectedPiece) {
          e.preventDefault();
          const forward = new THREE.Vector3();
          this.studio.camera.getWorldDirection(forward);
          const delta = Math.sign(e.deltaY) * 0.14;
          this.puzzle.selectedPiece.group.position.addScaledVector(forward, delta);
          this.dragPlane.setFromNormalAndCoplanarPoint(
            forward.clone().negate(),
            this.puzzle.selectedPiece.group.position
          );
        }
      },
      { passive: false }
    );

    // Keyboard shortcuts for PC convenience (piece rotation + camera zoom)
    window.addEventListener('keydown', (e) => {
      if (this.mode === 'title' && (e.code === 'Enter' || e.code === 'Space')) {
        if (e.target instanceof HTMLElement && e.target.closest('a, button')) return;
        if (!this.ready) return;
        e.preventDefault();
        this.audio.unlock();
        this.audio.play('ui');
        this.startGame();
        return;
      }
      if (this.paused) return;

      if (e.key === '+' || e.key === '=' || e.code === 'NumpadAdd') {
        this.studio.zoomBy(0.88);
        return;
      }
      if (e.key === '-' || e.key === '_' || e.code === 'NumpadSubtract') {
        this.studio.zoomBy(1.14);
        return;
      }

      if (this.mode !== 'playing') return;
      if (e.code === 'KeyQ' || e.code === 'ArrowLeft') {
        this.stepRotate('y', Math.PI / 2);
      } else if (e.code === 'KeyE' || e.code === 'ArrowRight') {
        this.stepRotate('y', -Math.PI / 2);
      } else if (e.code === 'KeyW' || e.code === 'ArrowUp') {
        this.stepRotate('x', -Math.PI / 2);
      } else if (e.code === 'KeyS' || e.code === 'ArrowDown') {
        this.stepRotate('x', Math.PI / 2);
      } else if (e.code === 'KeyR') {
        this.stepRotate('z', Math.PI / 2);
      } else if (e.code === 'Space') {
        e.preventDefault();
        this.studio.resetCamera('playing');
      }
    });
  }

  private pickPiece(clientX: number, clientY: number): PuzzlePiece | null {
    const rect = this.canvas.getBoundingClientRect();
    this.pointerNdc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNdc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNdc, this.studio.camera);

    const hits = this.raycaster.intersectObjects(this.puzzle.getRaycastTargets(), false);
    if (hits.length === 0) return null;
    const pieceId = hits[0].object.userData.pieceId as number | undefined;
    if (pieceId === undefined) return null;
    return this.puzzle.getPieceById(pieceId);
  }

  private beginMoveDrag(e: PointerEvent, piece: PuzzlePiece): void {
    this.activePointerId = e.pointerId;
    this.dragAction = 'move_piece';
    this.studio.controls.enabled = false;
    this.canvas.setPointerCapture(e.pointerId);

    const camDir = new THREE.Vector3();
    this.studio.camera.getWorldDirection(camDir);
    this.dragPlane.setFromNormalAndCoplanarPoint(camDir.negate(), piece.group.position);

    const rect = this.canvas.getBoundingClientRect();
    this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNdc, this.studio.camera);
    if (this.raycaster.ray.intersectPlane(this.dragPlane, this.dragIntersect)) {
      this.dragOffset.copy(piece.group.position).sub(this.dragIntersect);
    } else {
      this.dragOffset.set(0, 0, 0);
    }
  }

  private updateMoveDrag(e: PointerEvent, piece: PuzzlePiece): void {
    const rect = this.canvas.getBoundingClientRect();
    this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNdc, this.studio.camera);

    // Smart magnetic depth assist so 2D screen dragging aligns 3D depth effortlessly
    const distToTargetRay = this.raycaster.ray.distanceToPoint(piece.targetPosition);
    if (distToTargetRay < 0.65) {
      const camDir = new THREE.Vector3();
      this.studio.camera.getWorldDirection(camDir);
      const targetPlane = new THREE.Plane().setFromNormalAndCoplanarPoint(
        camDir.negate(),
        piece.targetPosition
      );
      this.dragPlane.constant = THREE.MathUtils.lerp(this.dragPlane.constant, targetPlane.constant, 0.28);
    }

    if (this.raycaster.ray.intersectPlane(this.dragPlane, this.dragIntersect)) {
      const nextPos = this.dragIntersect.add(this.dragOffset);
      nextPos.y = THREE.MathUtils.clamp(nextPos.y, 0.12, 2.35);
      const horizSq = nextPos.x * nextPos.x + nextPos.z * nextPos.z;
      if (horizSq > 3.95 * 3.95) {
        const scale = 3.95 / Math.sqrt(horizSq);
        nextPos.x *= scale;
        nextPos.z *= scale;
      }
      piece.group.position.copy(nextPos);
    }

    if (this.puzzle.trySnapPiece(piece, true)) {
      this.activePointerId = null;
      this.dragAction = 'none';
      this.studio.controls.enabled = true;
      return;
    }
    this.updateProximityFeedback();
  }

  private beginRotateDrag(e: PointerEvent): void {
    this.activePointerId = e.pointerId;
    this.dragAction = 'rotate_piece';
    this.studio.controls.enabled = false;
    this.lastPointerX = e.clientX;
    this.lastPointerY = e.clientY;
    this.canvas.setPointerCapture(e.pointerId);
  }

  private stepRotate(axis: 'x' | 'y' | 'z', angle: number): void {
    if (this.puzzle.rotateSelectedStep(axis, angle)) {
      this.audio.play('rotate');
    }
  }

  private setManipMode(next: ManipMode): void {
    this.manipMode = next;
    this.btnModeMove.classList.toggle('active', next === 'move');
    this.btnModeRotate.classList.toggle('active', next === 'rotate');
    this.syncStateHandle();
  }

  private updateProximityFeedback(): void {
    const hint = this.puzzle.getProximityHint(this.puzzle.selectedPiece);
    if (hint === 'ready') {
      this.showToast('ぴったり！ 離すと吸着します', true, 1200);
    } else if (hint === 'near_pos') {
      this.showToast('位置は近いよ！ ピースを回転してみよう', false, 1400);
    }
  }

  private showToast(text: string, glow = false, durationMs = 1500): void {
    this.statusToast.textContent = text;
    this.statusToast.classList.toggle('snap-glow', glow);
    this.statusToast.classList.remove('hidden');
    if (this.toastTimeoutId !== null) {
      window.clearTimeout(this.toastTimeoutId);
    }
    this.toastTimeoutId = window.setTimeout(() => {
      this.statusToast.classList.add('hidden');
      this.toastTimeoutId = null;
    }, durationMs);
  }

  private handlePieceSnapped(placed: number, total: number, pos: THREE.Vector3): void {
    this.audio.play('snap');
    this.studio.emitSparkles(pos, 20, 1.5);
    this.updateHud();
    if (placed < total) {
      this.showToast(`カチッ！ ピース装着 (${placed} / ${total})`, true, 1300);
    }
    this.syncStateHandle();
  }

  private handleAllCompleted(): void {
    this.audio.play('complete');
    const fy = this.puzzle.activeModel?.cameraFocusY ?? 0.78;
    this.studio.emitSparkles(new THREE.Vector3(0, fy + 0.15, 0), 46, 2.3);
    this.studio.emitSparkles(new THREE.Vector3(0.35, fy + 0.45, 0.25), 24, 1.8);
    this.studio.emitSparkles(new THREE.Vector3(-0.35, fy - 0.15, -0.2), 24, 1.8);

    if (this.bestTimeSeconds === null || this.elapsedSeconds < this.bestTimeSeconds) {
      this.bestTimeSeconds = Math.round(this.elapsedSeconds);
      savePrefs({ muted: this.audio.isMuted(), bestTimeSeconds: this.bestTimeSeconds });
    }

    this.pendingShowcaseSwap = true;
    this.showcaseSwapTimer = 0.45;
  }

  private enterShowcaseMode(): void {
    this.pendingShowcaseSwap = false;
    this.mode = 'showcase';
    this.refVisible = false;
    this.uiHiddenInShowcase = false;
    this.puzzle.showSeamlessShowcase();
    this.puzzle.setWindowGlowActive(true);
    this.studio.setCelebrationActive(true);
    this.studio.resetCamera('showcase');
    this.puzzle.showcaseRoot.rotation.set(0, 0, 0);
    this.updateHud();
    this.showToast('完成おめでとう！ Merry Christmas！', true, 3200);
    this.syncStateHandle();
  }

  private handleSelectionChanged(pieceId: number | null): void {
    if (this.mode === 'playing') {
      this.pieceControls.classList.toggle('hidden', pieceId === null);
    }
    this.syncStateHandle();
  }

  public startGame(): void {
    if (!this.ready) return;
    this.mode = 'playing';
    this.elapsedSeconds = 0;
    this.pendingShowcaseSwap = false;
    this.uiHiddenInShowcase = false;
    this.setManipMode('move');
    this.studio.setCelebrationActive(false);
    this.puzzle.setWindowGlowActive(false);
    this.puzzle.startPuzzle();
    this.studio.resetCamera('playing');
    this.btnShowUi.classList.add('hidden');
    this.updateHud();
    this.syncStateHandle();
  }

  public toggleReference(force?: boolean): void {
    this.refVisible = force !== undefined ? force : !this.refVisible;
    this.refPanel.classList.toggle('hidden', !this.refVisible);
    this.btnRef.classList.toggle('active', this.refVisible);
    if (this.refVisible) {
      this.studio.resizeReferencePreview(this.refCanvas);
    }
    this.syncStateHandle();
  }

  private updateMuteButton(): void {
    const muted = this.audio.isMuted();
    this.btnMute.textContent = muted ? 'BGM OFF' : 'BGM ON';
    this.btnMute.classList.toggle('active', !muted);
  }

  private updateHud(): void {
    const isTitle = this.mode === 'title';
    const isPlaying = this.mode === 'playing';
    const isShowcase = this.mode === 'showcase';

    this.titleOverlay.classList.toggle('hidden', !isTitle);
    this.hudOverlay.classList.toggle('hidden', isTitle || this.uiHiddenInShowcase);

    this.progressCard.classList.toggle('hidden', !isPlaying);
    this.showcaseBanner.classList.toggle('hidden', !isShowcase);
    this.btnRef.classList.toggle('hidden', !isPlaying);
    this.btnGuide.classList.toggle('hidden', !isPlaying);
    this.btnReset.classList.toggle('hidden', !isPlaying);
    this.refPanel.classList.toggle('hidden', !isPlaying || !this.refVisible);
    this.pieceControls.classList.toggle('hidden', !isPlaying || !this.puzzle.selectedPiece);
    this.showcaseControls.classList.toggle('hidden', !isShowcase);
    this.controlsHint.classList.toggle('hidden', !isPlaying);

    const placed = this.puzzle.getPlacedCount();
    const total = Math.max(1, this.puzzle.pieces.length || 12);
    this.hudCount.textContent = `${placed} / ${total}`;
    this.progressFill.style.width = `${(placed / total) * 100}%`;
  }

  private stepSimulation(dt: number): void {
    if (this.paused) return;

    if (this.mode === 'title') {
      this.puzzle.showcaseRoot.rotation.y += dt * 0.42;
    } else if (this.mode === 'playing') {
      this.elapsedSeconds += dt;
      this.puzzle.update(dt);
      if (this.pendingShowcaseSwap) {
        this.showcaseSwapTimer -= dt;
        if (this.showcaseSwapTimer <= 0) {
          this.enterShowcaseMode();
        }
      }
    } else if (this.mode === 'showcase') {
      if (this.autoSpin) {
        this.puzzle.showcaseRoot.rotation.y += dt * 0.45;
      }
    }

    const selPos =
      this.mode === 'playing' && this.puzzle.selectedPiece
        ? this.puzzle.selectedPiece.group.position
        : null;
    this.celebrationTime += dt;
    this.puzzle.updateCelebrationGlow(this.celebrationTime, this.mode === 'showcase', dt);
    this.studio.updateEffects(dt, selPos, this.manipMode === 'rotate');
    this.syncStateHandle();
  }

  private animate = (time: number): void => {
    requestAnimationFrame(this.animate);
    this.timer.update(time);
    const dt = Math.min(this.timer.getDelta(), 0.05);

    this.stepSimulation(dt);
    this.studio.render();
    this.studio.renderReferencePreview(dt, this.mode === 'playing' && this.refVisible);
  };

  private buildStateSnapshot(): GameStateSnapshot {
    const placed = this.puzzle.getPlacedCount();
    const total = this.puzzle.pieces.length || 12;
    const screen =
      this.mode === 'title' ? 'title' : this.mode === 'playing' ? 'playing' : 'gameover';
    return {
      screen,
      mode: this.mode,
      modelId: this.puzzle.activeModel?.id ?? 'unknown',
      score: placed * 100,
      lives: 1,
      placedCount: placed,
      totalPieces: total,
      selectedPieceId: this.puzzle.selectedPiece ? this.puzzle.selectedPiece.id : null,
      manipMode: this.manipMode,
      refVisible: this.refVisible,
      guideVisible: this.guideVisible,
      muted: this.audio.isMuted(),
      audio: this.audio.getStatus(),
      autoSpin: this.autoSpin,
      elapsedSeconds: Number(this.elapsedSeconds.toFixed(2)),
      player: {
        x: Number(this.studio.camera.position.x.toFixed(2)),
        y: Number(this.studio.camera.position.y.toFixed(2)),
        z: Number(this.studio.camera.position.z.toFixed(2)),
      },
    };
  }

  private syncStateHandle(): void {
    if (window.game) {
      window.game.state = this.buildStateSnapshot();
    }
  }

  private registerGameHandle(): void {
    window.game = {
      state: this.buildStateSnapshot(),
      sim: (seconds: number) => {
        const steps = Math.max(1, Math.ceil(seconds / (1 / 60)));
        const stepDt = seconds / steps;
        for (let i = 0; i < steps; i++) {
          this.stepSimulation(stepDt);
        }
        this.studio.render();
      },
      pause: () => {
        this.paused = true;
      },
      resume: () => {
        this.paused = false;
      },
      startGame: () => {
        this.startGame();
      },
      snapNextPiece: () => {
        if (this.mode !== 'playing') return false;
        return this.puzzle.snapNextPiece();
      },
      completeAll: () => {
        if (this.mode !== 'playing') this.startGame();
        this.puzzle.completeAllImmediately();
        this.enterShowcaseMode();
      },
      toggleReference: (force?: boolean) => {
        this.toggleReference(force);
      },
      resetPuzzle: () => {
        this.startGame();
      },
    };
  }
}

function showStartupError(message: string): void {
  const error = document.getElementById('game-error')!;
  error.textContent = message;
  error.classList.remove('hidden');
}

try {
  new TailCatPuzzleApp();
} catch {
  showStartupError('3D表示を開始できませんでした。WebGL 2に対応したブラウザーで開いてください。');
}
