# Code signing the Windows build

Unsigned programs from a new publisher trigger Microsoft SmartScreen ("Windows protected your PC") and are more likely to be flagged by antivirus software. Signing proves who published the files. The build is already set up to sign `DQuestReview.exe` and the installer as soon as a certificate is available.

## What the build already does without a certificate

- Builds PyInstaller's bootloader from source instead of using the shared prebuilt one, a common cause of antivirus false positives.
- Writes publisher, product, version and copyright details into `DQuestReview.exe` and the installer (visible in the file's Properties → Details).
- Scans the finished files with Microsoft Defender and shows a warning on the build if anything is flagged.

## Getting a certificate

The certificate is issued to the **legal owner** of the software (you or your company), after an identity check.

- **Microsoft Trusted Signing** (Azure): usually the cheapest option, a monthly fee. Check eligibility for your country and for organisation or individual sign-up first. It signs through an Azure account rather than a .pfx file, so the build steps would be switched to Microsoft's `azure/trusted-signing-action`. Ask for this change when you have the account.
- **A certificate authority** (for example Sectigo, DigiCert or SSL.com), a yearly fee. New certificates are delivered on a hardware token or through the authority's cloud signing service. Follow their instructions for automated (CI) signing. If they give you a `.pfx` file, use the steps below.

## Using a .pfx certificate with this build

1. Convert the certificate to base64. In PowerShell on your PC:

   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\to\certificate.pfx")) | Set-Clipboard
   ```

2. In GitHub: repository **Settings → Secrets and variables → Actions → New repository secret**:
   - `WINDOWS_CERT_PFX`: paste the base64 text.
   - `WINDOWS_CERT_PASSWORD`: the certificate's password.
3. The next build signs both files automatically, with a timestamp so the signatures stay valid after the certificate expires.

Never commit the certificate or its password to the repository.

## If Microsoft Defender flags a release

Submit the files as a false positive at <https://www.microsoft.com/wdsi/filesubmission> (choose **Software developer**). Upload the installer and, in a separate submission, `DQuestReview.exe` from the portable zip. Microsoft usually replies within a few days, and once cleared, the block disappears for everyone.
