// PANELESS: Firefox defaults for the Pixelbook 2017 (EVE) only. Installed by pixelbook-power-defaults.
// Intel HD Graphics 615 decodes H.264, HEVC, VP8 and VP9 in hardware, but not AV1. When Firefox says it
// can play AV1, YouTube and others may send it, and the CPU has to decode it. Without AV1 they send VP9 or H.264.
// This is a default, so about:config can still turn it back on: media.av1.enabled = true
pref("media.av1.enabled", false);
