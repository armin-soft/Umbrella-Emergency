# Unified Hiddify subscription

Add this URL as a subscription in Hiddify:

`https://raw.githubusercontent.com/armin-soft/MahsaUnifiedSubscription/main/all.txt`

GitHub Actions rebuilds `all.txt` from the upstream feeds every six hours. The
workflow can also be started manually from the repository's Actions tab. It
only publishes a change when the collected configuration list differs.

The generated feed combines the MahsaNet MCI and MTN feeds with public feeds
from 0xRadikal, Pusheen-V2Ray, MatinGhanbari, barry-far, NiREvil, and the
ZikkO free Hiddify feed. Entries are deduplicated and encoded as a standard
base64 V2Ray subscription.
