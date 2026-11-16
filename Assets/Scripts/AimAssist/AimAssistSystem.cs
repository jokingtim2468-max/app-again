using UnityEngine;

namespace CopsAndRobbers.AimAssist
{
    public class AimAssistSystem : MonoBehaviour
    {
        [SerializeField] private LayerMask obstacleMask = ~0;

        private AimAssistConfig config;
        private AimAssistTarget currentTarget;
        private bool isLockedOn;

        public AimAssistTarget CurrentTarget => currentTarget;
        public bool IsLockedOn => isLockedOn;

        private void Start()
        {
            config = AimAssistConfig.Load();
        }

        public void RefreshConfig()
        {
            config = AimAssistConfig.Load();
        }

        private void Update()
        {
            if (config == null || !config.enabled)
            {
                currentTarget = null;
                isLockedOn = false;
                return;
            }

            bool lockHeld = Input.GetKey(config.lockOnKey);
            AimAssistTarget best = FindBestTarget(lockHeld);

            if (lockHeld && best != null)
            {
                currentTarget = best;
                isLockedOn = true;
                RotateToward(best);
            }
            else if (lockHeld && best == null)
            {
                currentTarget = null;
                isLockedOn = false;
            }
            else if (!lockHeld)
            {
                if (currentTarget != null && isLockedOn)
                    isLockedOn = false;

                best = FindBestTarget(false);
                currentTarget = best;

                if (best != null)
                    ApplyStickyAim();
            }
        }

        private AimAssistTarget FindBestTarget(bool forceLockOn)
        {
            Camera cam = Camera.main;
            if (cam == null) return null;

            AimAssistTarget best = null;
            float bestScore = float.MaxValue;
            Vector3 camPos = cam.transform.position;
            Vector3 camFwd = cam.transform.forward;

            for (int i = 0; i < AimAssistTarget.All.Count; i++)
            {
                AimAssistTarget target = AimAssistTarget.All[i];

                if (target.transform == transform) continue;
                if (!target.IsAlive) continue;

                Transform bone = target.GetBone(config.targetBone);
                Vector3 toTarget = bone.position - camPos;
                float dist = toTarget.magnitude;

                if (dist > config.maxDistance) continue;

                float angle = Vector3.Angle(camFwd, toTarget);

                if (!forceLockOn && !IsValidTarget(target, angle))
                    continue;

                if (forceLockOn && !IsForceValid(target, angle))
                    continue;

                if (!HasLineOfSight(camPos, bone.position, target))
                    continue;

                float score = EvaluateTarget(angle, dist);
                if (score < bestScore)
                {
                    bestScore = score;
                    best = target;
                }
            }

            return best;
        }

        private bool IsValidTarget(AimAssistTarget target, float angle)
        {
            if (target.HasBlueDot) return false;
            if (!target.HasRedName) return false;
            if (angle > config.fovRadius) return false;
            return true;
        }

        private bool IsForceValid(AimAssistTarget target, float angle)
        {
            if (target.HasBlueDot && angle > 5f) return false;
            if (angle > config.fovRadius * 1.5f) return false;
            return true;
        }

        private bool HasLineOfSight(Vector3 from, Vector3 to, AimAssistTarget target)
        {
            Vector3 dir = to - from;
            float dist = dir.magnitude;

            if (Physics.Raycast(from, dir.normalized, out RaycastHit hit, dist, obstacleMask))
            {
                if (hit.transform != target.transform && !hit.transform.IsChildOf(target.transform))
                    return false;
            }

            return true;
        }

        private float EvaluateTarget(float angle, float distance)
        {
            switch (config.targetPriority)
            {
                case TargetPriority.ClosestToCrosshair:
                    return angle;
                case TargetPriority.ClosestDistance:
                    return distance;
                default:
                    return angle;
            }
        }

        private void RotateToward(AimAssistTarget target)
        {
            Camera cam = Camera.main;
            if (cam == null) return;

            Transform bone = target.GetBone(config.targetBone);
            Vector3 dir = (bone.position - cam.transform.position).normalized;
            Quaternion targetRot = Quaternion.LookRotation(dir);

            float speed = config.snapSpeed * config.strength;
            cam.transform.rotation = Quaternion.Slerp(
                cam.transform.rotation,
                targetRot,
                Time.deltaTime * speed
            );
        }

        private void ApplyStickyAim()
        {
            if (currentTarget == null) return;

            Camera cam = Camera.main;
            if (cam == null) return;

            Transform bone = currentTarget.GetBone(config.targetBone);
            Vector3 toTarget = bone.position - cam.transform.position;
            float angle = Vector3.Angle(cam.transform.forward, toTarget);

            if (angle > config.fovRadius) return;

            float proximity = 1f - (angle / config.fovRadius);
            float slowdown = config.stickySlowdown * config.strength * proximity;

            Vector3 dir = toTarget.normalized;
            Quaternion targetRot = Quaternion.LookRotation(dir);
            cam.transform.rotation = Quaternion.Slerp(
                cam.transform.rotation,
                targetRot,
                Time.deltaTime * slowdown * 2f
            );
        }

        private void OnDrawGizmosSelected()
        {
            if (config == null || Camera.main == null) return;

            Camera cam = Camera.main;
            Gizmos.color = new Color(0.83f, 0.64f, 0.3f, 0.15f);
            Vector3 fwd = cam.transform.forward * config.maxDistance;
            Gizmos.matrix = Matrix4x4.TRS(cam.transform.position, cam.transform.rotation, Vector3.one);
            float rad = Mathf.Tan(config.fovRadius * Mathf.Deg2Rad) * config.maxDistance;
            Gizmos.DrawFrustum(Vector3.zero, config.fovRadius * 2f, config.maxDistance, 0.1f, 1f);
        }
    }
}
