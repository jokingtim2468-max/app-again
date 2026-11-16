using System.Collections.Generic;
using CopsAndRobbers.AimAssist.UI;
using UnityEngine;
using UnityEngine.UI;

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
        private static readonly Color PanelColor = new Color(0.1f, 0.1f, 0.18f, 0.75f);
        private static readonly Color MutedText = HexColor("#a0a0b0");

        private const float GroundSize = 50f;
        private const float EyeHeight = 1.6f;
        private const float MoveSpeed = 5f;
        private const float LookSensitivity = 2f;
        private const float SpawnRadius = 15f;
        private const float TargetHeight = 1f;

        private readonly List<Transform> labels = new List<Transform>();

        private Font font;
        private Transform player;
        private Camera playerCamera;
        private AimAssistSystem aimSystem;
        private float rotationX;

        private Text targetNameText;
        private Text targetStatusText;
        private Text lockText;

        private void Start()
        {
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;

            font = ResolveFont();

            BuildGround();
            BuildPlayer();
            SpawnTargets();
            BuildHud();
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

            UpdateHud();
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
            // World-space canvas above the head. The capsule is 2 units tall, centered at y=1 locally, so 1.5 sits just above the top.
            var root = new GameObject("Label", typeof(RectTransform));
            root.transform.SetParent(parent, false);
            root.transform.localPosition = new Vector3(0f, 1.5f, 0f);
            root.transform.localScale = Vector3.one * 0.01f;

            var canvas = root.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            Place(root.GetComponent<RectTransform>(), new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(300f, 60f));

            Text text = CreateText(root.transform, "Text", value, 48, color, TextAnchor.MiddleCenter);
            text.fontStyle = FontStyle.Bold;
            Place(text.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(300f, 60f));

            labels.Add(root.transform);
        }

        private void BuildHud()
        {
            var hudObj = new GameObject("AimAssistHUD");
            var canvas = hudObj.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 50;

            var scaler = hudObj.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.matchWidthOrHeight = 0.5f;

            // Crosshair: centered "+".
            Text crosshair = CreateText(hudObj.transform, "Crosshair", "+", 24, Color.white, TextAnchor.MiddleCenter);
            Place(crosshair.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(60f, 60f));

            // Target info panel: top-center, name and team status.
            var panelObj = new GameObject("TargetPanel", typeof(RectTransform), typeof(Image));
            panelObj.transform.SetParent(hudObj.transform, false);
            var panelImage = panelObj.GetComponent<Image>();
            panelImage.color = PanelColor;
            panelImage.raycastTarget = false;
            Place(panelObj.GetComponent<RectTransform>(), new Vector2(0.5f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -20f), new Vector2(460f, 72f));

            targetNameText = CreateText(panelObj.transform, "TargetName", "No target", 22, Color.white, TextAnchor.MiddleCenter);
            targetNameText.fontStyle = FontStyle.Bold;
            Place(targetNameText.rectTransform, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -10f), new Vector2(440f, 30f));

            targetStatusText = CreateText(panelObj.transform, "TargetStatus", "Aim at a target", 16, MutedText, TextAnchor.MiddleCenter);
            Place(targetStatusText.rectTransform, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -40f), new Vector2(440f, 24f));

            // Lock-on indicator: below the panel, shown only while locked.
            lockText = CreateText(hudObj.transform, "LockIndicator", "LOCKED ON", 28, AccentColor, TextAnchor.MiddleCenter);
            lockText.fontStyle = FontStyle.Bold;
            lockText.enabled = false;
            Place(lockText.rectTransform, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f),
                new Vector2(0f, -104f), new Vector2(400f, 40f));

            // Instructions: bottom-center, small grey.
            Text instructions = CreateText(hudObj.transform, "Instructions",
                "WASD=Move | Mouse=Look | LShift=Lock On | RShift=Menu", 14, MutedText, TextAnchor.MiddleCenter);
            Place(instructions.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                new Vector2(0f, 20f), new Vector2(900f, 30f));
        }

        private void UpdateHud()
        {
            if (targetNameText == null)
            {
                return;
            }

            AimAssistTarget target = aimSystem != null ? aimSystem.CurrentTarget : null;
            if (target == null)
            {
                targetNameText.text = "No target";
                targetStatusText.text = "Aim at a target";
            }
            else
            {
                targetNameText.text = target.name;
                targetStatusText.text = DescribeTeam(target);
            }

            lockText.enabled = aimSystem != null && aimSystem.IsLockedOn;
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

        private Text CreateText(Transform parent, string objName, string value, int size, Color color, TextAnchor alignment)
        {
            var go = new GameObject(objName, typeof(RectTransform));
            go.transform.SetParent(parent, false);

            var text = go.AddComponent<Text>();
            text.font = font;
            text.text = value;
            text.fontSize = size;
            text.color = color;
            text.alignment = alignment;
            text.horizontalOverflow = HorizontalWrapMode.Overflow;
            text.verticalOverflow = VerticalWrapMode.Overflow;
            text.raycastTarget = false;
            return text;
        }

        private static void Place(RectTransform rect, Vector2 anchor, Vector2 pivot, Vector2 position, Vector2 size)
        {
            rect.anchorMin = anchor;
            rect.anchorMax = anchor;
            rect.pivot = pivot;
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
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

        private static Font ResolveFont()
        {
            var resolved = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            return resolved != null ? resolved : Resources.GetBuiltinResource<Font>("Arial.ttf");
        }

        private static Color HexColor(string hex)
        {
            return ColorUtility.TryParseHtmlString(hex, out Color color) ? color : Color.magenta;
        }
    }
}
