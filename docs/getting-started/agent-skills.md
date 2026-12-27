# Agent Skills

CameraK ships two skills for coding agents, in the open [Agent Skills](https://agentskills.io) format
that Claude Code, Codex, Gemini CLI, Cursor, Android Studio and others read. They hold these docs, tested
templates and scripts, so an agent writes the 2.0 API instead of the 1.x API it saw in training.

| Skill | What it does |
|-------|--------------|
| `camerak-integration` | Adds CameraK to a project end to end: dependencies, platform setup, permissions, a camera screen, plugins, tests and checks on a device. Also reviews or extends existing 2.x code |
| `camerak-migration` | Moves a 1.x project to 2.0: rewrites coordinates and packages with a script, maps every removed symbol, and checks the behaviour that changed without a compile error |

## Install

**Claude Code**, inside a session:

```text
/plugin marketplace add Kashif-E/Kamera
/plugin install camerak@kamera
```

**Any agent**, with the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add Kashif-E/Kamera
```

**By hand**: copy a folder from `skills/` in [the repository](https://github.com/Kashif-E/Kamera) into the
directory your agent reads, such as `.claude/skills/` or `.agents/skills/` in your project.

## Use

Ask for what you want. The agent picks the skill from the request:

- "Add a camera screen that takes photos and saves them to the gallery."
- "Add a QR scanner to the check-in screen."
- "Migrate this app from CameraK 1.2 to 2.0."

## The scripts on their own

Both need only Python 3.8 or later:

```bash
# What a project needs before it can use CameraK 2.0
python3 skills/camerak-integration/scripts/inspect_project.py path/to/project

# Every 1.x use, with the section of the migration guide that replaces it
python3 skills/camerak-migration/scripts/migrate_1x.py scan path/to/project
```

## Skills that go well with these

- [android/skills](https://github.com/android/skills): Google's skills, with `android-cli` for driving a device
  or emulator, `r8-analyzer` and the AGP 9 upgrade.
- [Kotlin/kotlin-agent-skills](https://github.com/Kotlin/kotlin-agent-skills): JetBrains' skills for Kotlin
  Multiplatform builds.

## Next Steps

- [Installation](installation.md)
- [Migrating to 2.0](../migration/2.0.md)
