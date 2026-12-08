# 02 — Getting the plug's own cloud keys (summary)

Reaching Tuya's LAN-OTA path (the only wireless way onto the device while it ran
stock firmware) needs two owner-held secrets: the device's **`localKey`** (used
for the LAN session) and its **`secKey`** (used to compute the OTA
completion HMAC). Tuya's public OpenAPI serves `localKey` to the account owner,
but **not** `secKey` — that one has to come out of the phone app's own storage.

This repository documents the *process*. **It contains no key values** — not the
`localKey`, not the `secKey`, not the decoded key/value store. Those are the
owner's per-device credentials and stay off the repo (and out of this file).

## What the extraction run did (summarised)

A prior assisted session ("Codex") performed the extraction on the owner's own
Tuya/Smart Life account and device. In outline:

1. **Ran the Smart Life app in a rooted Android emulator**, signed into the
   owner's own account, with the plug already added to that account.
2. **Pulled the app's on-device storage** — Tuya's app keeps per-device records
   in MMKV databases (e.g. the `smartlife-mmkv` set, a device-record archive,
   and a global security key blob).
3. **Decoded those records** to recover the device entry, which carries the
   `uuid`, `localKey`, and the `secKey` for this specific plug.
4. **Saved the result locally**, outside this repository, as the single input
   the reflash tooling takes as an argument.

The reflash tooling (wulfftech/tuya-devices-research) is explicitly written to
*take `secKey` as an argument* rather than fetch it, precisely because this
step is the one credential the cloud API won't hand over. That tool's own docs
cover the LAN handshake and the completion-HMAC maths in detail.

## Two gotchas worth recording

- **`secKey` is used as raw 16 ASCII bytes** (`sec_key.encode()`), **not** as
  hex. A 16-character `secKey` is correct — do not expect 32 hex chars.
- The decoded KV store is **AES-ECB with a static family key** (not a per-device
  secret); the same mechanism is documented independently by a public CVE on
  another product using this module. Decoding it is how you read *your own*
  device's keys back out — it is not an account compromise.

## Why this is legitimate

This is the owner extracting their own device's credentials from their own
account to reflash their own hardware. No key is shared or published. The BK7238
bootloader has no code signing; `secKey` gates an *integrity* check on the OTA,
not an authentication barrier (see docs/05).

## Alternative that needs no keys

If you don't want to touch the app at all, the **UART serial route** (open the
case, flash over a 3.3 V USB-serial adapter) needs no cloud credential whatsoever
— see docs/07. The wireless route in this repo is what *avoids* opening the case;
it is not the only way in.
