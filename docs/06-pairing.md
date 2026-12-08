# 06 — Pairing into Apple Home

## The key gotcha: 2.4 GHz

**BK7238 is 2.4 GHz-only.** Matter commissioning hands the accessory whatever
Wi-Fi network the **phone** is currently on. The first attempts failed at the
Wi-Fi step because the iPhone was on a 5 GHz / WPA3 SSID the plug cannot join —
the accessory appeared, the "uncertified" prompt showed, then it span on
"connecting" and failed.

**Fix:** put the iPhone on the **2.4 GHz** SSID (`Eulogia-2` here) *before*
commissioning. Once paired you can move the phone back; the plug stays on 2.4 GHz
and the Apple TV / HomePod reaches it as the Matter controller.

## Steps that worked

1. iPhone on the 2.4 GHz SSID.
2. Power-cycle the plug, wait ~10 s, then **hold the button 5 s** until the LED
   slow-blinks → opens a 3-minute commissioning window. (Or power-cycle 3× within
   30 s.)
3. Home app → **+** → **Add Accessory** → **More options…** → the plug appears
   over Bluetooth.
4. Enter pairing code **3497-011-2332** (test payload: passcode 20202021,
   discriminator 3840).
5. **"Uncertified Accessory"** → **Add Anyway** (expected; test credential).
6. It joins Wi-Fi and commissions via the home hub.

## How it was confirmed from the Mac

A LAN monitor (`diag/` in the working tree, not shipped) browsed DNS-SD while the
user paired. On success it logged the plug advertising Matter:

```
_matter._tcp  | Add  ...  9248FA6016B53310-0000000082CA8608
_matterc._udp | Add  ...  F0D7AEB3FB8D27D9
```

and the service resolved to the plug's `.local` host with its link-local +
ULA IPv6 addresses, ARP still showing `192.168.10.148 → 80:64:7c:4e:a6:f4`.
(`_matterc._udp` = commissionable; `_matter._tcp` = commissioned/operational.)

## Behaviour once paired

- Short button press → toggles the relay (active ~8 s after boot).
- LED: off when unpaired, slow-blink while commissioning, solid when paired.
- 5 s hold → clears fabrics and reopens commissioning.
- Remote access + automations run through the Apple TV / HomePod home hub, as
  for any Matter accessory.
