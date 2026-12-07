// Screen and ground, both ways (contract: docs/spike/play-spec.md, section 11 "Screen mapper"): the ground point
// under a pixel by marching the pixel's ray over the heightfield, and the pixel of a world point.
import { pickGround } from '../../play/picking.ts';
import type { Heightfield, ScreenMapper } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { createPixelRays, type Ray } from './pixel-ray.ts';

export function createScreenMapper(ctx: RenderContext, ground: Heightfield): ScreenMapper {
  const rays = createPixelRays(ctx);
  const ray: Ray = { origin: [0, 0, 0], direction: [0, 0, 0] };
  return {
    groundAt(clientX: number, clientY: number) {
      rays.cast(clientX, clientY, ray);
      return pickGround(ray.origin, ray.direction, ground);
    },
    project: (x, y, z) => rays.project(x, y, z),
    heightAt: (x, z) => ground.heightAt(x, z),
  };
}
