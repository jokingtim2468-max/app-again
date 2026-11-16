using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace CopsAndRobbers.AimAssist.UI
{
    public class AimAssistMenuBuilder : MonoBehaviour
    {
        private static readonly Color PanelColor = Hex("#1a1a2e");
        private static readonly Color BorderColor = Hex("#16213e");
        private static readonly Color AccentColor = Hex("#e94560");
        private static readonly Color AccentPressed = Hex("#c93a53");
        private static readonly Color TrackColor = Hex("#2a2a4e");
        private static readonly Color TrackHover = Hex("#36365e");
        private static readonly Color TrackPressed = Hex("#222246");
        private static readonly Color ToggleOffColor = Hex("#5c5c74");
        private static readonly Color ScrollHandleColor = Hex("#3d3d66");
        private static readonly Color ScrollHandleHover = Hex("#55557e");
        private static readonly Color TextPrimary = Color.white;
        private static readonly Color TextSecondary = Hex("#a0a0b0");
        private static readonly Color OverlayColor = new Color(0f, 0f, 0f, 0.7f);

        private static readonly TargetBone[] BoneValues = { TargetBone.Auto, TargetBone.Head, TargetBone.Chest };
        private static readonly string[] BoneLabels = { "Auto", "Head", "Chest" };
        private static readonly TargetPriority[] PriorityValues =
        {
            TargetPriority.ClosestToCrosshair,
            TargetPriority.ClosestDistance
        };
        private static readonly string[] PriorityLabels = { "Closest to Crosshair", "Closest Distance" };

        private GameObject overlay;
        private AimAssistConfig config;
        private Font font;
        private Sprite roundedPanelSprite;
        private Sprite roundedControlSprite;
        private Sprite circleSprite;
        private KeyCode[] rebindableKeys;
        private bool isOpen;
        private bool syncing;
        private bool waitingForKey;
        private float previousTimeScale = 1f;

        private Toggle enabledToggle;
        private Slider strengthSlider;
        private Slider fovSlider;
        private Slider distanceSlider;
        private Slider stickySlider;
        private Slider snapSlider;
        private Dropdown boneDropdown;
        private Dropdown priorityDropdown;

        private Text lockOnLabel;

        private GameObject settingsContent;
        private GameObject configContent;
        private Image settingsTabImage;
        private Image configTabImage;
        private Font monoFont;
        private Text jsonPreviewText;
        private Text configStatusText;
        private float statusClearTime;

        private void Awake()
        {
            font = ResolveFont();
            monoFont = ResolveMonoFont();
            roundedPanelSprite = CreateRoundedSprite(64, 14);
            roundedControlSprite = CreateRoundedSprite(32, 8);
            circleSprite = CreateRoundedSprite(32, 16);
            rebindableKeys = BuildRebindableKeys();
            EnsureEventSystem();
            BuildMenu();
            overlay.SetActive(false);
        }

        private void Update()
        {
            if (configStatusText != null && statusClearTime > 0f && Time.unscaledTime > statusClearTime)
            {
                configStatusText.text = string.Empty;
                statusClearTime = 0f;
            }

            if (Input.GetKeyDown(KeyCode.RightShift))
            {
                if (isOpen)
                {
                    Close();
                }
                else
                {
                    Open();
                }
                return;
            }

            if (isOpen && waitingForKey)
            {
                UpdateRebind();
            }
        }

        private void OnDestroy()
        {
            if (isOpen)
            {
                Time.timeScale = previousTimeScale > 0f ? previousTimeScale : 1f;
            }
        }

        private void Open()
        {
            config = AimAssistConfig.Load();
            SyncControls();
            if (configContent != null && configContent.activeSelf)
            {
                RefreshJsonPreview();
            }
            previousTimeScale = Time.timeScale;
            Time.timeScale = 0f;
            Cursor.visible = true;
            Cursor.lockState = CursorLockMode.None;
            overlay.SetActive(true);
            isOpen = true;
        }

        private void Close()
        {
            waitingForKey = false;
            RefreshLockOnLabel();
            overlay.SetActive(false);
            isOpen = false;
            Time.timeScale = previousTimeScale > 0f ? previousTimeScale : 1f;
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;
        }

        private void SyncControls()
        {
            syncing = true;
            enabledToggle.isOn = config.enabled;
            strengthSlider.value = config.strength;
            fovSlider.value = config.fovRadius;
            distanceSlider.value = config.maxDistance;
            stickySlider.value = config.stickySlowdown;
            snapSlider.value = config.snapSpeed;
            boneDropdown.value = Array.IndexOf(BoneValues, config.targetBone);
            priorityDropdown.value = Array.IndexOf(PriorityValues, config.targetPriority);

            syncing = false;
            RefreshLockOnLabel();
        }

        private void Changed(Action apply)
        {
            if (syncing)
            {
                return;
            }

            apply();
            config.Save();
        }

        private void BeginRebind()
        {
            waitingForKey = true;
            RefreshLockOnLabel();
        }

        private void UpdateRebind()
        {
            if (Input.GetKeyDown(KeyCode.Escape))
            {
                waitingForKey = false;
                RefreshLockOnLabel();
                return;
            }

            if (!Input.anyKeyDown)
            {
                return;
            }

            foreach (KeyCode key in rebindableKeys)
            {
                if (!Input.GetKeyDown(key))
                {
                    continue;
                }

                config.lockOnKey = key;
                config.Save();
                waitingForKey = false;
                RefreshLockOnLabel();
                return;
            }
        }

        private void RefreshLockOnLabel()
        {
            if (lockOnLabel == null)
            {
                return;
            }

            if (waitingForKey)
            {
                lockOnLabel.text = "Press a key...";
                lockOnLabel.color = AccentColor;
            }
            else
            {
                lockOnLabel.text = config != null ? config.lockOnKey.ToString() : string.Empty;
                lockOnLabel.color = TextPrimary;
            }
        }

        private void BuildMenu()
        {
            var canvasRect = NewRect("AimAssistMenu", transform, typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasRect.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 100;
            var scaler = canvasRect.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.matchWidthOrHeight = 0.5f;

            var overlayImage = CreateImage("Overlay", canvasRect, OverlayColor, null, Image.Type.Simple);
            Stretch(overlayImage.rectTransform, 0f, 0f, 0f, 0f);
            overlay = overlayImage.gameObject;

            var panelBorder = CreateImage("Panel", overlayImage.rectTransform, BorderColor, roundedPanelSprite, Image.Type.Sliced);
            var panelRect = panelBorder.rectTransform;
            panelRect.anchorMin = new Vector2(0.5f, 0.5f);
            panelRect.anchorMax = new Vector2(0.5f, 0.5f);
            panelRect.pivot = new Vector2(0.5f, 0.5f);
            panelRect.sizeDelta = new Vector2(500f, 700f);
            panelRect.anchoredPosition = Vector2.zero;

            var body = CreateImage("Body", panelRect, PanelColor, roundedPanelSprite, Image.Type.Sliced);
            Stretch(body.rectTransform, 2f, 2f, 2f, 2f);

            BuildHeader(body.rectTransform);
            BuildTabBar(body.rectTransform);

            var scrollRoot = NewRect("Scroll", body.rectTransform);
            Stretch(scrollRoot, 16f, 16f, 16f, 118f);

            var viewportImage = CreateImage("Viewport", scrollRoot, Color.clear, null, Image.Type.Simple);
            Stretch(viewportImage.rectTransform, 0f, 0f, 12f, 0f);
            viewportImage.gameObject.AddComponent<RectMask2D>();

            var content = NewRect("Content", viewportImage.rectTransform);
            content.anchorMin = new Vector2(0f, 1f);
            content.anchorMax = new Vector2(1f, 1f);
            content.pivot = new Vector2(0.5f, 1f);
            content.sizeDelta = Vector2.zero;
            content.anchoredPosition = Vector2.zero;
            VLayout(content, 4f);
            var fitter = content.gameObject.AddComponent<ContentSizeFitter>();
            fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            var scrollbar = CreateScrollbar(scrollRoot);

            var scrollRect = scrollRoot.gameObject.AddComponent<ScrollRect>();
            scrollRect.viewport = viewportImage.rectTransform;
            scrollRect.content = content;
            scrollRect.horizontal = false;
            scrollRect.vertical = true;
            scrollRect.movementType = ScrollRect.MovementType.Clamped;
            scrollRect.scrollSensitivity = 24f;
            scrollRect.verticalScrollbar = scrollbar;
            scrollRect.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;

            var settingsRect = NewRect("Settings", content);
            VLayout(settingsRect, 4f);
            settingsContent = settingsRect.gameObject;
            BuildSettings(settingsRect);

            configContent = BuildConfigContent(content);
            SwitchTab(0);
        }

        private void BuildTabBar(RectTransform parent)
        {
            var bar = NewRect("TabBar", parent);
            bar.anchorMin = new Vector2(0f, 1f);
            bar.anchorMax = new Vector2(1f, 1f);
            bar.pivot = new Vector2(0.5f, 1f);
            bar.sizeDelta = new Vector2(0f, 34f);
            bar.anchoredPosition = new Vector2(0f, -76f);
            var layout = HLayout(bar, 8f, TextAnchor.MiddleCenter);
            layout.padding = new RectOffset(16, 16, 0, 0);

            settingsTabImage = BuildTab(bar, "Settings", 0);
            configTabImage = BuildTab(bar, "Config", 1);
        }

        private Image BuildTab(Transform parent, string label, int index)
        {
            var tabRect = NewRect(label + " Tab", parent, typeof(Image), typeof(Button));
            AddLayout(tabRect, -1f, 34f, 1f);
            var image = tabRect.GetComponent<Image>();
            image.sprite = roundedControlSprite;
            image.type = Image.Type.Sliced;
            image.color = TrackColor;
            var button = tabRect.GetComponent<Button>();
            button.targetGraphic = image;
            button.transition = Selectable.Transition.None;
            button.onClick.AddListener(() => SwitchTab(index));
            var text = CreateText("Label", tabRect, label, 15, TextPrimary, TextAnchor.MiddleCenter, FontStyle.Bold);
            Stretch(text.rectTransform, 8f, 0f, 8f, 0f);
            return image;
        }

        private void SwitchTab(int tabIndex)
        {
            settingsContent.SetActive(tabIndex == 0);
            configContent.SetActive(tabIndex == 1);
            // Update tab button colors
            settingsTabImage.color = tabIndex == 0 ? AccentColor : TrackColor;
            configTabImage.color = tabIndex == 1 ? AccentColor : TrackColor;
            // If switching to config, refresh JSON preview
            if (tabIndex == 1) RefreshJsonPreview();
        }

        private GameObject BuildConfigContent(Transform parent)
        {
            var panel = NewRect("Config", parent);
            VLayout(panel, 10f);

            var buttons = NewRect("Buttons", panel);
            AddLayout(buttons, -1f, 34f);
            HLayout(buttons, 10f, TextAnchor.MiddleCenter);
            AddConfigButton(buttons, "Copy JSON", CopyJson);
            AddConfigButton(buttons, "Save to File", SaveConfigToFile);
            AddConfigButton(buttons, "Load from File", LoadConfigFromFile);

            configStatusText = CreateText("Status", panel, string.Empty, 15, TextPrimary, TextAnchor.MiddleCenter);
            AddLayout(configStatusText, -1f, 20f);

            // Scrollable JSON preview
            var box = CreateImage("JSON Box", panel, BorderColor, roundedControlSprite, Image.Type.Sliced);
            AddLayout(box, -1f, 260f);
            var viewport = CreateImage("Viewport", box.rectTransform, Color.clear, null, Image.Type.Simple);
            Stretch(viewport.rectTransform, 12f, 10f, 12f, 10f);
            viewport.gameObject.AddComponent<RectMask2D>();

            jsonPreviewText = CreateText("JSON Preview", viewport.rectTransform, string.Empty, 13, TextPrimary, TextAnchor.UpperLeft);
            jsonPreviewText.font = monoFont != null ? monoFont : font;
            jsonPreviewText.horizontalOverflow = HorizontalWrapMode.Wrap;
            jsonPreviewText.verticalOverflow = VerticalWrapMode.Overflow;
            var jsonRect = jsonPreviewText.rectTransform;
            jsonRect.anchorMin = new Vector2(0f, 1f);
            jsonRect.anchorMax = new Vector2(1f, 1f);
            jsonRect.pivot = new Vector2(0.5f, 1f);
            jsonRect.sizeDelta = Vector2.zero;
            jsonRect.anchoredPosition = Vector2.zero;
            var jsonFitter = jsonRect.gameObject.AddComponent<ContentSizeFitter>();
            jsonFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            var jsonScroll = box.gameObject.AddComponent<ScrollRect>();
            jsonScroll.viewport = viewport.rectTransform;
            jsonScroll.content = jsonRect;
            jsonScroll.horizontal = false;
            jsonScroll.vertical = true;
            jsonScroll.movementType = ScrollRect.MovementType.Clamped;
            jsonScroll.scrollSensitivity = 24f;
            jsonScroll.verticalScrollbar = CreateScrollbar(box.rectTransform);
            jsonScroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;

            var pathText = CreateText("File Path", panel, AimAssistConfig.DefaultFilePath(), 13, TextSecondary, TextAnchor.MiddleLeft);
            pathText.horizontalOverflow = HorizontalWrapMode.Wrap;

            return panel.gameObject;
        }

        private void AddConfigButton(Transform parent, string label, Action onClick)
        {
            var buttonRect = NewRect(label, parent, typeof(Image), typeof(Button));
            AddLayout(buttonRect, -1f, 34f, 1f);
            var background = buttonRect.GetComponent<Image>();
            background.sprite = roundedControlSprite;
            background.type = Image.Type.Sliced;
            background.color = TrackColor;
            var button = buttonRect.GetComponent<Button>();
            button.targetGraphic = background;
            button.colors = Block(TrackColor, TrackHover, TrackPressed);
            var labelText = CreateText("Label", buttonRect, label, 15, TextPrimary, TextAnchor.MiddleCenter);
            Stretch(labelText.rectTransform, 8f, 0f, 8f, 0f);
            button.onClick.AddListener(() => onClick());
        }

        private void CopyJson()
        {
            if (config == null)
            {
                return;
            }

            GUIUtility.systemCopyBuffer = config.ToJson();
            SetConfigStatus("Copied!");
        }

        private void SaveConfigToFile()
        {
            if (config == null)
            {
                return;
            }

            string path = AimAssistConfig.DefaultFilePath();
            try
            {
                System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path));
                config.SaveToFile(path);
                SetConfigStatus("Saved!");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                SetConfigStatus("Save failed");
            }
        }

        private void LoadConfigFromFile()
        {
            string path = AimAssistConfig.DefaultFilePath();
            if (!System.IO.File.Exists(path))
            {
                SetConfigStatus("No saved file");
                return;
            }

            try
            {
                config = AimAssistConfig.LoadFromFile(path);
                config.Save();
                SyncControls();
                RefreshJsonPreview();
                SetConfigStatus("Loaded!");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                SetConfigStatus("Load failed");
            }
        }

        private void RefreshJsonPreview()
        {
            if (jsonPreviewText != null)
            {
                jsonPreviewText.text = config != null ? config.ToJson() : string.Empty;
            }
        }

        private void SetConfigStatus(string message)
        {
            configStatusText.text = message;
            statusClearTime = Time.unscaledTime + 2f;
        }

        private void BuildHeader(RectTransform parent)
        {
            var header = NewRect("Header", parent);
            header.anchorMin = new Vector2(0f, 1f);
            header.anchorMax = new Vector2(1f, 1f);
            header.pivot = new Vector2(0.5f, 1f);
            header.sizeDelta = new Vector2(0f, 64f);
            header.anchoredPosition = Vector2.zero;

            var title = CreateText("Title", header, "AIM ASSIST", 26, TextPrimary, TextAnchor.MiddleLeft, FontStyle.Bold);
            Stretch(title.rectTransform, 24f, 0f, 72f, 0f);

            var closeImage = CreateImage("Close", header, TrackColor, roundedControlSprite, Image.Type.Sliced);
            var closeRect = closeImage.rectTransform;
            closeRect.anchorMin = new Vector2(1f, 0.5f);
            closeRect.anchorMax = new Vector2(1f, 0.5f);
            closeRect.pivot = new Vector2(0.5f, 0.5f);
            closeRect.sizeDelta = new Vector2(36f, 36f);
            closeRect.anchoredPosition = new Vector2(-20f, 0f);
            var closeButton = closeImage.gameObject.AddComponent<Button>();
            closeButton.targetGraphic = closeImage;
            closeButton.colors = Block(TrackColor, AccentColor, AccentPressed);
            closeButton.onClick.AddListener(Close);
            var closeLabel = CreateText("Label", closeRect, "X", 18, TextSecondary, TextAnchor.MiddleCenter, FontStyle.Bold);
            Stretch(closeLabel.rectTransform, 0f, 0f, 0f, 0f);

            var divider = CreateImage("Divider", header, TrackColor, null, Image.Type.Simple);
            var dividerRect = divider.rectTransform;
            dividerRect.anchorMin = new Vector2(0f, 1f);
            dividerRect.anchorMax = new Vector2(1f, 1f);
            dividerRect.pivot = new Vector2(0.5f, 1f);
            dividerRect.sizeDelta = new Vector2(0f, 1f);
            dividerRect.anchoredPosition = new Vector2(0f, -64f);
        }

        private void BuildSettings(Transform content)
        {
            enabledToggle = AddToggleRow(content, "Enabled", value => config.enabled = value);
            strengthSlider = AddSliderRow(content, "Strength", 0f, 1f, FormatPercent, value => config.strength = value);
            fovSlider = AddSliderRow(content, "FOV Radius", 5f, 45f, FormatDegrees, value => config.fovRadius = value);
            distanceSlider = AddSliderRow(content, "Max Distance", 10f, 500f, FormatMeters, value => config.maxDistance = value);
            AddSeparator(content);
            stickySlider = AddSliderRow(content, "Sticky Slowdown", 0f, 1f, FormatPercent, value => config.stickySlowdown = value);
            snapSlider = AddSliderRow(content, "Snap Speed", 1f, 20f, FormatOneDecimal, value => config.snapSpeed = value);
            AddSeparator(content);
            boneDropdown = AddDropdownRow(content, "Target Bone", BoneLabels, index => config.targetBone = BoneValues[index]);
            priorityDropdown = AddDropdownRow(content, "Target Priority", PriorityLabels, index => config.targetPriority = PriorityValues[index]);

            AddLockOnRow(content);
        }

        private RectTransform AddRow(Transform parent, string label)
        {
            var row = NewRect("Row", parent);
            AddLayout(row, -1f, 48f);
            var layout = HLayout(row, 12f, TextAnchor.MiddleLeft);
            layout.padding = new RectOffset(12, 12, 0, 0);
            var labelText = CreateText("Label", row, label, 16, TextPrimary, TextAnchor.MiddleLeft);
            AddLayout(labelText, -1f, -1f, 1f);
            return row;
        }

        private void AddSeparator(Transform parent)
        {
            var separator = NewRect("Separator", parent);
            AddLayout(separator, -1f, 17f);
            var line = CreateImage("Line", separator, TrackColor, null, Image.Type.Simple);
            var lineRect = line.rectTransform;
            lineRect.anchorMin = new Vector2(0f, 0.5f);
            lineRect.anchorMax = new Vector2(1f, 0.5f);
            lineRect.pivot = new Vector2(0.5f, 0.5f);
            lineRect.sizeDelta = new Vector2(-24f, 1f);
            lineRect.anchoredPosition = Vector2.zero;
        }

        private Slider AddSliderRow(Transform parent, string label, float min, float max, Func<float, string> format, Action<float> apply)
        {
            var row = AddRow(parent, label);
            var control = NewRect("Control", row);
            AddLayout(control, 270f, 32f);
            HLayout(control, 10f, TextAnchor.MiddleRight);
            var slider = CreateSlider(control, min, max);
            var valueText = CreateText("Value", control, format(min), 14, TextSecondary, TextAnchor.MiddleRight);
            AddLayout(valueText, 64f, 24f);
            slider.onValueChanged.AddListener(value =>
            {
                valueText.text = format(value);
                Changed(() => apply(value));
            });
            return slider;
        }

        private Slider CreateSlider(Transform parent, float min, float max)
        {
            var sliderRect = NewRect("Slider", parent, typeof(Slider));
            AddLayout(sliderRect, -1f, 24f, 1f);

            var background = CreateImage("Background", sliderRect, TrackColor, roundedControlSprite, Image.Type.Sliced);
            var backgroundRect = background.rectTransform;
            backgroundRect.anchorMin = new Vector2(0f, 0.5f);
            backgroundRect.anchorMax = new Vector2(1f, 0.5f);
            backgroundRect.pivot = new Vector2(0.5f, 0.5f);
            backgroundRect.sizeDelta = new Vector2(0f, 6f);
            backgroundRect.anchoredPosition = Vector2.zero;

            var fillArea = NewRect("Fill Area", sliderRect);
            fillArea.anchorMin = new Vector2(0f, 0.5f);
            fillArea.anchorMax = new Vector2(1f, 0.5f);
            fillArea.pivot = new Vector2(0.5f, 0.5f);
            fillArea.offsetMin = new Vector2(6f, -3f);
            fillArea.offsetMax = new Vector2(-6f, 3f);
            var fill = CreateImage("Fill", fillArea, AccentColor, roundedControlSprite, Image.Type.Sliced);
            Stretch(fill.rectTransform, 0f, 0f, 0f, 0f);

            var handleArea = NewRect("Handle Slide Area", sliderRect);
            Stretch(handleArea, 9f, 0f, 9f, 0f);
            var handle = CreateImage("Handle", handleArea, Color.white, circleSprite, Image.Type.Simple);
            var handleRect = handle.rectTransform;
            handleRect.anchorMin = new Vector2(0f, 0.5f);
            handleRect.anchorMax = new Vector2(0f, 0.5f);
            handleRect.pivot = new Vector2(0.5f, 0.5f);
            handleRect.sizeDelta = new Vector2(18f, 18f);
            handleRect.anchoredPosition = Vector2.zero;

            var slider = sliderRect.GetComponent<Slider>();
            slider.fillRect = fill.rectTransform;
            slider.handleRect = handleRect;
            slider.targetGraphic = handle;
            slider.direction = Slider.Direction.LeftToRight;
            slider.transition = Selectable.Transition.None;
            slider.minValue = min;
            slider.maxValue = max;
            slider.value = min;
            return slider;
        }

        private Toggle AddToggleRow(Transform parent, string label, Action<bool> apply)
        {
            var row = AddRow(parent, label);
            var toggleRect = NewRect("Toggle", row, typeof(Toggle));
            AddLayout(toggleRect, 52f, 28f);

            var track = CreateImage("Track", toggleRect, ToggleOffColor, roundedControlSprite, Image.Type.Sliced);
            Stretch(track.rectTransform, 0f, 0f, 0f, 0f);
            var knob = CreateImage("Knob", track.rectTransform, Color.white, circleSprite, Image.Type.Simple);
            knob.rectTransform.sizeDelta = new Vector2(22f, 22f);

            var toggle = toggleRect.GetComponent<Toggle>();
            toggle.targetGraphic = track;
            toggle.transition = Selectable.Transition.None;
            toggle.onValueChanged.AddListener(isOn =>
            {
                ApplyToggleVisual(track, knob, isOn);
                Changed(() => apply(isOn));
            });
            ApplyToggleVisual(track, knob, false);
            return toggle;
        }

        private static void ApplyToggleVisual(Image track, Image knob, bool isOn)
        {
            track.color = isOn ? AccentColor : ToggleOffColor;
            var knobRect = knob.rectTransform;
            float anchor = isOn ? 1f : 0f;
            knobRect.anchorMin = new Vector2(anchor, 0.5f);
            knobRect.anchorMax = new Vector2(anchor, 0.5f);
            knobRect.pivot = new Vector2(0.5f, 0.5f);
            knobRect.anchoredPosition = new Vector2(isOn ? -14f : 14f, 0f);
        }

        private Dropdown AddDropdownRow(Transform parent, string label, string[] options, Action<int> apply)
        {
            var row = AddRow(parent, label);
            var dropdown = CreateDropdown(row, options);
            dropdown.onValueChanged.AddListener(index => Changed(() => apply(index)));
            return dropdown;
        }

        private Dropdown CreateDropdown(Transform parent, string[] options)
        {
            var root = NewRect("Dropdown", parent, typeof(Image), typeof(Dropdown));
            AddLayout(root, 230f, 34f);
            var background = root.GetComponent<Image>();
            background.sprite = roundedControlSprite;
            background.type = Image.Type.Sliced;
            background.color = TrackColor;

            var dropdown = root.GetComponent<Dropdown>();
            dropdown.targetGraphic = background;
            dropdown.colors = Block(TrackColor, TrackHover, TrackPressed);

            var caption = CreateText("Caption", root, string.Empty, 15, TextPrimary, TextAnchor.MiddleLeft);
            Stretch(caption.rectTransform, 12f, 0f, 28f, 0f);

            var arrow = CreateText("Arrow", root, "▼", 11, TextSecondary, TextAnchor.MiddleCenter);
            arrow.rectTransform.anchorMin = new Vector2(1f, 0f);
            arrow.rectTransform.anchorMax = new Vector2(1f, 1f);
            arrow.rectTransform.pivot = new Vector2(1f, 0.5f);
            arrow.rectTransform.sizeDelta = new Vector2(20f, 0f);
            arrow.rectTransform.anchoredPosition = new Vector2(-8f, 0f);

            var template = NewRect("Template", root, typeof(Image), typeof(ScrollRect));
            var templateImage = template.GetComponent<Image>();
            templateImage.sprite = roundedControlSprite;
            templateImage.type = Image.Type.Sliced;
            templateImage.color = BorderColor;
            template.anchorMin = new Vector2(0f, 0f);
            template.anchorMax = new Vector2(1f, 0f);
            template.pivot = new Vector2(0.5f, 1f);
            template.sizeDelta = new Vector2(0f, 180f);
            template.anchoredPosition = new Vector2(0f, -4f);

            var viewport = CreateImage("Viewport", template, Color.clear, null, Image.Type.Simple);
            Stretch(viewport.rectTransform, 4f, 4f, 4f, 4f);
            viewport.gameObject.AddComponent<RectMask2D>();

            var content = NewRect("Content", viewport.rectTransform);
            content.anchorMin = new Vector2(0f, 1f);
            content.anchorMax = new Vector2(1f, 1f);
            content.pivot = new Vector2(0.5f, 1f);
            content.sizeDelta = Vector2.zero;
            content.anchoredPosition = Vector2.zero;
            VLayout(content, 0f);
            var contentFitter = content.gameObject.AddComponent<ContentSizeFitter>();
            contentFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            var itemRect = NewRect("Item", content, typeof(Image), typeof(Toggle), typeof(DropdownItem));
            AddLayout(itemRect, -1f, 30f);
            var itemImage = itemRect.GetComponent<Image>();
            itemImage.sprite = roundedControlSprite;
            itemImage.type = Image.Type.Sliced;
            itemImage.color = Color.clear;
            var itemToggle = itemRect.GetComponent<Toggle>();
            itemToggle.targetGraphic = itemImage;
            itemToggle.colors = Block(Color.clear, TrackColor, WithAlpha(AccentColor, 0.35f));
            var itemLabel = CreateText("Item Label", itemRect, string.Empty, 15, TextPrimary, TextAnchor.MiddleLeft);
            Stretch(itemLabel.rectTransform, 12f, 0f, 8f, 0f);
            var dropdownItem = itemRect.GetComponent<DropdownItem>();
            dropdownItem.text = itemLabel;
            dropdownItem.image = itemImage;
            dropdownItem.rectTransform = itemRect;
            dropdownItem.toggle = itemToggle;

            var scrollRect = template.GetComponent<ScrollRect>();
            scrollRect.viewport = viewport.rectTransform;
            scrollRect.content = content;
            scrollRect.horizontal = false;
            scrollRect.vertical = true;
            scrollRect.movementType = ScrollRect.MovementType.Clamped;
            scrollRect.scrollSensitivity = 24f;

            dropdown.template = template;
            dropdown.captionText = caption;
            dropdown.itemText = itemLabel;
            dropdown.ClearOptions();
            dropdown.AddOptions(new List<string>(options));
            template.gameObject.SetActive(false);
            return dropdown;
        }

        private void AddLockOnRow(Transform parent)
        {
            var row = AddRow(parent, "Lock-On Key");
            var buttonRect = NewRect("Lock-On Key Button", row, typeof(Image), typeof(Button));
            AddLayout(buttonRect, 150f, 34f);
            var background = buttonRect.GetComponent<Image>();
            background.sprite = roundedControlSprite;
            background.type = Image.Type.Sliced;
            background.color = TrackColor;
            var button = buttonRect.GetComponent<Button>();
            button.targetGraphic = background;
            button.colors = Block(TrackColor, TrackHover, TrackPressed);
            lockOnLabel = CreateText("Label", buttonRect, string.Empty, 15, TextPrimary, TextAnchor.MiddleCenter);
            Stretch(lockOnLabel.rectTransform, 8f, 0f, 8f, 0f);
            button.onClick.AddListener(BeginRebind);
        }

        private Scrollbar CreateScrollbar(RectTransform parent)
        {
            var track = CreateImage("Scrollbar", parent, WithAlpha(TrackColor, 0.6f), roundedControlSprite, Image.Type.Sliced);
            var trackRect = track.rectTransform;
            trackRect.anchorMin = new Vector2(1f, 0f);
            trackRect.anchorMax = new Vector2(1f, 1f);
            trackRect.pivot = new Vector2(1f, 0.5f);
            trackRect.sizeDelta = new Vector2(8f, 0f);
            trackRect.anchoredPosition = Vector2.zero;

            var handle = CreateImage("Handle", trackRect, ScrollHandleColor, roundedControlSprite, Image.Type.Sliced);
            Stretch(handle.rectTransform, 0f, 0f, 0f, 0f);

            var scrollbar = track.gameObject.AddComponent<Scrollbar>();
            scrollbar.direction = Scrollbar.Direction.BottomToTop;
            scrollbar.targetGraphic = handle;
            scrollbar.handleRect = handle.rectTransform;
            scrollbar.colors = Block(ScrollHandleColor, ScrollHandleHover, AccentColor);
            return scrollbar;
        }

        private RectTransform NewRect(string name, Transform parent, params Type[] components)
        {
            var types = new Type[components.Length + 1];
            types[0] = typeof(RectTransform);
            Array.Copy(components, 0, types, 1, components.Length);
            var go = new GameObject(name, types);
            go.transform.SetParent(parent, false);
            return (RectTransform)go.transform;
        }

        private Image CreateImage(string name, Transform parent, Color color, Sprite sprite, Image.Type type)
        {
            var image = NewRect(name, parent, typeof(Image)).GetComponent<Image>();
            image.color = color;
            image.sprite = sprite;
            image.type = type;
            return image;
        }

        private Text CreateText(string name, Transform parent, string content, int size, Color color, TextAnchor alignment, FontStyle style = FontStyle.Normal)
        {
            var text = NewRect(name, parent, typeof(Text)).GetComponent<Text>();
            text.font = font;
            text.text = content;
            text.fontSize = size;
            text.fontStyle = style;
            text.color = color;
            text.alignment = alignment;
            text.horizontalOverflow = HorizontalWrapMode.Overflow;
            text.verticalOverflow = VerticalWrapMode.Truncate;
            return text;
        }

        private static HorizontalLayoutGroup HLayout(Component target, float spacing, TextAnchor alignment)
        {
            var layout = target.gameObject.AddComponent<HorizontalLayoutGroup>();
            layout.spacing = spacing;
            layout.childAlignment = alignment;
            layout.childControlWidth = true;
            layout.childControlHeight = true;
            layout.childForceExpandWidth = false;
            layout.childForceExpandHeight = false;
            return layout;
        }

        private static VerticalLayoutGroup VLayout(Component target, float spacing)
        {
            var layout = target.gameObject.AddComponent<VerticalLayoutGroup>();
            layout.spacing = spacing;
            layout.childAlignment = TextAnchor.UpperLeft;
            layout.childControlWidth = true;
            layout.childControlHeight = true;
            layout.childForceExpandWidth = true;
            layout.childForceExpandHeight = false;
            return layout;
        }

        private static LayoutElement AddLayout(Component target, float preferredWidth = -1f, float preferredHeight = -1f, float flexibleWidth = -1f)
        {
            var element = target.gameObject.AddComponent<LayoutElement>();
            element.preferredWidth = preferredWidth;
            element.preferredHeight = preferredHeight;
            element.flexibleWidth = flexibleWidth;
            return element;
        }

        private static void Stretch(RectTransform rect, float left, float bottom, float right, float top)
        {
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = new Vector2(left, bottom);
            rect.offsetMax = new Vector2(-right, -top);
        }

        private static ColorBlock Block(Color normal, Color highlighted, Color pressed)
        {
            var colors = ColorBlock.defaultColorBlock;
            colors.normalColor = normal;
            colors.highlightedColor = highlighted;
            colors.pressedColor = pressed;
            colors.selectedColor = normal;
            colors.disabledColor = WithAlpha(normal, 0.4f);
            return colors;
        }

        private static Color Hex(string hex)
        {
            ColorUtility.TryParseHtmlString(hex, out Color color);
            return color;
        }

        private static Color WithAlpha(Color color, float alpha)
        {
            return new Color(color.r, color.g, color.b, alpha);
        }

        private static string FormatPercent(float value)
        {
            return Mathf.RoundToInt(value * 100f) + "%";
        }

        private static string FormatDegrees(float value)
        {
            return Mathf.RoundToInt(value) + "°";
        }

        private static string FormatMeters(float value)
        {
            return Mathf.RoundToInt(value) + " m";
        }

        private static string FormatOneDecimal(float value)
        {
            return value.ToString("0.0");
        }

        private static Font ResolveFont()
        {
            var resolved = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            return resolved != null ? resolved : Resources.GetBuiltinResource<Font>("Arial.ttf");
        }

        private static Font ResolveMonoFont()
        {
            return Font.CreateDynamicFontFromOSFont(new[] { "Consolas", "Menlo", "DejaVu Sans Mono", "Courier New" }, 13);
        }

        private static Sprite CreateRoundedSprite(int size, int radius)
        {
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear
            };

            var pixels = new Color32[size * size];
            float half = size * 0.5f;
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float dx = Mathf.Max(Mathf.Abs(x + 0.5f - half) - (half - radius), 0f);
                    float dy = Mathf.Max(Mathf.Abs(y + 0.5f - half) - (half - radius), 0f);
                    float distance = Mathf.Sqrt(dx * dx + dy * dy);
                    byte alpha = (byte)(Mathf.Clamp01(radius - distance + 0.5f) * 255f);
                    pixels[y * size + x] = new Color32(255, 255, 255, alpha);
                }
            }

            texture.SetPixels32(pixels);
            texture.Apply();
            return Sprite.Create(
                texture,
                new Rect(0f, 0f, size, size),
                new Vector2(0.5f, 0.5f),
                100f,
                0,
                SpriteMeshType.FullRect,
                new Vector4(radius, radius, radius, radius));
        }

        private static KeyCode[] BuildRebindableKeys()
        {
            var keys = new List<KeyCode>();
            foreach (KeyCode key in Enum.GetValues(typeof(KeyCode)))
            {
                string name = key.ToString();
                if (key == KeyCode.None || key == KeyCode.Escape || key == KeyCode.RightShift ||
                    name.StartsWith("Mouse") || name.StartsWith("Joystick"))
                {
                    continue;
                }

                keys.Add(key);
            }
            return keys.ToArray();
        }

        private static void EnsureEventSystem()
        {
            if (EventSystem.current != null)
            {
                return;
            }

            new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
        }
    }
}
