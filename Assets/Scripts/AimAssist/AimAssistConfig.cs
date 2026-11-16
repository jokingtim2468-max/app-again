using UnityEngine;

namespace CopsAndRobbers.AimAssist
{
    [System.Serializable]
    public class AimAssistConfig
    {
        private const string PlayerPrefsKey = "AimAssistConfig";

        public bool enabled = true;

        [Range(0f, 1f)]
        public float strength = 0.6f;

        [Range(5f, 45f)]
        public float fovRadius = 15f;

        [Range(0f, 1f)]
        public float stickySlowdown = 0.4f;

        [Range(1f, 20f)]
        public float snapSpeed = 8f;

        public TargetBone targetBone = TargetBone.Auto;
        public TargetPriority targetPriority = TargetPriority.ClosestToCrosshair;
        public KeyCode lockOnKey = KeyCode.LeftShift;

        [Range(10f, 500f)]
        public float maxDistance = 100f;

        public static AimAssistConfig Load()
        {
            string json = PlayerPrefs.GetString(PlayerPrefsKey, string.Empty);

            if (string.IsNullOrEmpty(json))
            {
                return new AimAssistConfig();
            }

            return JsonUtility.FromJson<AimAssistConfig>(json);
        }

        public void Save()
        {
            PlayerPrefs.SetString(PlayerPrefsKey, JsonUtility.ToJson(this));
            PlayerPrefs.Save();
        }

        public string ToJson(bool prettyPrint = true)
        {
            return JsonUtility.ToJson(this, prettyPrint);
        }

        public void SaveToFile(string path)
        {
            System.IO.File.WriteAllText(path, ToJson());
        }

        public static AimAssistConfig LoadFromFile(string path)
        {
            if (!System.IO.File.Exists(path))
                return new AimAssistConfig();

            string json = System.IO.File.ReadAllText(path);
            return JsonUtility.FromJson<AimAssistConfig>(json);
        }

        public static string DefaultFilePath()
        {
            return System.IO.Path.Combine(Application.persistentDataPath, "AimAssist", "config.json");
        }
    }
}
