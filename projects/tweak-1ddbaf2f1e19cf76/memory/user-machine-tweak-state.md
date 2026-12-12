---
name: user-machine-tweak-state
description: The user runs their own tweak scripts on this machine; MPO, VRR, HAGS, Game Mode and G-SYNC state verified 2026-12-12
metadata:
  node_type: memory
  type: project
  originSessionId: sess_7c83468f-a371-4eb2-8a85-9a75950ca84c
---

The user dogfoods the tweak repo's scripts on this same machine (the working dir PC). Re-verified read-only on 2026-12-12 (Windows 11 Pro for Workstations Build `26300`, RTX 4070 Laptop GPU driver `32.0.16.2147`, primary display `HKC G24H3SClassic` via DP `1920x1080@240Hz`):

- **MPO (kept disabled intentionally to fix flicker):** `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\DisableMPO=1` and `HKLM\SOFTWARE\Microsoft\Windows\Dwm\OverlayTestMode=5` set (scheme A); `DisableOverlays` and `OverlayMinFPS` unset. Do not suggest restoring unless the user wants to re-test flicker.
- **DirectX / Graphics settings:** `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\HwSchMode=2` (HAGS ON); `HKCU\Software\Microsoft\DirectX\UserGpuPreferences\DirectXUserGlobalSettings` = `SwapEffectUpgradeEnable=1;VRROptimizeEnable=0;` (windowed-game optimizations ON; Windows VRR intentionally left at default OFF to avoid engaging VRR on legacy `bitblt` desktop apps).
- **G-SYNC Compatible / FreeSync Premium:** Enabled in monitor OSD (FreeSync Premium) and NVIDIA Control Panel (G-SYNC Compatible, Full screen mode, unvalidated model override checked); HDR off.
- **Game Mode (active):** `HKLM\Software\Policies\Microsoft\Windows\GameDVR\AllowAutoGameMode` unset (allowed) and `HKCU\Software\Microsoft\GameBar\AutoGameModeEnabled=1`. Legacy Win10 key `HKCU\Software\Microsoft\GameBar\AllowAutoGameMode=0` is also present from older tweaks, but Windows 11 `BroadcastDVRComponent::EvaluateAppForGameMode` checks the `HKLM` policy key AND `AutoGameModeEnabled`, so Game Mode is active.

Machine state can change as the user runs more options; re-check before assuming.
