# Product

<!-- impeccable:product-schema 1 -->

## Platform

Web UI and REST API

## Stack

FastAPI service with static HTML, CSS and JavaScript modules; local Thai and English speech models.

## Users

Staff check how an announcement sounds before use. Developers call the API and inspect the selected voice and settings.

## Product Purpose

Plugin Speechify Free turns Thai or English text into speech, with reading rules for numbers, dates and times, and a
local page for trying voices and saving audio.

## Positioning

Text is normalized before it reaches a speech engine. Supported languages are Thai and English only; unsupported
language tags are rejected by the API. Nothing is translated.

## Operating Context

Speech is generated on the machine running the service. Voice models are downloaded from their upstream sources and
checked by SHA-256. The trial mode has no login and binds to localhost; it must not be exposed through a proxy or tunnel.

## Capabilities and Constraints

- The real service uses the ecosystem's Core.Users login; the trial mode is local-only.
- The page keeps draft text in the current browser tab and does not cache generated audio.
- The page can add chimes, repeat readings and append English text. The API returns one voice reading and cannot change
  pitch.
- If an engine cannot speak, the page may offer a browser voice installed on the device.
- This Free edition does not include self-recording or announcement-assembly features.

## Brand Commitments

The page uses Tabler and the Sarabun font, light by default, with the ecosystem's accessibility and plain-language
conventions.

## Evidence on Hand

Voices and presets come from the API. Example texts are illustrative; there are no testimonials or ratings.

## Product Principles

1. Type, choose, listen.
2. Show what will be spoken before making audio.
3. Explain errors and what to do next.
4. Keep developer-only options out of the main path.

## Accessibility & Inclusion

Target WCAG 2.2 AA: readable text on phones, generous Thai line height and touch targets, visible focus, and icons paired
with words.
