---
title: Jeep WK2 2019 Alpha-Long Port
slug: jeep-wk2-2019-alpha-long
companions:
  - envelopes.md
sources: []
assumptions:
  - DAS_3 ACC_DECEL sign matches observed stock ACC (negative brake, positive accel request).
  - Pacifica fusion radar DBC scales apply to WK2 2019 EU CRD (20/20 track addrs present on bus 1).
  - Standstill/hold/resume envelopes can start from existing Jeep brake-hold bounds until ACC-to-stop logs arrive.
open_questions:
  - Exact ACC_GO / ACC_STANDSTILL bit timing on this WK2 pending Alexey ACC-to-stop capture.
---

# Jeep WK2 2019 Alpha-Long Port

## Why

StarPilot supports WK2 2019-21 as `JEEP_GRAND_CHEROKEE_2019` (US 3.6 gas) and `JEEP_GRAND_CHEROKEE_2019_EU_CRD` (EU CRD Overland air). Alexey’s car needs admin-reviewable alpha-long so OP can own longitudinal while engaged, fuse OEM radar with vision, and keep OEM AEB/radar alive. firestar will merge only a lean community PR.

## Capabilities

- **CAP-1** Enable alpha-long toggle for WK2 2019 only.
  - intent: Show and honor Experimental/Alpha Longitudinal for this fingerprint.
  - success: `alphaLongitudinalAvailable=True`; with alpha on, `openpilotLongitudinalControl=True` and `pcmCruise=False`; with alpha off, stock ACC retained.
- **CAP-2** Cooperative DAS_3 longitudinal actuation.
  - intent: While alpha-long engaged, command gas/brake via DAS_3 within measured OEM envelopes.
  - success: Moving accel/decel follows planner within locked caps; cancel/gas/brake/gear withdraw; no dual DAS_3 owners.
- **CAP-3** OEM radar fusion (blocked on validation).
  - intent: Parse stock radar tracks into `radarTracks` alongside vision **without** reintroducing #26842 false planner FCWs.
  - success: offline WK2 route proves sane tracks vs vision; then `radarUnavailable=False`; radar ECU never disabled.
  - interim: keep `radarUnavailable=True` even when bus1 track addrs are present.
- **CAP-4** Jeep Brake Hold Galaxy toggle.
  - intent: Eligible WK2 can toggle Jeep Brake Hold when stock ACC (alpha long off).
  - success: `_feature_authority("vehicle")` uses Chrysler `brake_hold_supported`.
- **CAP-5** Lateral stability hygiene.
  - intent: Reduce high-speed ping-pong risk on this platform.
  - success: Jeep PID high-speed gains reduced vs prior; no torque-limit increase.
- **CAP-6** Admin-ready lean delivery.
  - intent: PR contains only modified port files + required tests/docs.
  - success: Checklist evidence, safety tests green, rollback = disable alpha long.

## Constraints

- Must not violate panda safety / DM / dual-long-owner rules.
- LONG safety param distinct from Jeep brake-hold word `4`.
- AOL stock-ACC admission must still work when alpha long is available but off.
- StarPilot-only; no OpenClaw.
- Preserve OEM AEB/FCW message classes beyond existing Chrysler safety.

## Non-goals

- Alpha long for all Chrysler/Ram platforms in this PR.
- Dual stock+OP DAS_3 command owners.
- Disabling the forward radar ECU.
- Waiting on ACC-to-stop logs before first implementation.

## Success signal

Device with alpha long on engages OP long in a controlled area using vision+radar leads, respects cancel/pedals, shows Jeep Brake Hold when alpha off, and PR diffs only the touched port surface for firestar review.

## Gap status (2026-11-28 logs: routes `0000000b`, `0000000e`)

1. **Closed — stop/hold/resume.** Six stock-ACC stops, all held and resumed with no driver input (holds 1.4–45.4 s). Stock sets `ACC_STANDSTILL` ~2–4 s before the stop, steps `ACC_DECEL` to −2.0 ~0.2 s after, times out after ~2 s (`ACC_ACTIVE`→0, 0x346=0x13); OP 100 Hz −2.0 frames bridged every hold (ESP_2 `DAS_REQ_ACTIVE` ~97–100%). Resume: ~120 ms `ACC_GO`, motion 1.2–1.7 s later. Envelopes rebuilt (see `envelopes.md`).
2. **Closed — not implementing DAS_4 TX.** Stock DAS_4 set speed already follows the stalk (+1 km/h per click; `ACC_STATE` 3/4) because stock ACC engages on the same buttons. DAS_4 has no counter, so injection would flicker, and it carries FCW bits. Limitation: HUD shows the stock set speed if OP's target diverges.
3. **Closed — radar stays off (`radarUnavailable=True`), OEM radar used via DAS_3.** Raw track parse reproduces #26842 (2,620 in-path TTC<2.5 s ghost samples over 580 s with no real lead); filters reach 0 ghosts but cover only ~9% of lead time and lateral scale is unverifiable. Instead: OEM FCW (0x346 bit5) → `stockFcw` + yield; firm stock ACC braking (< −1.0 m/s²) is a floor on OP while moving.
4. **Open — next on-device alpha-long smoke.** The 2026-11-29 drive (routes 00000011, 00000012, 00000017, 00000019) engaged alpha long and exposed two DAS_3 owners, SET+/RES blocked on the first engage, a ~6 m stop that closed to ~2.5 m, a stock standstill bit delaying launch, and one-line centering that followed a guessed line. Those are fixed in this branch and still need a drive. `minSteerSpeed` stays 17.5. Engine FW `68422857AD` exact-matches `JEEP_GRAND_CHEROKEE_2019_EU_CRD` (eu_crd_overland_air: 2522 kg / 570 Nm); other WK2 engine FW → `JEEP_GRAND_CHEROKEE_2019` (us_36_gas: 2153 kg / 353 Nm). Shared Nov 28 accel/torque feedforward lives in `wk2/platform.py`.
5. **Out of scope — auto high beam.** No high-beam use in any route (DAS_6 `AUTO_HIGH_BEAM_ON`, BCM high-beam bits constant).

PR stays **draft** until (4) is done.
