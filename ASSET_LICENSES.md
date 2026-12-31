# Asset Licences and Attribution

All third-party assets redistributed in `assets/personal_rifle/` and embedded in `dist/WarbandQoL-Setup.exe` are released under **CC0 1.0 Universal (Public Domain)** and were adapted specifically for Mount & Blade: Warband 1.174 + WSE2 x64 1.1.5.9. No proprietary assets from other games are included.

## 3D Models and Textures

| Asset | Output File(s) | Original Source | Author | Licence | Adaptations |
| --- | --- | --- | --- | --- | --- |
| Classic wooden-stock hunting rifle, bolt, trigger, 7.62mm cartridge & spent casing | `Resource/warband_qol_rifle.brf` (`qol_hunting_rifle`, `qol_hunting_rifle_inv`, `qol_rifle_magazine`, `qol_rifle_cartridge`, `qol_rifle_bullet_fly`, `qol_rifle_casing`) | [Poly Haven — Bolt Action Rifle 7.62](https://polyhaven.com/a/bolt_action_rifle_7_62) | Mateusz Sadek | CC0 1.0 Universal | Excluded optical scope and cloth wrap nodes; aligned grip/barrel to Warband weapon axes; added compact 6-round blued-steel hunting magazine; authored 3-frame bolt-cycling vertex animation; trimmed bullet tip for spent brass casing mesh. |
| Rifle diffuse, normal, and specular maps | `Textures/qol_hunting_rifle_diff.dds`, `qol_hunting_rifle_n.dds`, `qol_hunting_rifle_s.dds` | [Poly Haven — Bolt Action Rifle 7.62](https://polyhaven.com/a/bolt_action_rifle_7_62) | Mateusz Sadek | CC0 1.0 Universal | Resized to 1024×1024 DXT1 `.dds`; flipped normal green channel for DirectX 9; derived specular map from AO/Roughness/Metallic channels. |

## Audio

| Asset | Output File(s) | Original Source | Author | Licence | Adaptations |
| --- | --- | --- | --- | --- | --- |
| Rifle discharge & mechanical cycle | `Sounds/qol_rifle_shot.wav` | [OpenGameArt — Gunshot Sounds (`mosin.wav`)](https://opengameart.org/content/gunshot-sounds) & [Gun Reload Sound Effects](https://opengameart.org/content/gun-reload-sound-effects) | Vincent Sevedge / Brian MacIntosh (BMacZero) | CC-BY 3.0 / CC0 1.0 | Extracted real 7.62×54mmR Mosin-Nagant rifle discharge trimmed to 0 ms onset, resampled to 44.1 kHz 16-bit mono, peak-normalized, mixed subtle mechanical cycle click at +115 ms. |
| Empty magazine trigger click & magazine insert | `Sounds/qol_rifle_empty.wav`, `Sounds/qol_rifle_mag_in.wav` | [OpenGameArt — Gun Reload Sound Effects](https://opengameart.org/content/gun-reload-sound-effects) | Brian MacIntosh (BMacZero) | CC0 1.0 Universal | Resampled to 44.1 kHz 16-bit mono, trimmed and normalized. |
| Magazine removal & reload completion | `Sounds/qol_rifle_mag_out.wav`, `Sounds/qol_rifle_reload_done.wav` | [OpenGameArt — Gun reload sounds](https://opengameart.org/content/gun-reload-sounds) | SpringySpringo | CC0 1.0 Universal | Resampled to 44.1 kHz 16-bit mono, segmented into mag-out and bolt-rack/reload-complete cues. |
| Brass casing impact clink | `Sounds/qol_rifle_casing.wav` | Procedural synthesis (`engine/personal2/rifle_assets.py`) | Warband QoL project | CC0 1.0 Universal | Synthesized dual-bounce brass resonance ping at 44.1 kHz 16-bit mono. |
