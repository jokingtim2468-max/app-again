using System.Collections.Generic;
using UnityEngine;

namespace CopsAndRobbers.AimAssist
{
    public class AimAssistTarget : MonoBehaviour
    {
        private static readonly List<AimAssistTarget> ActiveTargets = new List<AimAssistTarget>();
        public static IReadOnlyList<AimAssistTarget> All => ActiveTargets;

        [SerializeField] private Transform headBone;
        [SerializeField] private Transform chestBone;

        public bool IsAlive { get; set; } = true;
        public bool HasBlueDot { get; set; }
        public bool HasRedName { get; set; }

        public Transform GetBone(TargetBone bone)
        {
            switch (bone)
            {
                case TargetBone.Head:
                    return headBone != null ? headBone : transform;
                case TargetBone.Chest:
                    return chestBone != null ? chestBone : transform;
                default:
                    return chestBone != null ? chestBone : transform;
            }
        }

        private void OnEnable()
        {
            ActiveTargets.Add(this);
        }

        private void OnDisable()
        {
            ActiveTargets.Remove(this);
        }
    }
}
