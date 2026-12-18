# Authentication and secrets

For RTC, use App ID and App Certificate or the supported token flow. Restrict browser tokens to RTC and RTM. Keep the certificate and REST authorization on the server. Numbers, phone calls and campaigns require Customer ID and Customer Secret with App ID. Reject token-only phone operations before HTTP and explain which keys to configure.

For saved BYOK providers use `secret_ref`. Inline credentials are for ephemeral runs. Keep credentials out of provider parameters, logs and recorded fixtures. Test with dummy credentials and stubbed HTTP. Never dial a live campaign for a smoke test.

See [authentication](../../getting-started/authentication.md) and [provider rules](../L2/provider-integration.md).
