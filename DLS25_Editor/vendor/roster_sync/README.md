# DLS25 roster synchronization

`RosterSync25.java` supplies three hooks in the checked `classes5.dex`:

- Before request index conversion, an `editor_roster_sync25` marker blocks queued
  `PMd.Prf.DrT.Man` and `Pl` edits whose indices belong to the previous roster.
  Other modifications and queued operations are preserved.
- A successful SIGNIN removes the marker in the prepared state that is saved
  atomically. Failed requests do not consume it. Normal game edits resume afterward.
- When `mergeClientChanges` rejects a lineup, it also rejects the associated role,
  formation and manager settings rather than applying them to a different lineup.

In Python, call `roster_sync.synchronize(prepared_profile, previous_manager)` after
editing ownership and LU. `previous_manager` is the manager snapshot from before
the edit. The function verifies owned-card membership, synchronizes DSPl while
preserving existing registration fields, moves benched/departed players' roles to
their starting-slot replacements, and marks changed lineups/roles for the handshake.
Existing invalid roles without a known replacement use an active outfield player.
It does not implement transfer prices, facility capacity or minimum-squad rules.

`editor.prepare_batch` runs synchronization on its copy. `App.apply` includes the
checked DEX patch whenever the prepared profile needs the handshake, before writing
the profile. The existing APK/profile backup and rollback cover both changes.
Do not write the marker to an unsupported/unpatched APK independently.

`roster_sync_patch.py` pins both input and output SHA-256 and refuses other builds.
It is idempotent on the tested patched DEX. The patch changes no native library or
catalog asset. No Java/Android tools are required by the running Editor.

To rebuild, run `installer/build_roster_sync.py` with `--apk`, `--apktool`, `--sdk`,
`--java` and `--output`. It uses Android platform/build-tools 36 and Apktool 3.0.3.
Review `version.json` against the pinned digests before replacing `classes5.dex`.
`installer/RosterSync25Test.java` runs via Android `app_process`; supplying the
patched DEX path also tests the actual private OfflineGame26 merge hook.

Live regression checked on the debug 12.250 (127) ARM64 build on 02/12/2026:
replaying identical cached native modifications reversed a starter on the original
APK but preserved the intended lineup/roles with the guard. A subsequent in-game
starter swap and captain change persisted across two cold starts with the marker
cleared. Test profiles and caches were restored afterward; the tested guard stayed installed.
