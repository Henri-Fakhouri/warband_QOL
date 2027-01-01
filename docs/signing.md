# Signing and publishing Warband QoL

Sign the tested **dist\WarbandQol.exe** once, after the final build. The script creates a release copy and leaves the repository build unchanged. Rebuilding changes the file and requires a new signature. The installer signature covers the download only. Generated Tracker executables have their own integrity checks and must remain unmodified.

## Prerequisites

Use the Windows SDK's [SignTool](https://learn.microsoft.com/en-us/dotnet/framework/tools/signtool-exe) and a trusted Authenticode code-signing certificate with an accessible private key. This workflow expects a Windows certificate store entry. Connect the signing token and install the provider's middleware if required. If your signing service uses its own client, follow its signing instructions and verify the resulting file before generating its checksum.

Run PowerShell from the repository root. List the certificates you can use.

```powershell
Get-ChildItem Cert:\CurrentUser\My, Cert:\LocalMachine\My -CodeSigningCert |
    Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey, PSParentPath
```

Copy your publisher certificate's thumbprint. Keep private keys, passwords and token PINs out of the repository and release assets.

## Create the release copy

```powershell
.\installer\sign-release.ps1 -Thumbprint 'YOUR_40_CHARACTER_CERTIFICATE_THUMBPRINT'
```

Add `-MachineStore` for LocalMachine or `-SignTool 'C:\path\to\signtool.exe'` for a custom SDK location. The script checks the unsigned input, selects the certificate by thumbprint, signs with SHA-256, requests a [DigiCert RFC 3161 timestamp](https://knowledge.digicert.com/general-information/rfc3161-compliant-time-stamp-authority-server), verifies the timestamp and signer, then writes a new SHA-256 checksum. Signing requires network access to the timestamp service. A signature identifies the publisher and does not guarantee that Windows will suppress warnings.

Only proceed after successful verification. If signing fails, archive the failed output outside the release folder before retrying. Test the signed copy on a clean Windows installation.

## GitHub Releases

1. Push the tested source commit. Open [New release](https://github.com/Henri-Fakhouri/warband_QOL/releases/new) and target that commit with the new tag `v1.1.0`. Keep the existing v1.0.0 tag.
2. Use **Warband QoL v1.1.0** as the title and paste the [release notes](release-notes.md). Save a draft.
3. Attach only **release\v1.1.0\WarbandQol.exe** and **release\v1.1.0\SHA256SUMS**. The checksum in dist belongs to the unsigned build.
4. Verify the draft attachments, version and target before publishing. See [GitHub's release guide](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).
