// Battle particles: GPU particle systems for muzzle explosions (additive, HDR colours so that
// bloom picks them up) and slower grey smoke, placed on attacking units a few times per second.
// Colours are gamma space: the particle shader converts them to linear for the image-processing post-process.
import type { Scene } from '@babylonjs/core/scene.js';
import { GPUParticleSystem } from '@babylonjs/core/Particles/gpuParticleSystem.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Constants } from '@babylonjs/core/Engines/constants.js';
import { Color4 } from '@babylonjs/core/Maths/math.color.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import '@babylonjs/core/Particles/webgl2ParticleSystem.js';
import '@babylonjs/core/Particles/particleSystemComponent.js';
import '@babylonjs/core/Engines/Extensions/engine.rawTexture.js';
import { UNIT_STATE_ATTACKING } from '../types.ts';
import type { RenderContext, RenderPart, UnitFeed } from '../types.ts';

const SPRITE_SIZE = 64;
/** How often the list of attacking units is refreshed and each system is moved. */
const RELOCATE_INTERVAL_MS = 250;
/** Particle lifetimes, speeds and emit rates below are in seconds (one update step = 1/60 s at 60 fps). */
const SECONDS_PER_FRAME_AT_60_FPS = 1 / 60;

const EXPLOSION_CAPACITY = 48;
const EXPLOSION_BURST = 36;
/** Distance from the unit centre to the muzzle flash, along the aim direction. */
const MUZZLE_DISTANCE = 0.9;
const MUZZLE_HEIGHT = 0.9;

const SMOKE_CAPACITY = 96;
const SMOKE_EMIT_RATE = 22;
const SMOKE_HEIGHT = 0.6;

const NO_TARGET = -1;

type BattleEmitter = {
  readonly system: GPUParticleSystem;
  readonly position: Vector3;
  readonly isExplosion: boolean;
  /** Unit slot that the system follows, or NO_TARGET. */
  target: number;
  untilRelocateMs: number;
};

/** White sprite with a soft round alpha falloff. */
function createSoftDiscTexture(scene: Scene): RawTexture {
  const pixels = new Uint8Array(SPRITE_SIZE * SPRITE_SIZE * 4);
  const center = (SPRITE_SIZE - 1) / 2;
  for (let y = 0; y < SPRITE_SIZE; y++) {
    for (let x = 0; x < SPRITE_SIZE; x++) {
      const distance = Math.min(1, Math.hypot(x - center, y - center) / center);
      const falloff = 1 - distance;
      const offset = (y * SPRITE_SIZE + x) * 4;
      pixels[offset] = 255;
      pixels[offset + 1] = 255;
      pixels[offset + 2] = 255;
      pixels[offset + 3] = Math.round(falloff * falloff * (3 - 2 * falloff) * 255);
    }
  }
  const texture = RawTexture.CreateRGBATexture(
    pixels,
    SPRITE_SIZE,
    SPRITE_SIZE,
    scene,
    true,
    false,
    Texture.TRILINEAR_SAMPLINGMODE,
    Constants.TEXTURETYPE_UNSIGNED_BYTE,
  );
  texture.name = 'battle-particle-sprite';
  return texture;
}

function createExplosionSystem(name: string, scene: Scene, sprite: RawTexture, emitter: Vector3): GPUParticleSystem {
  const system = new GPUParticleSystem(name, { capacity: EXPLOSION_CAPACITY, emitRateControl: true }, scene);
  system.particleTexture = sprite;
  system.emitter = emitter;
  system.updateSpeed = SECONDS_PER_FRAME_AT_60_FPS;
  system.createSphereEmitter(0.25, 1);
  // Bursts only: particles come from manualEmitCount when the system is moved.
  system.emitRate = 0;
  system.manualEmitCount = 0;
  system.minLifeTime = 0.18;
  system.maxLifeTime = 0.4;
  system.minEmitPower = 2;
  system.maxEmitPower = 6;
  system.addSizeGradient(0, 0.3, 0.6);
  system.addSizeGradient(1, 0.8, 1.2);
  system.minInitialRotation = 0;
  system.maxInitialRotation = Math.PI * 2;
  system.color1 = new Color4(1.6, 1.1, 0.55, 1);
  system.color2 = new Color4(1.4, 0.75, 0.3, 1);
  system.colorDead = new Color4(0.5, 0.15, 0, 0);
  system.gravity = new Vector3(0, 1.5, 0);
  system.blendMode = GPUParticleSystem.BLENDMODE_ADD;
  return system;
}

function createSmokeSystem(name: string, scene: Scene, sprite: RawTexture, emitter: Vector3): GPUParticleSystem {
  const system = new GPUParticleSystem(name, { capacity: SMOKE_CAPACITY, emitRateControl: true }, scene);
  system.particleTexture = sprite;
  system.emitter = emitter;
  system.updateSpeed = SECONDS_PER_FRAME_AT_60_FPS;
  system.createPointEmitter(new Vector3(-0.4, 1, -0.4), new Vector3(0.4, 1.6, 0.4));
  system.emitRate = 0;
  system.minLifeTime = 1.4;
  system.maxLifeTime = 2.6;
  system.minEmitPower = 0.4;
  system.maxEmitPower = 0.9;
  system.addSizeGradient(0, 0.5, 0.8);
  system.addSizeGradient(1, 2.2, 3.2);
  system.minInitialRotation = 0;
  system.maxInitialRotation = Math.PI * 2;
  system.minAngularSpeed = -0.6;
  system.maxAngularSpeed = 0.6;
  system.color1 = new Color4(0.42, 0.4, 0.38, 0.55);
  system.color2 = new Color4(0.55, 0.53, 0.5, 0.4);
  system.colorDead = new Color4(0.5, 0.5, 0.5, 0);
  system.gravity = new Vector3(0.25, 0.35, 0.1);
  system.blendMode = GPUParticleSystem.BLENDMODE_STANDARD;
  return system;
}

export function createBattleParticles(ctx: RenderContext, feed: UnitFeed): RenderPart {
  if (!GPUParticleSystem.IsSupported) {
    throw new Error('GPU particle systems are not supported by this WebGL context');
  }
  const sprite = createSoftDiscTexture(ctx.scene);
  const attackers = new Int32Array(feed.capacity);
  let attackerCount = 0;
  let untilScanMs = 0;
  let nextAttacker = 0;

  const emitters: BattleEmitter[] = [];
  const systemCount = ctx.options.particles;
  for (let i = 0; i < systemCount; i++) {
    const position = new Vector3(0, 0, 0);
    const isExplosion = i % 2 === 0;
    const system = isExplosion
      ? createExplosionSystem(`explosion-${i}`, ctx.scene, sprite, position)
      : createSmokeSystem(`smoke-${i}`, ctx.scene, sprite, position);
    system.start();
    // Stagger relocations so that explosion bursts do not all fire in the same frame.
    emitters.push({ system, position, isExplosion, target: NO_TARGET, untilRelocateMs: (i / systemCount) * RELOCATE_INTERVAL_MS });
  }

  function scanAttackers(source: UnitFeed): void {
    attackerCount = 0;
    for (let i = 0; i < source.count; i++) {
      if (source.state[i] === UNIT_STATE_ATTACKING) attackers[attackerCount++] = i;
    }
  }

  function takeNextAttacker(): number {
    if (attackerCount === 0) return NO_TARGET;
    nextAttacker = (nextAttacker + 1) % attackerCount;
    return attackers[nextAttacker];
  }

  function isAttacking(source: UnitFeed, unit: number): boolean {
    return unit !== NO_TARGET && unit < source.count && source.state[unit] === UNIT_STATE_ATTACKING;
  }

  function relocate(source: UnitFeed, emitter: BattleEmitter): void {
    if (emitter.isExplosion || !isAttacking(source, emitter.target)) {
      emitter.target = takeNextAttacker();
    }
    const unit = emitter.target;
    // The attacker list is up to one interval old, so a slot may have stopped attacking since.
    if (!isAttacking(source, unit)) {
      emitter.target = NO_TARGET;
      emitter.system.emitRate = 0;
      return;
    }
    const x = source.x[unit];
    const z = source.z[unit];
    if (emitter.isExplosion) {
      const aim = source.aim[unit];
      // Feed angles: 0 = +X, PI/2 = +Z.
      const muzzleX = x + Math.cos(aim) * MUZZLE_DISTANCE;
      const muzzleZ = z + Math.sin(aim) * MUZZLE_DISTANCE;
      emitter.position.set(muzzleX, ctx.heightAt(muzzleX, muzzleZ) + MUZZLE_HEIGHT, muzzleZ);
      emitter.system.manualEmitCount = EXPLOSION_BURST;
    } else {
      emitter.position.set(x, ctx.heightAt(x, z) + SMOKE_HEIGHT, z);
      emitter.system.emitRate = SMOKE_EMIT_RATE;
    }
  }

  return {
    update(source: UnitFeed, _alpha: number, dtMs: number): void {
      untilScanMs -= dtMs;
      if (untilScanMs <= 0) {
        untilScanMs = RELOCATE_INTERVAL_MS;
        scanAttackers(source);
      }
      for (let i = 0; i < emitters.length; i++) {
        const emitter = emitters[i];
        emitter.untilRelocateMs -= dtMs;
        if (emitter.untilRelocateMs > 0) continue;
        emitter.untilRelocateMs = RELOCATE_INTERVAL_MS;
        relocate(source, emitter);
      }
    },
    dispose(): void {
      for (const emitter of emitters) emitter.system.dispose(false);
      sprite.dispose();
    },
  };
}
