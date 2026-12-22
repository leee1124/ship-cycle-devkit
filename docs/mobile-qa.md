# Mobile visual QA

Part of the `sc-qa` skill, kept here so that the skill stays short. Read it when a mobile nature changes what a screen shows, or changes navigation or saving.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
A release build and a full suite are heavy: run them under overlay `env.heavyLock`; an emulator is
long-lived, so check headroom and launch it detached, never building while it runs on a tight host
(`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`). A lock-wait timeout leaves the QA step **not run**, reported.
Native UI changes **can** be verified automatically when an emulator/simulator is available: drive the
app, capture the screen, and let a vision agent read it — a real "agent sees the UI and iterates" loop,
not just a manual checklist. Two setup traps eat hours if unanticipated — surface them in PREFLIGHT for a
mobile nature:
- **Local dev-client build toolchain pin.** A managed-workflow prebuild can emit a build tool (e.g.
  Gradle) **too new** for the framework's own plugins, which reference an API the newer tool removed → the
  build fails before any screen renders. Pin the build tool to the version the framework supports.
- **Bundler ↔ device networking.** When the dev env and the emulator live in different network namespaces
  (e.g. a Linux dev env + a host-run emulator), the standard `adb reverse`/localhost path can point the
  device at the wrong host and the client gets an empty-stream error. Bind the bundler to all interfaces
  and point the dev client at the dev env's reachable IP directly.
- **Capture**: `adb exec-out screencap -p > shot.png` (binary-safe) → the vision agent reads the PNG.
  Loop: change → reload → capture → read → assess.
- **Human login (#153).** If a flow needs the owner to log in, check that precondition before taking the heavy
  lock and never hold the lock while waiting (state `waiting-owner` if it must be held). Tell the owner in one
  line: tab-title marker, port, URL (§`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md` — Human preconditions). The
  wait has a timeout; on expiry release the lock, record G9 as `degrade` (the checks are undetermined, on the pre-merge manual gate) and notify the coordinator.
- **Auth-gated screens**: get past the gate with the real backend's signup/login to obtain a token — a
  shell can't inject a token into the device's encrypted store. Snapshot the authed state to reuse.
- **Cheaper tier — component isolation (CDD).** Booting the whole app per iteration is the expensive path.
  For component/layout/token regressions, render components **in isolation** (e.g. a Storybook via
  react-native-web) and screenshot them in a **headless browser** — no native build, no emulator, far
  cheaper per shot. Two caveats: (1) it **complements, not replaces** the emulator pass — react-native-web
  drops native-only modules and isn't pixel-identical to native, so whole-app/native visual QA stays an
  occasional top tier; (2) the real token sink is **loop discipline**, not the harness — use the vision loop
  to verify *"does it render / did we break it"*, **not** to iterate subjective aesthetics ("nudge left,
  darker", which doesn't converge and burns tokens). Pin aesthetics in design tokens + acceptance criteria
  up front, where they settle cheaply.
- **Cold-start check (#177).** For each changed screen or flow: force-stop the app, launch it, reach the screen the
  way a user does, complete its main action (save, submit, go back) and confirm where the app lands. Repeat from a
  deep link when the screen has one; a push notification launch goes on the manual checklist. Use a release build when this environment can make one, else a
  dev build and say so. Tests can preset a navigation stack a real launch does not have, so a green suite does not
  cover this. Not run → a pre-merge manual-gate item, G9 `degrade`.
- Still not verifiable this way: camera/scanner, platform health APIs, push, native share/file pickers →
  those go on the on-device manual checklist below. Fall back to that checklist entirely only when **no**
  emulator/simulator can be stood up.
