# Security Policy

## Supported Versions

Only the latest tagged release on the `main` branch receives security updates and fixes:

| Version | Supported |
| :--- | :--- |
| `1.0.x` (`@v1`) | ✅ Supported |
| `< 1.0.0` | ❌ Unsupported |

## GitHub Action Token & Permissions

When used in a GitHub profile workflow (`uses: GitOmii404/sakura-bonsai@v1`):

- **Public profile activity**: The built-in `${{ secrets.GITHUB_TOKEN }}` is sufficient to query public GitHub GraphQL/REST contribution activity for `github.repository_owner`.
- **Workflow permissions**: Only `contents: write` is needed in your profile workflow so the workflow itself can commit the updated `bonsai/bonsai.gif` back to your profile repository.
- **No external telemetry**: Sakura Bonsai never transmits tokens or user data anywhere other than GitHub's official API (`api.github.com`).

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Instead, report vulnerabilities privately via:
- **GitHub Private Vulnerability Reporting** (under the repository's **Security** tab), or
- **Email**: [ommagar414@gmail.com](mailto:ommagar414@gmail.com)

Include steps to reproduce, the workflow/CLI version involved, and any relevant output. You can expect an initial acknowledgement within **72 hours**.
