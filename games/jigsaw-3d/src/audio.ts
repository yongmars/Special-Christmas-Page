export type SfxName = 'pickup' | 'rotate' | 'snap' | 'complete' | 'ui';

export interface AudioStatus {
  ctxState: AudioContextState | 'uninitialized';
  bgmLoaded: boolean;
  bgmPlaying: boolean;
  sfxLoadedCount: number;
  muted: boolean;
  userInteracted: boolean;
}

const BGM_URL = 'assets/audio/bgm_christmas.mp3';
const BGM_GAIN = 0.48;

const SFX_URLS: Record<SfxName, string> = {
  pickup: 'assets/audio/sfx_pickup.wav',
  rotate: 'assets/audio/sfx_rotate.wav',
  snap: 'assets/audio/sfx_snap.wav',
  complete: 'assets/audio/sfx_complete.wav',
  ui: 'assets/audio/sfx_ui.wav',
};

const SFX_GAINS: Record<SfxName, number> = {
  pickup: 0.70,
  rotate: 0.65,
  snap: 0.80,
  complete: 0.85,
  ui: 0.70,
};

export class AudioManager {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private bgmGain: GainNode | null = null;
  private sfxGain: GainNode | null = null;

  private rawBgmPromise: Promise<ArrayBuffer | null>;
  private rawSfxPromises = new Map<SfxName, Promise<ArrayBuffer | null>>();

  private bgmBuffer: AudioBuffer | null = null;
  private bgmSource: AudioBufferSourceNode | null = null;
  private bgmDecodingStarted = false;
  private bgmDecodeFailed = false;
  private bgmFallback: HTMLAudioElement | null = null;

  private buffers = new Map<SfxName, AudioBuffer>();
  private sfxDecodePromises = new Map<SfxName, Promise<AudioBuffer | null>>();
  private sfxDecodingStarted = false;

  private userInteracted = false;
  private silentPulseSent = false;
  private muted = false;

  constructor() {
    // Pre-fetch raw audio bytes immediately so decoding is near-instant on first user gesture
    this.rawBgmPromise = this.fetchArrayBuffer(BGM_URL);
    for (const [name, url] of Object.entries(SFX_URLS) as [SfxName, string][]) {
      this.rawSfxPromises.set(name, this.fetchArrayBuffer(url));
    }

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && this.userInteracted && !this.muted) {
        if (this.ctx && this.ctx.state === 'suspended') {
          void this.ctx.resume().then(() => this.ensureBgmPlaying()).catch(() => {});
        } else {
          this.ensureBgmPlaying();
        }
      }
    });
  }

  private async fetchArrayBuffer(url: string): Promise<ArrayBuffer | null> {
    try {
      const res = await fetch(url);
      if (!res.ok) return null;
      return await res.arrayBuffer();
    } catch {
      return null;
    }
  }

  private ensureContext(): AudioContext | null {
    if (this.ctx) return this.ctx;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return null;

    const ctx = new AudioCtx();
    const masterGain = ctx.createGain();
    const bgmGain = ctx.createGain();
    const sfxGain = ctx.createGain();

    masterGain.gain.value = this.muted ? 0 : 1;
    bgmGain.gain.value = BGM_GAIN;
    sfxGain.gain.value = 1;

    bgmGain.connect(masterGain);
    sfxGain.connect(masterGain);
    masterGain.connect(ctx.destination);

    ctx.onstatechange = () => {
      if (ctx.state === 'running') {
        this.ensureBgmPlaying();
      }
    };

    this.ctx = ctx;
    this.masterGain = masterGain;
    this.bgmGain = bgmGain;
    this.sfxGain = sfxGain;
    return ctx;
  }

  public isMuted(): boolean {
    return this.muted;
  }

  public setMuted(mute: boolean): void {
    this.muted = mute;

    if (this.masterGain && this.ctx) {
      this.masterGain.gain.setValueAtTime(mute ? 0 : 1, this.ctx.currentTime);
    }

    if (mute) {
      this.stopBgmNode();
      if (this.bgmFallback) {
        this.bgmFallback.muted = true;
        this.bgmFallback.pause();
      }
      return;
    }

    if (this.userInteracted) {
      const ctx = this.ensureContext();
      if (ctx && ctx.state === 'suspended') {
        void ctx.resume().then(() => this.ensureBgmPlaying()).catch(() => {});
      }
      this.ensureBgmPlaying();
    }
  }

  public unlock(): void {
    this.userInteracted = true;
    const ctx = this.ensureContext();
    if (!ctx) {
      // Fallback to HTMLAudioElement if Web Audio API is unavailable
      this.bgmDecodeFailed = true;
      this.ensureBgmPlaying();
      return;
    }

    if (!this.bgmDecodingStarted) {
      this.bgmDecodingStarted = true;
      void this.decodeBgm(ctx);
    }
    if (!this.sfxDecodingStarted) {
      this.sfxDecodingStarted = true;
      this.startDecodingSfx(ctx);
    }

    if (ctx.state !== 'running') {
      void ctx
        .resume()
        .then(() => {
          this.sendSilentUnlockPulse(ctx);
          this.ensureBgmPlaying();
        })
        .catch(() => {});
    } else {
      this.sendSilentUnlockPulse(ctx);
      this.ensureBgmPlaying();
    }
  }

  private sendSilentUnlockPulse(ctx: AudioContext): void {
    if (this.silentPulseSent) return;
    this.silentPulseSent = true;
    try {
      const buf = ctx.createBuffer(1, 1, ctx.sampleRate);
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      src.start(0);
    } catch {
      // Ignore if hardware unlock pulse fails
    }
  }

  private async decodeBgm(ctx: AudioContext): Promise<void> {
    try {
      const raw = await this.rawBgmPromise;
      if (!raw) {
        this.bgmDecodeFailed = true;
        this.ensureBgmPlaying();
        return;
      }
      const decoded = await ctx.decodeAudioData(raw.slice(0));
      this.bgmBuffer = decoded;
      this.ensureBgmPlaying();
    } catch {
      this.bgmDecodeFailed = true;
      this.ensureBgmPlaying();
    }
  }

  private startDecodingSfx(ctx: AudioContext): void {
    for (const [name, rawPromise] of this.rawSfxPromises.entries()) {
      const decodePromise = (async (): Promise<AudioBuffer | null> => {
        try {
          const raw = await rawPromise;
          if (!raw) return null;
          const buf = await ctx.decodeAudioData(raw.slice(0));
          this.buffers.set(name, buf);
          return buf;
        } catch {
          return null;
        }
      })();
      this.sfxDecodePromises.set(name, decodePromise);
    }
  }

  private ensureBgmPlaying(): void {
    if (this.muted || !this.userInteracted) return;

    if (this.bgmDecodeFailed) {
      if (!this.bgmFallback) {
        this.bgmFallback = new Audio(BGM_URL);
        this.bgmFallback.loop = true;
        this.bgmFallback.volume = BGM_GAIN;
        this.bgmFallback.preload = 'auto';
      }
      this.bgmFallback.muted = false;
      if (this.bgmFallback.paused) {
        void this.bgmFallback.play().catch(() => {});
      }
      return;
    }

    if (!this.ctx || !this.bgmGain || !this.bgmBuffer) return;
    if (this.ctx.state !== 'running') return;
    if (this.bgmSource) return;

    try {
      const src = this.ctx.createBufferSource();
      src.buffer = this.bgmBuffer;
      src.loop = true;
      src.connect(this.bgmGain);
      src.onended = () => {
        if (this.bgmSource === src) {
          this.bgmSource = null;
        }
      };
      this.bgmSource = src;
      src.start(0);
    } catch {
      this.bgmSource = null;
    }
  }

  private stopBgmNode(): void {
    if (!this.bgmSource) return;
    const src = this.bgmSource;
    this.bgmSource = null;
    try {
      src.onended = null;
      src.stop();
      src.disconnect();
    } catch {
      // Already stopped
    }
  }

  public play(name: SfxName, pitchJitter = 0.04): void {
    if (this.muted) return;

    const ctx = this.ensureContext();
    if (!ctx || !this.sfxGain) return;

    if (!this.sfxDecodingStarted) {
      this.sfxDecodingStarted = true;
      this.startDecodingSfx(ctx);
    }

    if (ctx.state === 'suspended') {
      void ctx.resume().then(() => this.ensureBgmPlaying()).catch(() => {});
    }

    const cached = this.buffers.get(name);
    if (cached) {
      this.playBuffer(ctx, name, cached, pitchJitter);
      return;
    }

    // If SFX is still decoding on the very first tap, play as soon as it finishes
    const pending = this.sfxDecodePromises.get(name);
    if (pending) {
      const requestedAt = performance.now();
      void pending.then((buf) => {
        if (!buf || this.muted || !this.ctx || !this.sfxGain) return;
        if (performance.now() - requestedAt > 400) return;
        this.playBuffer(this.ctx, name, buf, pitchJitter);
      });
    }
  }

  private playBuffer(
    ctx: AudioContext,
    name: SfxName,
    buf: AudioBuffer,
    pitchJitter: number
  ): void {
    if (!this.sfxGain) return;
    try {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.playbackRate.value = 1 + (Math.random() * 2 - 1) * pitchJitter;

      const gain = ctx.createGain();
      gain.gain.value = SFX_GAINS[name];

      src.connect(gain);
      gain.connect(this.sfxGain);
      src.start(0);
    } catch {
      // Ignore playback errors
    }
  }

  public getStatus(): AudioStatus {
    const bgmPlaying = Boolean(
      this.bgmSource || (this.bgmFallback && !this.bgmFallback.paused && !this.bgmFallback.muted)
    );
    return {
      ctxState: this.ctx ? this.ctx.state : 'uninitialized',
      bgmLoaded: Boolean(this.bgmBuffer || this.bgmFallback),
      bgmPlaying,
      sfxLoadedCount: this.buffers.size,
      muted: this.muted,
      userInteracted: this.userInteracted,
    };
  }
}
