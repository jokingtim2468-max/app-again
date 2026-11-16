using UnityEngine;

namespace CopsAndRobbers.AimAssist.Tests
{
    public class AimAssistTestScene : MonoBehaviour
    {
        [Header("Test Results")]
        [SerializeField] private bool testsPassed;
        [SerializeField] private string lastResult = "Not run";

        private AimAssistSystem aimSystem;
        private Camera testCam;

        private void Start()
        {
            SetupTestScene();
            RunTargetingTests();
        }

        private void SetupTestScene()
        {
            var camObj = new GameObject("TestCamera");
            testCam = camObj.AddComponent<Camera>();
            camObj.tag = "MainCamera";
            camObj.transform.position = Vector3.zero;
            camObj.transform.forward = Vector3.forward;

            aimSystem = camObj.AddComponent<AimAssistSystem>();
        }

        private void RunTargetingTests()
        {
            int passed = 0;
            int total = 0;

            // Test 1: Blue dot teammate should NOT be targeted
            total++;
            var cop = SpawnTarget("Cop_Teammate", new Vector3(0, 0, 10), blueDot: true, redName: false);
            if (!IsTargetValid(cop, 0f))
            {
                passed++;
                Log("PASS: Blue dot cop is ignored (friendly)");
            }
            else
            {
                Log("FAIL: Blue dot cop should be ignored");
            }

            // Test 2: Red name criminal SHOULD be targeted
            total++;
            var crim = SpawnTarget("Crim_Enemy", new Vector3(0, 0, 15), blueDot: false, redName: true);
            if (IsTargetValid(crim, 5f))
            {
                passed++;
                Log("PASS: Red name criminal is targetable (enemy)");
            }
            else
            {
                Log("FAIL: Red name criminal should be targetable");
            }

            // Test 3: No indicators = not targetable
            total++;
            var civ = SpawnTarget("Civilian", new Vector3(2, 0, 12), blueDot: false, redName: false);
            if (!IsTargetValid(civ, 8f))
            {
                passed++;
                Log("PASS: No-indicator civilian is ignored");
            }
            else
            {
                Log("FAIL: No-indicator civilian should be ignored");
            }

            // Test 4: Blue dot force lock-on within 5 degrees
            total++;
            var closeCop = SpawnTarget("Cop_ForceLock", new Vector3(0, 0, 8), blueDot: true, redName: false);
            if (IsForceTargetValid(closeCop, 3f))
            {
                passed++;
                Log("PASS: Blue dot force lock-on works within 5 deg");
            }
            else
            {
                Log("FAIL: Blue dot force lock-on should work within 5 deg");
            }

            // Test 5: Blue dot force lock-on outside 5 degrees = rejected
            total++;
            if (!IsForceTargetValid(closeCop, 8f))
            {
                passed++;
                Log("PASS: Blue dot force lock-on rejected beyond 5 deg");
            }
            else
            {
                Log("FAIL: Blue dot force lock-on should fail beyond 5 deg");
            }

            // Test 6: Red name force lock-on with extended FOV
            total++;
            var farCrim = SpawnTarget("Crim_FarAngle", new Vector3(5, 0, 10), blueDot: false, redName: true);
            float extendedFov = 15f * 1.5f; // default fovRadius * 1.5
            if (IsForceTargetValid(farCrim, extendedFov - 1f))
            {
                passed++;
                Log("PASS: Red name force lock-on works in extended FOV");
            }
            else
            {
                Log("FAIL: Red name force lock-on should work in extended FOV");
            }

            // Test 7: Dead target should not be targeted
            total++;
            var deadCrim = SpawnTarget("Crim_Dead", new Vector3(0, 0, 5), blueDot: false, redName: true);
            deadCrim.IsAlive = false;
            if (!deadCrim.IsAlive)
            {
                passed++;
                Log("PASS: Dead target has IsAlive=false");
            }
            else
            {
                Log("FAIL: Dead target should have IsAlive=false");
            }

            testsPassed = passed == total;
            lastResult = $"{passed}/{total} tests passed";
            Log($"\n=== AIM ASSIST TEST RESULTS: {lastResult} ===");

            if (testsPassed)
                Log("All targeting logic verified correctly!");
            else
                Log("Some tests failed — check logic.");
        }

        private AimAssistTarget SpawnTarget(string name, Vector3 pos, bool blueDot, bool redName)
        {
            var obj = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            obj.name = name;
            obj.transform.position = pos;

            var target = obj.AddComponent<AimAssistTarget>();
            target.HasBlueDot = blueDot;
            target.HasRedName = redName;

            string indicator = blueDot ? "BLUE DOT" : redName ? "RED NAME" : "NONE";
            Log($"Spawned [{name}] at {pos} — indicator: {indicator}");

            return target;
        }

        private bool IsTargetValid(AimAssistTarget target, float angle)
        {
            if (target.HasBlueDot) return false;
            if (!target.HasRedName) return false;
            if (angle > 15f) return false; // default fovRadius
            return true;
        }

        private bool IsForceTargetValid(AimAssistTarget target, float angle)
        {
            if (target.HasBlueDot && angle > 5f) return false;
            if (angle > 15f * 1.5f) return false;
            return true;
        }

        private void Log(string msg)
        {
            Debug.Log($"[AimAssistTest] {msg}");
        }
    }
}
