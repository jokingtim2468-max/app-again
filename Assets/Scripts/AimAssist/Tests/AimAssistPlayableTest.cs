using System.Collections.Generic;
using CopsAndRobbers.AimAssist.UI;
using UnityEngine;

namespace CopsAndRobbers.AimAssist.Tests
{
    /// <summary>
    /// Playable end-to-end aim assist test. Attach to an empty GameObject and press Play.
    /// Builds a ground plane, a first-person camera with AimAssistSystem and AimAssistMenuBuilder,
    /// six team-marked targets in a semicircle, and a HUD showing the current target and lock-on state.
    /// </summary>
    public class AimAssistPlayableTest : MonoBehaviour
    {
        private enum Role { Cop, Criminal, Civilian }

        private static readonly Color BlueTeam = HexColor("#3b7dd8");
        private static readonly Color RedTeam = HexColor("#e94560");
        private static readonly Color GreyCivilian = HexColor("#888888");
        private static readonly Color GroundGrey = HexColor("#5a5a5a");
        private static readonly Color AccentColor = HexColor("#e94560");
        private static readonly Color PanelBg = new Color(0.1f, 0.1f, 0.18f, 0.8f);

        private const float GroundSize = 50f;
        private const float EyeHeight = 1.6f;
        private const float MoveSpeed = 5f;
        private const float LookSensitivity = 2f;
        private const float SpawnRadius = 15f;
        private const float TargetHeight = 1f;

        private readonly List<Transform> labels = new List<Transform>();

        private Transform player;
        private Camera playerCamera;
        private AimAssistSystem aimSystem;
        private float rotationX;

        private GUIStyle crosshairStyle;
        private GUIStyle lockedStyle;
        private GUIStyle targetNameStyle;
        private GUIStyle targetStatusStyle;
        private GUIStyle instructionsStyle;
        private GUIStyle panelStyle;
        private Texture2D panelTex;
        private bool guiReady;

        private void Start()
        {
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;

            BuildGround();
            BuildPlayer();
            SpawnTargets();
        }

        private void Update()
        {
            if (player == null)
            {
                return;
            }

            // Mouse look only while the cursor is locked, so the pause menu (which unlocks it) does not spin the view.
            // Input axes are already per-frame deltas and are not affected by Time.timeScale.
            if (Cursor.lockState == CursorLockMode.Locked)
            {
                float mouseX = Input.GetAxis("Mouse X") * LookSensitivity;
                float mouseY = Input.GetAxis("Mouse Y") * LookSensitivity;
                rotationX -= mouseY;
                rotationX = Mathf.Clamp(rotationX, -90f, 90f);
                player.localEulerAngles = new Vector3(rotationX, player.localEulerAngles.y + mouseX, 0f);
            }

            // Movement is flattened onto the ground plane so looking up does not make the player fly.
            // Time.deltaTime is zero while the menu pauses the game, so movement stops with it.
            float moveX = Input.GetAxis("Horizontal");
            float moveZ = Input.GetAxis("Vertical");
            Vector3 forward = Vector3.ProjectOnPlane(player.forward, Vector3.up).normalized;
            Vector3 right = Vector3.ProjectOnPlane(player.right, Vector3.up).normalized;
            Vector3 move = right * moveX + forward * moveZ;
            player.position += move * MoveSpeed * Time.deltaTime;

        }

        private void LateUpdate()
        {
            if (playerCamera == null)
            {
                return;
            }

            // Billboard the world-space labels toward the player.
            Vector3 camPos = playerCamera.transform.position;
            foreach (Transform label in labels)
            {
                if (label == null)
                {
                    continue;
                }

                label.rotation = Quaternion.LookRotation(label.position - camPos);
            }
        }

        private void BuildGround()
        {
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            // The default plane is 10x10 units, so a 0.1 scale gives 50x50.
            ground.transform.localScale = new Vector3(GroundSize / 10f, 1f, GroundSize / 10f);
            SetColor(ground, GroundGrey);
        }

        private void BuildPlayer()
        {
            var oldMain = Camera.main;
            if (oldMain != null && oldMain.gameObject != gameObject)
            {
                oldMain.gameObject.SetActive(false);
            }

            var camObj = new GameObject("PlayerCamera");
            camObj.tag = "MainCamera";
            player = camObj.transform;
            player.position = new Vector3(0f, EyeHeight, 0f);
            rotationX = 0f;

            playerCamera = camObj.AddComponent<Camera>();
            if (FindObjectOfType<AudioListener>() == null)
            {
                camObj.AddComponent<AudioListener>();
            }

            aimSystem = camObj.AddComponent<AimAssistSystem>();
            camObj.AddComponent<AimAssistMenuBuilder>();
        }

        private void SpawnTargets()
        {
            // Six targets spread evenly from 0 to 180 degrees, so they form a semicircle in front of the player.
            Role[] roles =
            {
                Role.Cop, Role.Criminal, Role.Civilian,
                Role.Cop, Role.Criminal, Role.Civilian
            };

            for (int i = 0; i < roles.Length; i++)
            {
                float t = i / (float)(roles.Length - 1);
                float angle = t * 180f * Mathf.Deg2Rad;
                Vector3 position = new Vector3(
                    Mathf.Cos(angle) * SpawnRadius,
                    TargetHeight,
                    Mathf.Sin(angle) * SpawnRadius);

                SpawnTarget(roles[i], $"{roles[i]}_{i + 1}", position);
            }
        }

        private void SpawnTarget(Role role, string targetName, Vector3 position)
        {
            var capsule = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            capsule.name = targetName;
            capsule.transform.position = position;

            Color teamColor;
            string labelText;
            bool hasBlueDot;
            bool hasRedName;

            switch (role)
            {
                case Role.Cop:
                    teamColor = BlueTeam;
                    labelText = "COP";
                    hasBlueDot = true;
                    hasRedName = false;
                    break;
                case Role.Criminal:
                    teamColor = RedTeam;
                    labelText = "CRIMINAL";
                    hasBlueDot = false;
                    hasRedName = true;
                    break;
                default:
                    teamColor = GreyCivilian;
                    labelText = "CIVILIAN";
                    hasBlueDot = false;
                    hasRedName = false;
                    break;
            }

            SetColor(capsule, teamColor);

            var target = capsule.AddComponent<AimAssistTarget>();
            target.HasBlueDot = hasBlueDot;
            target.HasRedName = hasRedName;
            target.IsAlive = true;

            CreateLabel(capsule.transform, labelText, teamColor);
        }

        private void CreateLabel(Transform parent, string value, Color color)
        {
            var root = new GameObject("Label");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = new Vector3(0f, 1.5f, 0f);

            var tm = root.AddComponent<TextMesh>();
            tm.text = value;
            tm.fontSize = 64;
            tm.characterSize = 0.08f;
            tm.anchor = TextAnchor.MiddleCenter;
            tm.alignment = TextAlignment.Center;
            tm.color = color;
            tm.fontStyle = FontStyle.Bold;

            labels.Add(root.transform);
        }

        private void InitGui()
        {
            panelTex = new Texture2D(1, 1);
            panelTex.SetPixel(0, 0, PanelBg);
            panelTex.Apply();

            crosshairStyle = new GUIStyle
            {
                fontSize = 28,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = Color.white }
            };

            lockedStyle = new GUIStyle
            {
                fontSize = 22,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = AccentColor }
            };

            targetNameStyle = new GUIStyle
            {
                fontSize = 20,
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = Color.white }
            };

            targetStatusStyle = new GUIStyle
            {
                fontSize = 14,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = new Color(0.63f, 0.63f, 0.69f) }
            };

            instructionsStyle = new GUIStyle
            {
                fontSize = 13,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = new Color(0.63f, 0.63f, 0.69f) }
            };

            panelStyle = new GUIStyle { normal = { background = panelTex } };

            guiReady = true;
        }

        private void OnGUI()
        {
            if (!guiReady) InitGui();

            float cx = Screen.width * 0.5f;
            float cy = Screen.height * 0.5f;

            // Crosshair
            GUI.Label(new Rect(cx - 30f, cy - 20f, 60f, 40f), "+", crosshairStyle);

            // Locked On — directly below crosshair
            if (aimSystem != null && aimSystem.IsLockedOn)
            {
                GUI.Label(new Rect(cx - 100f, cy + 24f, 200f, 32f), "LOCKED ON", lockedStyle);
            }

            // Target info panel — top center
            float pw = 420f;
            float ph = 64f;
            float px = cx - pw * 0.5f;
            float py = 16f;
            GUI.Box(new Rect(px, py, pw, ph), GUIContent.none, panelStyle);

            AimAssistTarget target = aimSystem != null ? aimSystem.CurrentTarget : null;
            string tName = target != null ? target.name : "No target";
            string tStatus = target != null ? DescribeTeam(target) : "Aim at a target";

            GUI.Label(new Rect(px, py + 6f, pw, 28f), tName, targetNameStyle);
            GUI.Label(new Rect(px, py + 34f, pw, 22f), tStatus, targetStatusStyle);

            // Instructions — bottom center
            float iw = 600f;
            GUI.Label(new Rect(cx - iw * 0.5f, Screen.height - 40f, iw, 30f),
                "WASD=Move | Mouse=Look | LShift=Lock On | RShift=Menu", instructionsStyle);
        }

        private static string DescribeTeam(AimAssistTarget target)
        {
            string status;
            if (target.HasBlueDot)
            {
                status = "COP - friendly (blue dot)";
            }
            else if (target.HasRedName)
            {
                status = "CRIMINAL - enemy (red name)";
            }
            else
            {
                status = "CIVILIAN - not targetable";
            }

            return target.IsAlive ? status : status + " - DEAD";
        }

        private static void SetColor(GameObject obj, Color color)
        {
            // Covers both the Built-in (_Color) and URP/HDRP Lit (_BaseColor) shaders.
            Material mat = obj.GetComponent<Renderer>().material;
            if (mat.HasProperty("_BaseColor"))
            {
                mat.SetColor("_BaseColor", color);
            }

            if (mat.HasProperty("_Color"))
            {
                mat.SetColor("_Color", color);
            }
        }

        private static Color HexColor(string hex)
        {
            return ColorUtility.TryParseHtmlString(hex, out Color color) ? color : Color.magenta;
        }
    }
}
