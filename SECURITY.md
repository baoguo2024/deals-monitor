# Security Policy

## Reporting a Vulnerability

If you discover a security issue (for example, XSS in the rendered dashboard, unsafe URL handling, or secret leakage in workflow logs):

1. Please **do not** open a public issue containing exploit details or exposed secrets.
2. Use GitHub's private vulnerability reporting on the repository's **Security** tab, or contact the maintainer directly via GitHub.
3. Provide reproduction steps and affected file paths so the issue can be patched promptly.

## Best Practices for Users

- Always store webhook URLs, signing secrets, and API tokens in **GitHub Actions Secrets**, never in `config/sources.json` or committed files.
- Keep your fork's workflow permissions limited to `contents: write`.
