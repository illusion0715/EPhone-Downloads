# Publishing future EPhone installers

The Android source and signing keys remain in the private project. Use the existing private signer and its APK identity, size, signature, and updater checks. Stage the signed APK at the new immutable HTTPS download path on the existing origin. Keep the previous latest.json until the new release asset is verified.

Add only its public basename, signed byte count and SHA-256 to packages.json. Run the archive workflow in bulk mode. Existing assets are validated and skipped. The runner downloads the staged installer from the fixed origin and verifies the original hash before upload; it checks the release asset digest afterward. Never overwrite an existing release asset.

Verify a complete anonymous download, checksum and resumed byte range. Add that filename to the origin's exact archive routing map, verify the stable origin URL, then atomically publish latest.json with the stable domain URL. Remove the exact staging file after this check and retain the previous manifest. A missing or invalid asset must stop the release. Public source archives here contain only distribution tooling and public metadata.
