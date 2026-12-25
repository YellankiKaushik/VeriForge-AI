# Workspace consolidation

The standalone `VeriForge-AI` folder is the authoritative development and release workspace. It uses SHA-256 Git objects and tracks `origin/main`. Open this same folder in Codex Desktop or Google Antigravity.

The original SHA-1 workspace and its nested release worktrees were inspected and preserved in place as local archives. Their Git worktree links and Iceberg absolute file references make moving them unsafe. Do not start those copies while using the canonical workspace. The older SHA-256 release and handover branches were compared. The handover included the later security, accessibility and verification changes.

The original SHA-1 repository contains local work branches with unique commits. They remain in the archive. The standalone release has no obsolete local branches or remote branches beyond `main`. Its temporary clone branch was removed after switching to the identical `main` commit. Remote-tracking references were pruned during setup.

The previous local services were stopped before rotating the two existing bootstrap secrets and revoking their active sessions. No secret values were recorded. The canonical workspace generated a new private bootstrap secret on first startup. Existing application data was retained.
