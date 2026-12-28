语言：[中文](AGENTS.md) | **English** | [日本語](AGENTS.ja.md)

# Pixel Hourglass Development Constraints

## Getting Started and Handoff

- Read README, docs/requirements.md, docs/hardware.md, docs/PROGRESS.md, docs/DECISIONS.md, and prototype/day-progress-v10.1.html first. Review the relevant source and tests, and establish a baseline before making changes. When devices are involved, also read backup/README.md, the original manuals, and photos. Project status follows the progress table and the user's latest confirmation.
- The V10.1 HTML is the only visual baseline. Do not change the UI, functionality, or refresh strategy without the user's confirmation. 400×200 is only a logical canvas. Distinguish vendor claims, images, inferences, and actual measurements; do not guess chips, registers, pins, voltages, drivers, SDKs, or tool support.
- Until the hardware arrives, do offline work only. You may modify project source and docs, compile, test, and analyze the local environment and logs. Before installing software or drivers, downloading over the network, changing system configuration, or requesting administrator privileges, explain the purpose and get consent. Past project authorization for Zig, Arm GNU, the ChipOne standard library, and CMSIS headers is limited to the scope agreed each time and does not cover future downloads.
- Record changes, actual test results, unverified items, and next steps for each phase; record important decisions in docs/DECISIONS.md. Keep factory materials, original images, and backups; do not overwrite. Do not publish purchase screenshots containing personal information.
- The user is new to embedded systems. When hands-on work is needed, give one action at a time, explain the purpose, the operation, the success symptom, and the failure handling, and wait for feedback. The assistant performs operations that the terminal can complete safely.

## Hardware Boundaries

- Get the user's confirmation before the first connection and any hardware access. DAPLink detection alone does not connect the clock, and the debugger firmware is not modified. Before connecting the target board, verify the actual model, pin pitch, wiring, clamping, power, signal levels, and debugger compatibility. If conditions are not confirmed, do not connect, do not instruct power-on, do not judge by wire color, and never adjust while powered.
- CR2032 is not rechargeable. USB 5V to the target board, reverse charging, and unconfirmed dual power are forbidden. Leave the DAPLink 3V3 and the target 3V unconnected; do not guess power or reference uses. RST is not connected for now.
- The first SWD session is read-only identification and a double-read backup per backup/README.md. First confirm the tool will not automatically download, erase, unlock, or write configuration. Stop and report immediately on read protection, read anomalies, an unverifiable backup, or unclear behavior. Automatic unlock, full-chip erase, and option-byte writes are forbidden.
- A backup does not guarantee recoverability. State the recovery plan and risks before the first write. Every erase, program, unlock, option-byte, or protection-configuration change requires separate explicit authorization, including retries. Never automatically retry destructive operations. The on-screen display retry rules do not apply to these operations.
