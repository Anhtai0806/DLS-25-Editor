# DLS25 roster synchronization and division Allstar lineup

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

`roster_sync_patch.py` pins input and output SHA-256 and refuses other builds.
It upgrades both the original DEX and the previous roster-only guard.
It is idempotent on the tested patched DEX. The patch changes no native library or
catalog asset. No Java/Android tools are required by the running Editor.

To rebuild, run `installer/build_roster_sync.py` with `--apk`, `--apktool`, `--sdk`,
`--java` and `--output`. It uses Android platform/build-tools 36 and Apktool 3.0.3.
Review `version.json` against the pinned digests before replacing `classes5.dex`.
Use an APK with the original DEX as the build input (not an already patched APK).
`installer/RosterSync25Test.java` runs via Android `app_process`; supplying the
patched DEX path also tests the actual private OfflineGame26 merge hook.

Live regression checked on the debug 12.250 (127) ARM64 build on 02/12/2026:
replaying identical cached native modifications reversed a starter on the original
APK but preserved the intended lineup/roles with the guard. A subsequent in-game
starter swap and captain change persisted across two cold starts with the marker
cleared. Test profiles and caches were restored afterward; the tested guard stayed installed.

`AllstarLineup25.java` fills `Prf.AsL.PID`, which the native division Allstar match
uses instead of team 504's ordinary `teamplayerlinks.dat` roster. The offline profile
previously retained eighteen zero IDs, so every slot resolved to Manuel Almunia.
Hooks run on game initialization and after request/season updates, before `PrD`
is serialized. They only act when the next Career fixture includes team 504.

The generated 4-4-2 squad has eleven starters and seven substitutes, including a
second goalkeeper. Selection uses the current division's club memberships in the
catalog, prefers natural positions then rating within the required position group,
and excludes owned, hidden, retired, unavailable and special players. PID breaks
rating ties so repeated requests produce the same squad. Selection publishes only
a complete squad and does not change ownership, stats, money or Career progress.
This is a local division selection, not a reconstruction of the official server's
season-performance ranking.

`installer/AllstarLineup25Test.java` runs from the built `test.dex` with a saved
profile and matching catalog as arguments. Optional arguments are the patched
game DEX and config JSON: these exercise the actual constructor and SIGNIN hooks.
The checks cover all eight divisions, unique IDs, positions, goalkeeper reserve,
new ownership, deterministic selection, unrelated fields and atomic failure.

Live Allstar verification on 02/12/2026: the installed game displayed eleven
different starters, loaded the stadium and played to 01:52 against Allstar XI.
After the short test, the pre-match profile and native save caches were restored
byte for byte. A cold start retained the repaired eighteen-player AsL. Currency,
owned cards, manager, registry, Career, season and completed-match history matched
the backup; all three private native data tables were unchanged. Only classes5.dex
changed in the APK. The full match and promotion after its result were not played.
