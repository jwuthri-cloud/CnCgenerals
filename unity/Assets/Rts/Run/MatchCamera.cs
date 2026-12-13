// The camera of the match and the mapping between client pixels and the world (part "camera" of
// docs/unity/unity-layer.md, section 7.4). Written by hand. It holds the rules of src/render/match/camera.ts,
// src/render/match/pixel-ray.ts, src/render/match/screen-mapper.ts and the camera constants of src/render/scene.ts.
// The browser build reads its matrices from Babylon.js's ArcRotateCamera. This file computes the same view with
// closed formulas: Matrix.LookAtLH for the axes, Matrix.PerspectiveFovLH with a vertical field of view, and NDC depth
// from -1 to 1. tools/port/run-oracles/camera.mjs checks it against the TypeScript on Babylon.js.
using System;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// Written by MatchCamera.WritePose; copied by MatchBoot into the Unity camera. World units, Unity axes.
    public sealed class CameraPose
    {
        public double eyeX, eyeY, eyeZ;             // Transform.position
        public double forwardX, forwardY, forwardZ; // unit: Transform.forward
        public double upX, upY, upZ;                // unit, the screen's up: Transform.up
        public double rightX, rightY, rightZ;       // unit, cross(up, forward): Transform.right
        public double fieldOfViewDegrees;           // vertical: Camera.fieldOfView
        public double aspect;                       // clientWidth / InputFrame.CLIENT_HEIGHT: Camera.aspect
        public double near;                         // Camera.nearClipPlane
        public double far;                          // Camera.farClipPlane
    }

    /// The arc-rotate camera of the browser build with a fixed direction, and its own screen mapper.
    /// Client pixels: a canvas InputFrame.CLIENT_HEIGHT units high, origin at the top left, y down.
    /// World: one tile is one unit, y is up, the camera sits on the -z side and looks towards +z.
    public sealed class MatchCamera : CameraControl, ScreenMapper
    {
        public const double FIXED_ALPHA = -JsNumber.PI / 2;           // radians (camera.ts:9)
        public const double MIN_RADIUS = 18;                          // world units (camera.ts:10)
        public const double MAX_RADIUS = 95;                          // world units (camera.ts:11)
        public const double START_RADIUS = 45;                        // world units (camera.ts:12)
        public const double EDGE_MARGIN = 4;                          // tiles (camera.ts:13)
        public const double PAN_SPEED_PER_RADIUS = 0.9;               // world units per second per unit of radius (camera.ts:15)
        public const double WHEEL_TICK_PIXELS = 100;                  // the one wheel-notch constant (camera.ts:17)
        public const double TICKS_START_TO_CLOSEST = 7;               // camera.ts:19
        /// new: the setting "Camera scroll speed" (Rts.Game.GameSettings), a factor of the pan speed; 1 is camera.ts.
        public double panSpeedScale = 1;
        public static readonly double ZOOM_PER_WHEEL_PIXEL = Log(START_RADIUS / MIN_RADIUS) / (TICKS_START_TO_CLOSEST * WHEEL_TICK_PIXELS); // camera.ts:20
        public const double HORIZON_DISTANCE = 10000;                 // world units (camera.ts:22)
        public const double CAMERA_BETA = (40 * JsNumber.PI) / 180;   // radians from +y (scene.ts:21)
        public const double CAMERA_FOV = 0.8;                         // radians, vertical (scene.ts:23)
        public const double CAMERA_NEAR = 1;                          // world units (scene.ts:24)
        public const double CAMERA_FAR = 800;                         // world units (scene.ts:25)
        public const double WATCH_RADIUS = 95;                        // play-page.ts:60
        /// new: the view turns about the target (yaw). Radians per second of a held turn key, and per client unit of
        /// a middle-button drag. The heading is view only: the simulation never reads it.
        public const double SPIN_SPEED = 1.6;
        public const double TURN_PER_CLIENT_UNIT = 0.006;
        /// new (Unity only): the smooth zoom of the person's inputs (ZoomSmooth, ZoomStep, SetZoomHold, ZoomHome).
        /// The radius eases to a goal with this time constant, so a wheel notch glides and a trackpad's many small
        /// values give a proportional, even zoom. Zoom and Update keep the browser's instant zoom for the oracle.
        public const double ZOOM_EASE_MS = 80;
        /// The most wheel pixels ZoomSmooth takes in one call (one frame): three notches.
        public const double ZOOM_FRAME_LIMIT_PIXELS = 3 * WHEEL_TICK_PIXELS;
        /// Notches per second while a zoom key is held.
        public const double KEY_ZOOM_NOTCHES_PER_SECOND = 6;
        /// The radius that ZoomHome (H, Space) goes back to. MatchBoot sets the look's start radius.
        public double homeRadius = START_RADIUS;

        /// JavaScript's Number.EPSILON (camera.ts:60). Not double.Epsilon, which is 4.9e-324.
        private const double NUMBER_EPSILON = 2.220446049250313e-16;

        private readonly Heightfield ground;
        private readonly GroundPoint target_ = new GroundPoint();
        private readonly GroundPoint[] corners = { new GroundPoint(), new GroundPoint(), new GroundPoint(), new GroundPoint() };
        private readonly double[] rayOrigin = new double[3];
        private readonly double[] rayDirection = new double[3];
        private double targetHeight_;
        private double radius_;
        private double clientWidth_;
        private double panAcross;
        private double panAhead;
        private double wheelPixels;
        private double heading_;    // new: radians added to FIXED_ALPHA; 0 = the browser's fixed view
        private double spin;        // new: the held turn input, in [-1, 1]
        private double zoomGoal;    // new: the radius the smooth zoom eases to; = radius_ when no zoom is under way
        private int zoomHold;       // new: the held zoom keys, -1 in, 1 out
        private bool anchored;      // new: the smooth zoom keeps the ground under (anchorX, anchorY) still
        private double anchorX, anchorY;
        // The view of the current target, radius and angles: the eye and three unit axes.
        private double eyeX, eyeY, eyeZ;
        private double forwardX, forwardY, forwardZ;
        private double upX, upY, upZ;
        private double rightX, rightY, rightZ;

        /// Throws when a map side is below 2 * EDGE_MARGIN or clientWidth is not finite and > 0.
        /// Starts with the radius START_RADIUS over the map centre (camera.ts:24-39).
        public MatchCamera(Heightfield ground, double clientWidth)
        {
            if (ground.width < 2 * EDGE_MARGIN || ground.height < 2 * EDGE_MARGIN)
            {
                throw new SimException("camera: the map (" + ground.width + " x " + ground.height + ") is smaller than twice the edge margin of " + EDGE_MARGIN + " tiles");
            }
            this.ground = ground;
            SetViewport(clientWidth);
            radius_ = START_RADIUS;
            zoomGoal = START_RADIUS;
            // Real division: an odd side gives a half tile (camera.ts:31).
            MoveTarget(ground.width / 2.0, ground.height / 2.0);
        }

        /// The width of the client canvas in client units (pixelWidth * CLIENT_HEIGHT / pixelHeight).
        /// MatchApp calls it before any other call of the frame. Throws unless finite and > 0.
        public void SetViewport(double clientWidth)
        {
            if (!IsFinite(clientWidth) || !(clientWidth > 0)) throw new SimException("camera: the client width must be finite and > 0, got " + clientWidth);
            clientWidth_ = clientWidth;
        }

        public double clientWidth
        {
            get { return clientWidth_; }
        }

        // ---- CameraControl

        /// camera.ts:66-70. Each value in [-1, 1]; NaN is refused too. The input stays until the next call.
        public void SetPan(double across, double ahead)
        {
            if (!(Abs(across) <= 1) || !(Abs(ahead) <= 1)) throw new SimException("camera: pan input must be in [-1, 1], got (" + across + ", " + ahead + ")");
            panAcross = across;
            panAhead = ahead;
        }

        /// camera.ts:71-73. Wheel pixels, positive zooms out. Each call counts at most one notch either way.
        public void Zoom(double pixels)
        {
            wheelPixels += WheelEventPixels(pixels);
        }

        /// camera.ts:74-77. World units; clamped to the map.
        public void LookAt(double x, double z)
        {
            if (!IsFinite(x) || !IsFinite(z)) throw new SimException("camera: invalid point (" + x + ", " + z + ")");
            MoveTarget(x, z);
        }

        /// The same object for the life of the camera. Callers must not write it.
        public GroundPoint target
        {
            get { return target_; }
        }

        /// camera.ts:80-87. The ground points under the corners of the canvas: top-left, top-right, bottom-right,
        /// bottom-left. The array and its points are reused: each call overwrites the values of the last one.
        public GroundPoint[] ViewCorners()
        {
            CornerPoint(0, 0, corners[0]);
            CornerPoint(clientWidth_, 0, corners[1]);
            CornerPoint(clientWidth_, InputFrame.CLIENT_HEIGHT, corners[2]);
            CornerPoint(0, InputFrame.CLIENT_HEIGHT, corners[3]);
            return corners;
        }

        /// new: the turn of the view from the default heading, radians, in (-pi, pi].
        public double heading
        {
            get { return heading_; }
        }

        /// new: the held turn input in [-1, 1] (positive turns the view to the right); it stays until the next call.
        public void SetSpin(double value)
        {
            if (!(Abs(value) <= 1)) throw new SimException("camera: spin input must be in [-1, 1], got " + value);
            spin = value;
        }

        /// new: turns the view by `radians` about the target (positive to the right).
        public void Rotate(double radians)
        {
            if (!IsFinite(radians)) throw new SimException("camera: invalid turn " + radians);
            heading_ = Wrap(heading_ + radians);
            Refresh();
        }

        /// new: back to the default heading.
        public void ResetHeading()
        {
            heading_ = 0;
            Refresh();
        }

        private static double Wrap(double radians)
        {
            double turn = 2 * JsNumber.PI;
            radians = radians % turn;
            if (radians > JsNumber.PI) radians -= turn;
            if (radians <= -JsNumber.PI) radians += turn;
            return radians;
        }

        /// camera.ts:88-95. Milliseconds. The zoom of the wheel first, then the pan at the new radius.
        /// The TypeScript has no check of dtMs; this one refuses a value that is not finite or is negative.
        public void Update(double dtMs)
        {
            if (!IsFinite(dtMs) || dtMs < 0) throw new SimException("camera: the time step must be finite and >= 0, got " + dtMs);
            radius_ = ZoomedRadius(radius_, wheelPixels);
            if (wheelPixels != 0) { zoomGoal = radius_; anchored = false; }
            wheelPixels = 0;
            if (zoomHold != 0)
            {
                zoomGoal = ZoomedRadius(zoomGoal, zoomHold * KEY_ZOOM_NOTCHES_PER_SECOND * WHEEL_TICK_PIXELS * dtMs / 1000);
                anchored = false;
            }
            if (zoomGoal != radius_) EaseZoom(dtMs);
            if (spin != 0) heading_ = Wrap(heading_ + spin * SPIN_SPEED * dtMs / 1000);
            Refresh();
            double step = (PAN_SPEED_PER_RADIUS * panSpeedScale * radius_ * dtMs) / 1000;
            // The pan is relative to the screen: across along the view's right, ahead along the ground direction
            // the view looks. At heading 0 they are +x and +z, as in camera.ts.
            MoveTarget(target_.x + (panAcross * rightX - panAhead * rightZ) * step, target_.z + (panAcross * rightZ + panAhead * rightX) * step);
        }

        // ---- ScreenMapper

        /// screen-mapper.ts:12-15. A new point, or null when the ray of the pixel does not meet the map.
        public GroundPoint GroundAt(double clientX, double clientY)
        {
            Cast(clientX, clientY, rayOrigin, rayDirection);
            return PickingModule.PickGround(rayOrigin, rayDirection, ground);
        }

        /// pixel-ray.ts:53-61. A new point in client units, or null when the point is not in front of the eye.
        /// A point between the eye and the near plane still gets a pixel, as in the TypeScript.
        public ScreenPoint Project(double x, double y, double z)
        {
            double dx = x - eyeX;
            double dy = y - eyeY;
            double dz = z - eyeZ;
            double depth = dx * forwardX + dy * forwardY + dz * forwardZ;
            if (depth <= 0) return null;
            // PerspectiveFovLH with a vertical field of view: t scales y, t / aspect scales x.
            double t = 1.0 / Tan(fov_ * 0.5);
            double aspect = clientWidth_ / InputFrame.CLIENT_HEIGHT;
            double ndcX = ((t / aspect) * (dx * rightX + dy * rightY + dz * rightZ)) / depth;
            double ndcY = (t * (dx * upX + dy * upY + dz * upZ)) / depth;
            return new ScreenPoint { x = (ndcX * 0.5 + 0.5) * clientWidth_, y = (0.5 - ndcY * 0.5) * InputFrame.CLIENT_HEIGHT };
        }

        /// screen-mapper.ts:17.
        public double HeightAt(double x, double z)
        {
            return ground.HeightAt(x, z);
        }

        // ---- for MatchApp and the tests

        /// The angle of the eye from straight up and the vertical field of view, radians. CAMERA_BETA and CAMERA_FOV
        /// (the browser's) until SetLens; the Unity look sets a lower, narrower lens, so the sides of things show.
        private double beta_ = CAMERA_BETA;
        private double fov_ = CAMERA_FOV;

        /// Sets the lens. beta in (0, pi/2), fov in (0, pi). Throws outside.
        public void SetLens(double betaRadians, double fovRadians)
        {
            if (!(betaRadians > 0 && betaRadians < JsNumber.PI / 2) || !(fovRadians > 0 && fovRadians < JsNumber.PI))
            {
                throw new SimException("camera: the lens needs beta in (0, pi/2) and a field of view in (0, pi), got " + betaRadians + " and " + fovRadians);
            }
            beta_ = betaRadians;
            fov_ = fovRadians;
            Refresh();
        }

        /// World units from the target to the eye.
        public double radius
        {
            get { return radius_; }
        }

        /// The ground height under the target (Babylon's target.y), world units.
        public double targetHeight
        {
            get { return targetHeight_; }
        }

        /// Sets the radius without the wheel, as play-page.ts:483 writes camera.radius in watch mode.
        /// The TypeScript has no check; this one refuses a value outside [MIN_RADIUS, MAX_RADIUS].
        public void SetRadius(double radius)
        {
            if (!(radius >= MIN_RADIUS && radius <= MAX_RADIUS)) throw new SimException("camera: the radius must be in [" + MIN_RADIUS + ", " + MAX_RADIUS + "], got " + radius);
            radius_ = radius;
            zoomGoal = radius;
            anchored = false;
            Refresh();
        }

        /// new: the radius the smooth zoom is easing to (the radius itself when no zoom is under way).
        public double zoomGoalRadius
        {
            get { return zoomGoal; }
        }

        /// new: smooth zoom by `pixels` wheel pixels (positive = out), fractions welcome: a trackpad's small values
        /// zoom in proportion. At most ZOOM_FRAME_LIMIT_PIXELS a call. With atPointer, the ground under the client
        /// point (clientX, clientY) stays under it while the radius eases: the zoom goes towards the pointer.
        public void ZoomSmooth(double pixels, bool atPointer, double clientX, double clientY)
        {
            if (!IsFinite(pixels) || !IsFinite(clientX) || !IsFinite(clientY)) throw new SimException("camera: invalid smooth zoom " + pixels + " at (" + clientX + ", " + clientY + ")");
            zoomGoal = ZoomedRadius(zoomGoal, Min(ZOOM_FRAME_LIMIT_PIXELS, Max(-ZOOM_FRAME_LIMIT_PIXELS, pixels)));
            anchored = atPointer;
            anchorX = clientX;
            anchorY = clientY;
        }

        /// new: smooth zoom by whole notches about the middle of the view (the HUD buttons): negative = in.
        public void ZoomStep(int notches)
        {
            zoomGoal = ZoomedRadius(zoomGoal, notches * WHEEL_TICK_PIXELS);
            anchored = false;
        }

        /// new: the held zoom keys: -1 zooms in, 1 out, 0 stops. It stays until the next call.
        public void SetZoomHold(int direction)
        {
            if (direction < -1 || direction > 1) throw new SimException("camera: zoom hold must be -1, 0 or 1, got " + direction);
            zoomHold = direction;
        }

        /// new: eases back to homeRadius, about the middle of the view.
        public void ZoomHome()
        {
            zoomGoal = Min(MAX_RADIUS, Max(MIN_RADIUS, homeRadius));
            anchored = false;
        }

        /// The radius moves towards zoomGoal; with an anchor, the target then moves so that the ground under the
        /// anchor stays put (two picks per frame, only while a zoom is under way).
        private void EaseZoom(double dtMs)
        {
            double next = radius_ + (zoomGoal - radius_) * (1 - Exp(-dtMs / ZOOM_EASE_MS));
            if (Abs(zoomGoal - next) < 0.005) next = zoomGoal;
            GroundPoint before = anchored ? GroundAt(anchorX, anchorY) : null;
            radius_ = next;
            Refresh();
            if (before != null)
            {
                GroundPoint after = GroundAt(anchorX, anchorY);
                if (after != null) MoveTarget(target_.x + before.x - after.x, target_.z + before.z - after.z);
            }
            if (radius_ == zoomGoal) anchored = false;
        }

        /// Writes every field of the pose for the engine.
        public void WritePose(CameraPose out_)
        {
            out_.eyeX = eyeX;
            out_.eyeY = eyeY;
            out_.eyeZ = eyeZ;
            out_.forwardX = forwardX;
            out_.forwardY = forwardY;
            out_.forwardZ = forwardZ;
            out_.upX = upX;
            out_.upY = upY;
            out_.upZ = upZ;
            out_.rightX = rightX;
            out_.rightY = rightY;
            out_.rightZ = rightZ;
            out_.fieldOfViewDegrees = (fov_ * 180) / JsNumber.PI;
            out_.aspect = clientWidth_ / InputFrame.CLIENT_HEIGHT;
            out_.near = CAMERA_NEAR;
            out_.far = CAMERA_FAR;
        }

        /// pixel-ray.ts:35-52. The ray of a client pixel: origin = the eye, direction = from the eye to the point of
        /// the pixel on the far plane (NDC depth 1), not normalised. Both arrays must have 3 entries; they are
        /// overwritten. Throws on a pixel that is not finite.
        public void Cast(double clientX, double clientY, double[] origin, double[] direction)
        {
            if (!IsFinite(clientX) || !IsFinite(clientY)) throw new SimException("camera: invalid pixel (" + clientX + ", " + clientY + ")");
            if (origin.Length != 3 || direction.Length != 3) throw new SimException("camera: a ray needs arrays of 3 entries, got " + origin.Length + " and " + direction.Length);
            double ndcX = (clientX / clientWidth_) * 2 - 1;
            double ndcY = 1 - (clientY / InputFrame.CLIENT_HEIGHT) * 2;
            double halfHeight = Tan(fov_ * 0.5);
            double sx = ndcX * halfHeight * (clientWidth_ / InputFrame.CLIENT_HEIGHT);
            double sy = ndcY * halfHeight;
            origin[0] = eyeX;
            origin[1] = eyeY;
            origin[2] = eyeZ;
            direction[0] = CAMERA_FAR * (forwardX + sx * rightX + sy * upX);
            direction[1] = CAMERA_FAR * (forwardY + sx * rightY + sy * upY);
            direction[2] = CAMERA_FAR * (forwardZ + sx * rightZ + sy * upZ);
        }

        /// camera.ts:103-106. The wheel pixels of one event, at most one notch either way. Throws when not finite.
        public static double WheelEventPixels(double pixels)
        {
            if (!IsFinite(pixels)) throw new SimException("camera: invalid zoom " + pixels);
            return Min(WHEEL_TICK_PIXELS, Max(-WHEEL_TICK_PIXELS, pixels));
        }

        /// camera.ts:109-111. The radius after `wheelPixels` of zoom (positive = away from the ground), kept in
        /// [MIN_RADIUS, MAX_RADIUS].
        public static double ZoomedRadius(double radius, double wheelPixels)
        {
            return Min(MAX_RADIUS, Max(MIN_RADIUS, radius * Exp(wheelPixels * ZOOM_PER_WHEEL_PIXEL)));
        }

        // ---- private

        /// camera.ts:41-45. The target stays EDGE_MARGIN tiles inside the map and follows the ground height.
        private void MoveTarget(double x, double z)
        {
            target_.x = Min(ground.width - EDGE_MARGIN, Max(EDGE_MARGIN, x));
            target_.z = Min(ground.height - EDGE_MARGIN, Max(EDGE_MARGIN, z));
            targetHeight_ = ground.HeightAt(target_.x, target_.z);
            Refresh();
        }

        /// The eye of Babylon's ArcRotateCamera (_getViewMatrix) and the axes of Matrix.LookAtLH with the world up
        /// (0, 1, 0). sin(beta) is never 0 here (beta is fixed at 40 degrees), so Babylon's guard is not needed.
        private void Refresh()
        {
            double cosa = Cos(FIXED_ALPHA - heading_);
            double sina = Sin(FIXED_ALPHA - heading_);
            double cosb = Cos(beta_);
            double sinb = Sin(beta_);
            eyeX = target_.x + radius_ * cosa * sinb;
            eyeY = targetHeight_ + radius_ * cosb;
            eyeZ = target_.z + radius_ * sina * sinb;

            // Forward (Babylon's z axis): normalize(target - eye). Babylon multiplies by 1 / length.
            double fx = target_.x - eyeX;
            double fy = targetHeight_ - eyeY;
            double fz = target_.z - eyeZ;
            double scale = 1.0 / Sqrt(fx * fx + fy * fy + fz * fz);
            forwardX = fx * scale;
            forwardY = fy * scale;
            forwardZ = fz * scale;

            // Right (Babylon's x axis): normalize(cross(worldUp, forward)) = normalize(forward.z, 0, -forward.x).
            // beta > 0, so the view always has a ground direction and the length is never 0.
            double rx = forwardZ;
            double rz = -forwardX;
            scale = 1.0 / Sqrt(rx * rx + rz * rz);
            rightX = rx * scale;
            rightY = 0;
            rightZ = rz * scale;

            // Up (Babylon's y axis): normalize(cross(forward, right)).
            double ux = forwardY * rightZ - forwardZ * rightY;
            double uy = forwardZ * rightX - forwardX * rightZ;
            double uz = forwardX * rightY - forwardY * rightX;
            scale = 1.0 / Sqrt(ux * ux + uy * uy + uz * uz);
            upX = ux * scale;
            upY = uy * scale;
            upZ = uz * scale;
        }

        /// camera.ts:48-63. The ground point under a client pixel. On a miss: the point where the ray meets the
        /// target's height, or a far point along the ray when it does not go down, clamped to the map.
        private void CornerPoint(double clientX, double clientY, GroundPoint out_)
        {
            GroundPoint hit = GroundAt(clientX, clientY);
            if (hit != null)
            {
                out_.x = hit.x;
                out_.z = hit.z;
                return;
            }
            Cast(clientX, clientY, rayOrigin, rayDirection);
            double ox = rayOrigin[0];
            double oy = rayOrigin[1];
            double oz = rayOrigin[2];
            double dx = rayDirection[0];
            double dy = rayDirection[1];
            double dz = rayDirection[2];
            double distance = dy < 0 ? (targetHeight_ - oy) / dy : HORIZON_DISTANCE / Max(Hypot(dx, dz), NUMBER_EPSILON);
            out_.x = Min(ground.width, Max(0, ox + dx * distance));
            out_.z = Min(ground.height, Max(0, oz + dz * distance));
        }
    }
}
