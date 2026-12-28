语言：[中文](NOTICE.md) | **English** | [日本語](NOTICE.ja.md)

# License and Third-Party Component Notice

## Original Code in This Repository

Copyright belongs to the project author and is licensed under the **GNU General Public License v3.0 (GPL-3.0)**. See [LICENSE](LICENSE).

Your own code is mainly: `firmware/` (application, font library, hourglass, e-paper driver, board-level entry), `tools/` (build, read-only identification, backup, programming, calibration), `tests/`, `prototype/`, `docs/`, `Photos/`.

## Third-Party Components (**Not GPL-3.0**; each retains its original license)

When using this project, note the original licenses of the following components:

| Component | Location | Notes |
| --- | --- | --- |
| Arm GNU Toolchain 14.3.Rel1 | Not distributed with the repository; download it yourself | Arm proprietary license |
| ChipOne (Wuhan Xinyuan) CW32L010 standard peripheral library V1.1.0 | Not distributed with the repository | Wuhan Xinyuan Semiconductor license |
| CMSIS_5 5.9.0 (`CMSIS/Core/Include`) | Not distributed with the repository | Apache-2.0 |
| E-paper waveforms / initialization parameters | `firmware/`, `tools/c1_waveforms.py` | From factory board-level materials |
| **Factory firmware and backups** | `backup/` (`C1-0266-A14-*`) | **Copyright belongs to the original vendor; for backup and restore reference only, not GPL-3.0, and may not be redistributed** |

## Disclaimer

The factory firmware backup **does not guarantee recoverability** and does not constitute any license to use it. This project is for learning and exchange only, provided "as is" under GPL-3.0 with no warranty of any kind.
