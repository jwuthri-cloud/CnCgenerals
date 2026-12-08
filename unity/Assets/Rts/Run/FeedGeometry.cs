// Rotations of the drawn units, as numbers for Unity's Quaternion (x, y, z, w). Hand-written. It holds the rules of
// src/render/units/vehicle-matrices.ts (writeVehicleMatrices: a hull tilted to the ground, the turn of a turret) and
// of src/render/units/infantry.ts (writeUprightMatrix: an upright soldier).
//
// Angles in radians follow the simulation: 0 points to +x, PI / 2 to +z. A basis is 9 doubles: the world images of
// the model's +x (forward, 0..2), +y (up, 3..5) and +z (side, 6..8). A quaternion is 4 doubles (x, y, z, w): the
// Hamilton quaternion that Unity's Quaternion holds, so that Quaternion(x, y, z, w) * Vector3.right is the forward
// column of the basis.
using System;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class FeedGeometry
    {
        /// Half the distance between the terrain samples that tilt a hull (vehicle-matrices.ts:9). World units.
        public const double TILT_SAMPLE = 0.5;

        private const int BASIS_LENGTH = 9;
        private const int QUATERNION_LENGTH = 4;
        private const int VECTOR_LENGTH = 3;

        /// The basis of a vehicle at (x, z), vehicle-matrices.ts:32-54 with the same operations in the same order:
        /// up = the ground normal from four samples TILT_SAMPLE apart, forward = the facing direction projected on
        /// the ground plane, side = forward x up (a proper rotation, no mirror).
        public static void VehicleBasis(Func<double, double, double> heightAt, double x, double z, double facingRadians, double[] basis)
        {
            if (heightAt == null) throw new SimException("feed geometry: heightAt is null");
            CheckLength(basis, BASIS_LENGTH, "basis");
            double slopeX = (heightAt(x + TILT_SAMPLE, z) - heightAt(x - TILT_SAMPLE, z)) / (2 * TILT_SAMPLE);
            double slopeZ = (heightAt(x, z + TILT_SAMPLE) - heightAt(x, z - TILT_SAMPLE)) / (2 * TILT_SAMPLE);
            double upLength = Sqrt(slopeX * slopeX + 1 + slopeZ * slopeZ);
            double ux = -slopeX / upLength;
            double uy = 1 / upLength;
            double uz = -slopeZ / upLength;

            // vehicle-matrices.ts:39-49: the facing direction projected onto the ground plane, then normalised.
            double cosFacing = Cos(facingRadians);
            double sinFacing = Sin(facingRadians);
            double along = cosFacing * ux + sinFacing * uz;
            double fx = cosFacing - along * ux;
            double fy = -along * uy;
            double fz = sinFacing - along * uz;
            double forwardLength = Sqrt(fx * fx + fy * fy + fz * fz);
            fx /= forwardLength;
            fy /= forwardLength;
            fz /= forwardLength;

            // vehicle-matrices.ts:51-54: side = forward x up, the model's +z.
            basis[0] = fx;
            basis[1] = fy;
            basis[2] = fz;
            basis[3] = ux;
            basis[4] = uy;
            basis[5] = uz;
            basis[6] = fy * uz - fz * uy;
            basis[7] = fz * ux - fx * uz;
            basis[8] = fx * uy - fy * ux;
        }

        /// The basis of an upright model (infantry.ts:282-300): forward (cos a, 0, sin a), up (0, 1, 0),
        /// side (-sin a, 0, cos a).
        public static void UprightBasis(double facingRadians, double[] basis)
        {
            CheckLength(basis, BASIS_LENGTH, "basis");
            double cos = Cos(facingRadians);
            double sin = Sin(facingRadians);
            basis[0] = cos;
            basis[1] = 0;
            basis[2] = sin;
            basis[3] = 0;
            basis[4] = 1;
            basis[5] = 0;
            basis[6] = -sin;
            basis[7] = 0;
            basis[8] = cos;
        }

        /// The unit quaternion whose rotation maps the model axes to the basis columns. Shepperd's method: the
        /// branch of a positive trace, else the branch of the largest diagonal entry, so that the divisor is never
        /// small. The basis must be a rotation (orthonormal, no mirror), as VehicleBasis and UprightBasis give.
        public static void QuaternionOfBasis(double[] basis, double[] quaternion)
        {
            CheckLength(basis, BASIS_LENGTH, "basis");
            CheckLength(quaternion, QUATERNION_LENGTH, "quaternion");
            // The rotation matrix m (row, column) has the forward, up and side vectors as its columns.
            double m00 = basis[0];
            double m10 = basis[1];
            double m20 = basis[2];
            double m01 = basis[3];
            double m11 = basis[4];
            double m21 = basis[5];
            double m02 = basis[6];
            double m12 = basis[7];
            double m22 = basis[8];
            double trace = m00 + m11 + m22;
            if (trace > 0)
            {
                double s = Sqrt(trace + 1) * 2;
                quaternion[0] = (m21 - m12) / s;
                quaternion[1] = (m02 - m20) / s;
                quaternion[2] = (m10 - m01) / s;
                quaternion[3] = s / 4;
            }
            else if (m00 > m11 && m00 > m22)
            {
                double s = Sqrt(1 + m00 - m11 - m22) * 2;
                quaternion[0] = s / 4;
                quaternion[1] = (m01 + m10) / s;
                quaternion[2] = (m02 + m20) / s;
                quaternion[3] = (m21 - m12) / s;
            }
            else if (m11 > m22)
            {
                double s = Sqrt(1 + m11 - m00 - m22) * 2;
                quaternion[0] = (m01 + m10) / s;
                quaternion[1] = s / 4;
                quaternion[2] = (m12 + m21) / s;
                quaternion[3] = (m02 - m20) / s;
            }
            else
            {
                double s = Sqrt(1 + m22 - m00 - m11) * 2;
                quaternion[0] = (m02 + m20) / s;
                quaternion[1] = (m12 + m21) / s;
                quaternion[2] = s / 4;
                quaternion[3] = (m10 - m01) / s;
            }
        }

        /// Rotates (vx, vy, vz) by the quaternion: the Hamilton product q v q*, for a unit quaternion. Writes 3 doubles.
        /// For tests.
        public static void Rotate(double[] quaternion, double vx, double vy, double vz, double[] out_)
        {
            CheckLength(quaternion, QUATERNION_LENGTH, "quaternion");
            CheckLength(out_, VECTOR_LENGTH, "out_");
            double qx = quaternion[0];
            double qy = quaternion[1];
            double qz = quaternion[2];
            double qw = quaternion[3];
            // t = 2 (q.xyz x v); v' = v + w t + q.xyz x t.
            double tx = 2 * (qy * vz - qz * vy);
            double ty = 2 * (qz * vx - qx * vz);
            double tz = 2 * (qx * vy - qy * vx);
            out_[0] = vx + qw * tx + (qy * tz - qz * ty);
            out_[1] = vy + qw * ty + (qz * tx - qx * tz);
            out_[2] = vz + qw * tz + (qx * ty - qy * tx);
        }

        /// The Hamilton product a * b of two quaternions (x, y, z, w): the rotation of b first, then that of a.
        /// out_ may be a or b. For tests.
        public static void Multiply(double[] a, double[] b, double[] out_)
        {
            CheckLength(a, QUATERNION_LENGTH, "a");
            CheckLength(b, QUATERNION_LENGTH, "b");
            CheckLength(out_, QUATERNION_LENGTH, "out_");
            double ax = a[0];
            double ay = a[1];
            double az = a[2];
            double aw = a[3];
            double bx = b[0];
            double by = b[1];
            double bz = b[2];
            double bw = b[3];
            out_[0] = aw * bx + ax * bw + ay * bz - az * by;
            out_[1] = aw * by - ax * bz + ay * bw + az * bx;
            out_[2] = aw * bz + ax * by - ay * bx + az * bw;
            out_[3] = aw * bw - ax * bx - ay * by - az * bz;
        }

        /// Unity yaw in degrees (the angle of Quaternion.Euler(0, yaw, 0)) of a simulation angle in radians. The
        /// simulation turns from +x towards +z; Unity's positive yaw turns from +x towards -z (contract 7.2).
        public static double YawDegreesOfRadians(double radians)
        {
            return -radians * 180 / PI;
        }

        private static void CheckLength(double[] array, int length, string name)
        {
            if (array == null) throw new SimException("feed geometry: " + name + " is null");
            if (array.Length < length) throw new SimException("feed geometry: " + name + " needs " + length + " entries, got " + array.Length);
        }
    }
}
