语言：[中文](README.md) | **English** | [日本語](README.ja.md)

# Factory Data Custody

**The factory main Flash dual read was completed on 2026-12-15.** This directory retains the originals, verification manifest, and logs. Treat as private data: do not overwrite, do not publish. Bench materials are excluded by .gitignore and must be preserved separately when migrating the workspace.

- Device C1-0266 Rev A1.4, CW32L010F8U6. Two reads each went from 0x00000000 to 0x0000FFFF, 65,536 bytes each. A byte-for-byte comparison was identical, and both SHA-256 values were `0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71`.
- [First copy](C1-0266-A14-20261215-000220-741015/target/main/flash-1.bin) · [Second copy](C1-0266-A14-20261215-000220-741015/target/main/flash-2.bin) · [read manifest](C1-0266-A14-20261215-000220-741015/target/main/manifest.json) · [local verification](C1-0266-A14-20261215-000220-741015/verification.json) · [clock restore log](C1-0266-A14-20261215-000220-741015/transport.jsonl)
- The [local ZIP](C1-0266-A14-20261215-000220-741015-original.zip) contains the two session logs, two raw data files, the manifest, and the verification result: 8 files in total. [ZIP checksum](C1-0266-A14-20261215-000220-741015-original.zip.sha256). The originals and the archive are on the same computer; there is no off-site copy yet.
- Only the consistency of the main Flash data was verified. OTP, UID, the bootloader, and other configuration areas were not read, and write-back was not tested. Before restoring, confirm the target board and capacity first, then re-check the hash, calibration data, necessary configuration, write algorithm, and read-back comparison plan. A backup file is not authorization to flash.

## Custody Rules

1. Proceed to phase four only after hardware verification and user confirmation. First verify that the tool and its configuration will not automatically download, unlock, erase, or write option bytes on connect. Identify the chip, board version, capacity, and protection state read-only, and confirm the safely readable range against the corresponding official material.
2. Stop and report immediately on read protection, any anomaly, an unidentified region, an automatic-operation prompt, or unverifiable tool behavior. Do not lift protection to obtain data.
3. When reading is permitted, create a separate directory per device and time. Save Flash, the relevant configuration, and necessary non-volatile data separately. Read each readable region independently at least twice, using a new file name each time, and keep the raw logs. Do not substitute copying files for re-reading.
4. The manifest records, for each operation, date and time with time zone, board version, full chip model, capacity, debug probe and firmware, tool version and settings, region name, start address, end address (noting the boundary), expected byte count, actual byte count, file name, SHA-256, and comparison result. Check length, content plausibility, and re-read consistency; record the ranges that cannot be read.
5. Stop when results are abnormal or unverifiable. Even matching hashes do not guarantee restorability. Before the first write, separately verify the data, tools, and restricted regions needed for recovery and explain the risks. Identification and read authorization do not include any flash or protection-bit operation.

## Basis for Reading CW32L010F8U6

The [measured sequence](../docs/SWD-2026-12-14.md) includes stopping at the clock disable during the first identification and the dual read completed after separate authorization. The addresses below come from the [Xinyuan user manual Rev 1.2](../docs/sources/2026-12-14/CW32L010_UserManual_CN_V1.2.pdf) and must be re-verified when the model changes.

### Prerequisites for the First Read-Only Session

- First pass [hardware verification](../docs/hardware.md) and obtain separate authorization for the specified device, range, and time. Confirm the device is powered separately and the debug levels; lock down the debug probe's identity; check the tool version, the options actually in effect, the startup configuration, the scripts, and the chip-package debug sequence. The default configuration must not be used directly. Disable auto-unlock, erase, download, pre-debug updates, reset, halt, breakpoints, RAM-resident algorithms, and initialization scripts that write registers. If side effects cannot be ruled out, do not start a session.
- The SWD transport layer usually requires debug requests to the DP/AP and may affect power consumption. Read-only here means not modifying the target program, memory, peripheral configuration, or protection state. A debug connection must not be described as electrically zero-impact. Use a reviewed non-reset attach method. Stop if no reliable support exists.
- Identify SW-DP first. The IDCODE example value 0x0BC11477 in §23.3 of the manual can only corroborate the interface and cannot serve as the full model. §23.8 explains that deep sleep can impede connection, and Table 23-2 explains that pin multiplexing or protection can also affect SWD. On failure, record the symptom and stop; do not auto-reset, repeatedly probe, or attempt to unlock.

### Read-Only Evidence Sequence

| Purpose | Candidate range and length | Basis and stop conditions |
| --- | --- | --- |
| Read factory model | 0x001007E0–0x001007EF, 16 bytes | §24.3, parse as ASCII, keep the raw value. Stop if the model is missing, conflicting, or unreadable. |
| Verify capacity | 0x001007D8, 4 bytes Flash; 0x001007D6, 2 bytes SRAM | §24.4–5, units in bytes. Do not use an estimated capacity before verification. |
| Verify pin count | 0x001007D5, 1 byte | §24.6, compare against the photos. By default, do not read or publish the UID. |
| Check protection | FLASH_CR1.SECURITY bits 6..5 and the secure runtime library state FLASH_SDKCFR | §7.6, §7.9, §7.10. First read SYSCTRL_AHBEN (0x40004030) read-only per §4.7.11 to verify bit 1. Only if it is 1, evaluate readings at 0x40022000 and 0x40022070. Stop if the clock is disabled; do not infer from all-zero readings. Temporarily enabling the clock involves separate authorization; see the end of the document. |
| Read main Flash twice only when all conditions are met | Candidate 0x00000000–0x0000FFFF given by Table 2-1 and §7.3, inclusive of the last address, 0x10000 bytes total | Only for a confirmed 64 KiB, Level0, no secure runtime library restriction, and addresses not remapped. Stop if any condition is unclear. |

**Protection handling** Table 7-3 of the manual states that Level1/2 downgrade erases data and Level3 does not permit downgrade. The secure runtime library has its own protection. If any protection, anomaly, or tool prompt to restore or unlock appears, stop immediately and do not try other read paths. Only fields that can be independently confirmed safe to read are included in the configuration record. The boot area in Table 2-1 is not read as a whole; §7.3 makes clear that the boot program is inaccessible. Distinguish the digital signature explicitly readable in Chapter 24. For OTP and other non-volatile data, separately verify the access method, necessity, authorization, and protection scope; mark regions not proven readable as not backed up.

### Verification and Recovery Assessment

Under the same authorization, read the same addresses independently twice, saving the raw file, tool output, and error state separately; stop on an anomaly in the first read. Verify by actual length, SHA-256, and byte-for-byte comparison. Check for all 00, all FF, repeated padding, or suspicious mirroring. Check the initial stack pointer against the SRAM range per the manual's address table, and check that the reset vector's Thumb bit and address are reasonable. On anomaly, do not automatically re-read, stitch, or write back.

Retain the immutable originals, the verification manifest, and an independent copy. The recovery assessment must cover the exact part number, matching algorithm, address layout, reserved regions, configuration, calibration data, device binding, the factory image source, and a failure fallback. If no verifiable fallback exists, keep the factory device and do not include a recovery drill as part of the backup.

## Existing Tools and Boundaries

The command line of the [HID entry point](../tools/dap_info_windows.py) queries only debug-probe information. Restricted Python calls keep the same connection through the [debug port](../tools/swd_id.py); the [MEM-AP](../tools/cw32_memap.py) performs the reads specified by the [session](../tools/cw32_session.py), and the [archive module](../tools/flash_archive.py) verifies them. It accepts only CW32L010F8U6, 20 pins, 64 KiB/4 KiB. It must not reuse the previous session's ID, protection result, or mapping conclusions.

Only when the above prerequisites are met does the module call the external read function twice, recording each raw file, length, time, SHA-256, and byte-for-byte comparison result. An anomaly in the first read stops the process. An existing directory is refused for reuse. It accepts only the conservative case of read mode, Level0, and a secure runtime library register matching the manual's reset value, and the configuration still requires independent approval. The tool does not guarantee that the two reads come from independent sources, that the calibration region is complete, or that the data is restorable. The caller separately saves the tool version, parameters, raw responses, and identification and protection evidence of the real session; copies or examples must not be used to satisfy the dual read.

The [offline tests](../tests/test_swd_offline.py) use temporary directories and synthetic data and do not represent a bench backup.

### Session Conventions

1. Pass in a brand-new directory along with the board number, debug probe, tools, and settings. If the directory already exists, refuse before starting SWD. Only this session's DP ID, digital signature, and main-region mapping evidence may be used.
2. `run_session` by default checks only identification, clock, protection, and mapping; it does not read main Flash. It accepts only the vendor field ranges listed in the documentation. The session directory's session.jsonl stores time, field hex values, read block offsets, and stop status, and does not write user firmware content.
3. The backup branch is used only when the caller explicitly selects it and authorization and all conditions are met. It re-reads from address 0 twice, 64 x 1 KiB requests each time, re-checking the evidence before and after each pass. The lower layer must split by the device packet length; implicit retries and cache reuse are prohibited. The raw files and manifest handed to the archive module are in the main subdirectory. Incomplete data from a mid-transfer failure does not form a complete file; inspect the last request and error type to locate the stop point.
4. Any failure in a reading, status, length, vector, hash, or byte-for-byte check stops immediately. pair_verified is recorded only when both passes agree and the content check passes. Even then, it does not mean the backup has complete recovery conditions.

### Bench Transfer and Clock Exception (2026-12-15)

The [MEM-AP module](../tools/cw32_memap.py) works only after verifying the debug probe and DPIDR. It temporarily requests the debug power domain, checks the status, configures DP SELECT, AP CSW, and TAR, and finally withdraws this request and executes DAP_Disconnect. After identify_once is called on its own, the port is already disconnected.

- By default it does not write target memory or peripherals. With separate explicit authorization, the temporary clock-enable branch may only modify SYSCTRL_AHBEN.FLASH in a backup session with address, original-value, and read-back checks. It changes the bit from off to on only when the package, model, and capacity match and the original value is 0x30. At the end it preserves the other bits and restores this change. Writing the Flash controller, main Flash, protection bits, or CPU debug control registers is prohibited.
- Limited to the 64-byte HID data payload from the historical record. The first 4 bytes of a block-read response are a protocol header, returning at most 15 32-bit words. The address is reset on 1 KiB boundaries. Any unexpected ACK, length, register state, or address stops the process; there are no retries or automatic error clearing.
- The restore attempt is made before releasing the debug request. If the link drops or an anomaly occurs, check whether transport.jsonl actually contains ahben_restore_verified, power_request_released, and disconnected; missing entries must be reported, and archive success must not be used to infer restore success. All three were confirmed this time. The clock authorization has been used up.
- The protocol basis includes Arm [ADIv5 IHI 0031G](https://documentation-service.arm.com/static/622222b2e6f58973271ebc21), [DAP_Transfer](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Transfer.html), and [DAP_TransferBlock](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__TransferBlock.html).
